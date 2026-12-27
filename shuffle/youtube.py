import functools
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

import yt_dlp

SEARCH_RESULTS = 15
MIN_SECONDS = 30
MAX_SECONDS = 480

LABEL_CHANNELS = {"hybelabels", "jypentertainment", "smtown", "ygentertainment", "theblacklabel"}

TAG_WORDS = re.compile(r"\b(official|music|video|audio|clip|m/v|mv)\b")
PARENTHETICAL = re.compile(r"\([^()]*\)")
AUDIO_VARIANT_WORDS = re.compile(
    r"\b(sped|spedup|speed|slowed|remix|mix|extended|short|inst|instrumental|acoustic|"
    r"live|karaoke|demo|sketch|remastered|edit|cam|teaser|trailer|highlight|medley|film|practice|"
    r"english|japanese|chinese)\b"
)
FAN_VIDEO_WORDS = re.compile(
    r"\b(cover|covered|reaction|reacts|fancam|unboxing|tutorial|ranking|mirrored|concert|"
    r"8d|3d|bass|boosted|nightcore|asmr|parody|lesson|reverb)\b"
)
KOREAN_FAN_VIDEO_WORDS = ("커버", "직캠", "팬메이드", "교차편집")
VISUAL_VARIANT_WORDS = re.compile(r"\b(ver|version|performance|choreography|visualizer)\b")
MENTION = re.compile(r"@\S+")
TRACK_NUMBER = re.compile(r"^\s*\d{1,2}\.\s+")
VERSION_TAG = re.compile(r"\(([^()]*?)\s*\b(?:ver|version)\b\.?\s*\d*\)", re.IGNORECASE)
RECORDING_QUALIFIER = re.compile(r"^(\d+|final|korean|original|new|band|orchestra)$")


def search_name(band_name: str) -> str:
    """Band name without a parenthetical alias, e.g. 'i-dle ((G)I-DLE)' -> 'i-dle'."""
    return re.sub(r"\s*\(.*\)\s*$", "", band_name).strip()


def _band_aliases(band_name: str) -> list[str]:
    aliases = {band_name.lower(), search_name(band_name).lower()}
    alias = re.search(r"\((.*)\)\s*$", band_name)
    if alias:
        aliases.add(alias.group(1).lower())
    return sorted(aliases, key=len, reverse=True)


def _band_pattern(band_name: str) -> re.Pattern:
    """Any of the band's names as a whole word, so 'IVE' doesn't match inside 'Love Dive'."""
    names = "|".join(re.escape(alias) for alias in _band_aliases(band_name))
    return re.compile(rf"(?<![0-9a-z])(?:{names})(?![0-9a-z])")


def _without_band(text: str, band_name: str) -> str:
    return _band_pattern(band_name).sub(" ", text)


def _normalize(text: str) -> str:
    return re.sub(r"[^0-9a-z]", "", text.lower())


def _core_title(title: str) -> str:
    return PARENTHETICAL.sub("", title).strip() or title


def _variant_words(pattern: re.Pattern, text: str, song_title: str) -> set[str]:
    """Variant words in text that aren't part of the song's own title."""
    return set(pattern.findall(text)) - set(pattern.findall(song_title.lower()))


def recording_tags(title: str) -> set[str]:
    """Version tags that mark a different recording, e.g. '(2023 Ver.)' or '(Final version)' -> {'2023'}.

    Tags that only change the video, such as '(Performance ver.)' or '(MINJI ver.)', are ignored.
    """
    qualifiers = (_normalize(q) for q in VERSION_TAG.findall(title))
    return {q for q in qualifiers if RECORDING_QUALIFIER.match(q)}


def youtube_search_url(band_name: str, title: str, extra: str = "") -> str:
    query = " ".join(part for part in (search_name(band_name), title, extra) if part)
    return "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": query})


YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}
VIDEO_ID = re.compile(r"[\w-]{11}")


def video_id(url: str) -> str | None:
    """The video ID of a YouTube watch, share, Shorts or embed link, or None if it isn't one."""
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.hostname not in YOUTUBE_HOSTS:
        return None
    if parsed.hostname == "youtu.be":
        candidate = parsed.path.strip("/")
    elif parsed.path in ("/watch", "/watch/"):
        candidate = urllib.parse.parse_qs(parsed.query).get("v", [""])[0]
    else:
        parts = parsed.path.strip("/").split("/")
        candidate = parts[1] if len(parts) == 2 and parts[0] in ("shorts", "embed", "live") else ""
    return candidate if VIDEO_ID.fullmatch(candidate) else None


def watch_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def title_matches(video_title: str, band_name: str, song_title: str) -> bool:
    """True when the video title, minus band names and tags like 'Official MV', is the song title.

    Parenthetical parts (member credits, features, Korean or English alternates) may be
    dropped, or one of them may itself be the title, as in "'뛰어(JUMP)' M/V". Recording
    tags such as '(2023 Ver.)' must be the same on both, so a re-recording never stands
    in for the original or the other way round, and any version tag in the song's own title
    (such as tripleS's '(KRE Version)') has to appear on the video too. A leading track
    number, as in '02. IVE - Baddie', is ignored.
    """
    if recording_tags(video_title) != recording_tags(song_title):
        return False
    if not version_tags(song_title) <= version_tags(video_title):
        return False
    text = MENTION.sub(" ", TRACK_NUMBER.sub("", video_title.lower()))
    text = _without_band(text, band_name)
    if _variant_words(AUDIO_VARIANT_WORDS, text, song_title):
        return False
    text = TAG_WORDS.sub(" ", text)
    text = VISUAL_VARIANT_WORDS.sub(" ", text)

    wanted = _normalize(_core_title(song_title))
    if not wanted:
        return False
    candidates = {_normalize(text), _normalize(PARENTHETICAL.sub(" ", text))}
    candidates.update(_normalize(p) for p in re.findall(r"\(([^()]*)\)", text))
    return wanted in candidates


def trusted_channel(entry: dict, band_name: str) -> int | None:
    """Rank the uploader: 2 for the group's or its label's verified channel, 1 for its Topic channel.

    A label channel carries every artist on the label, so its uploads count only when the
    video title names the group.
    """
    channel = (entry.get("channel") or entry.get("uploader") or "").strip().lower()
    band = _normalize(search_name(band_name))
    if channel == f"{search_name(band_name).lower()} - topic":
        return 1
    if not entry.get("channel_is_verified"):
        return None
    if _normalize(channel).startswith(band):
        return 2
    video_title = (entry.get("title") or "").lower()
    if _normalize(channel) in LABEL_CHANNELS and any(alias in video_title for alias in _band_aliases(band_name)):
        return 2
    return None


def version_tags(title: str) -> set[str]:
    return {_normalize(q) for q in VERSION_TAG.findall(title)}


def score(entry: dict, band_name: str, title: str) -> int | None:
    """Rank a search result for a song; None means it isn't an official upload of the song.

    A track upload (a Topic upload, or one whose title doesn't name the group, as YouTube
    shows Topic uploads merged into the group's own channel) is the recording itself, so
    any version tag on it has to match the song's.
    """
    duration = entry.get("duration")
    if duration is not None and not MIN_SECONDS <= duration <= MAX_SECONDS:
        return None
    if not title_matches(entry.get("title") or "", band_name, title):
        return None
    channel_rank = trusted_channel(entry, band_name)
    if channel_rank is None:
        return None
    video_title = entry.get("title") or ""
    track_upload = channel_rank == 1 or not any(alias in video_title.lower() for alias in _band_aliases(band_name))
    if track_upload and version_tags(video_title) != version_tags(title):
        return None
    visual_variant = bool(_variant_words(VISUAL_VARIANT_WORDS, (entry.get("title") or "").lower(), title))
    return channel_rank * 2 - visual_variant


def is_embeddable(video_id: str) -> bool:
    url = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(
        {"url": watch_url(video_id), "format": "json"}
    )
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            json.load(resp)
            return True
    except (urllib.error.URLError, ValueError, TimeoutError):
        return False


def _search(query: str) -> list[dict]:
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            result = ydl.extract_info(f"ytsearch{SEARCH_RESULTS}:{query}", download=False)
    except yt_dlp.utils.DownloadError:
        return []
    return result.get("entries") or []


def _right_length(entry: dict) -> bool:
    duration = entry.get("duration")
    return duration is None or MIN_SECONDS <= duration <= MAX_SECONDS


def _close_match(entry: dict, band_name: str, title: str) -> bool:
    return _not_fan_video(entry, band_name, title) and title_matches(entry.get("title") or "", band_name, title)


def _names_song(entry: dict, band_name: str, title: str) -> bool:
    """The video title contains the song's name and isn't an alternate version or a fan video."""
    video_title = _plain_title(entry)
    if _variant_words(AUDIO_VARIANT_WORDS, video_title, title) or not _not_fan_video(entry, band_name, title):
        return False
    wanted = _normalize(_core_title(title))
    return bool(wanted) and wanted in _normalize(video_title)


def _plain_title(entry: dict) -> str:
    """The video title in lower case, with stylized Unicode letters folded to plain ones."""
    return unicodedata.normalize("NFKC", entry.get("title") or "").lower()


def _not_fan_video(entry: dict, band_name: str, title: str) -> bool:
    video_title = _plain_title(entry)
    if any(word in video_title for word in KOREAN_FAN_VIDEO_WORDS):
        return False
    return _right_length(entry) and not _variant_words(FAN_VIDEO_WORDS, video_title, title)


LYRIC_CHANNEL_VIDEOS = "https://www.youtube.com/channel/UCmth4hMyizG-_W9jidBqs_A/videos"
LYRIC_TAG = re.compile(r"\((?:[^()]|\([^()]*\))*\)|\[[^\[\]]*\]")
LYRIC_WORDS = re.compile(r"\b(?:color coded|lyrics?)\b|가사")
BAND_MARK = " \0band\0 "
QUOTED = re.compile(r"['‘’\"“”](.+)['‘’\"“”]")


@functools.cache
def lyric_videos() -> tuple[dict, ...]:
    """Every upload on Jaeguchi's color coded lyrics channel, newest first.

    These play the album track alone, without the intros, outros and sound effects a
    music video often adds.
    """
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            result = ydl.extract_info(LYRIC_CHANNEL_VIDEOS, download=False)
    except yt_dlp.utils.DownloadError:
        return ()
    return tuple(entry for entry in result.get("entries") or () if entry.get("id"))


def _without_lyric_tags(title: str) -> str:
    """The title without tags like '(Color Coded Lyrics)', '[Color Coded HAN|ROM|ENG]' or the word 'Lyrics'."""
    title = LYRIC_TAG.sub(lambda m: " " if LYRIC_WORDS.search(m.group()) else m.group(), title)
    return LYRIC_WORDS.sub(" ", title)


def lyric_video_matches(video_title: str, band_name: str, song_title: str) -> bool:
    """True when a lyric channel title, such as "IVE (아이브) 'Wild Bird' (Color Coded Lyrics)", is the song.

    The title has to name the group outside parentheses, so a member's credit like "LISA (BLACKPINK)"
    on another act's song doesn't count. The quoted part may be the song on its own, so a featured
    artist or member credit before it, as in "BLACKPINK Rosé 'Hard to Love'", is allowed, as long
    as nothing outside the quotes marks another version.
    """
    text = _without_lyric_tags(unicodedata.normalize("NFKC", video_title).lower())
    if BAND_MARK not in LYRIC_TAG.sub(" ", _band_pattern(band_name).sub(BAND_MARK, text)):
        return False
    if _variant_words(FAN_VIDEO_WORDS, text, song_title):
        return False
    if "full album" in text:
        return False
    if title_matches(text, band_name, song_title):
        return True
    quoted = QUOTED.search(text)
    if not quoted:
        return False
    outside = text[: quoted.start()] + " " + text[quoted.end() :]
    if VERSION_TAG.search(outside) or _variant_words(AUDIO_VARIANT_WORDS, outside, song_title):
        return False
    return title_matches(quoted.group(1), band_name, song_title)


def find_lyric_video(band_name: str, title: str) -> str | None:
    """The watch URL of an embeddable Jaeguchi lyric video of the song, or None if there isn't one."""
    for entry in lyric_videos():
        if not _right_length(entry) or not lyric_video_matches(entry.get("title") or "", band_name, title):
            continue
        if is_embeddable(entry["id"]):
            return watch_url(entry["id"])
    return None


FALLBACKS = (_close_match, _names_song, _not_fan_video, lambda entry, band_name, title: True)


def find_video_url(band_name: str, title: str) -> str | None:
    """Find an embeddable video of a song and return its watch URL.

    A Jaeguchi lyric video comes first. Without one, YouTube is searched and an official
    upload is preferred. When none passes, the best other result is used,
    trying in turn a close title match from any channel, a video whose title names the
    song, any video of song length that isn't a fan video, and finally the top result.
    None means the searches returned nothing embeddable at all.
    """
    lyric_url = find_lyric_video(band_name, title)
    if lyric_url:
        return lyric_url
    name = search_name(band_name)
    results: dict[str, dict] = {}
    for query in (f"{name} {title}", f"{name} {title} official audio", f"{name} - Topic {title}"):
        ranked = []
        for position, entry in enumerate(_search(query)):
            if not entry.get("id"):
                continue
            results.setdefault(entry["id"], entry)
            points = score(entry, band_name, title)
            if points is not None:
                ranked.append((-points, position, entry["id"]))
        for _, _, video_id in sorted(ranked):
            if is_embeddable(video_id):
                return watch_url(video_id)

    checked: dict[str, bool] = {}
    for accept in FALLBACKS:
        for video_id, entry in results.items():
            if not accept(entry, band_name, title):
                continue
            if video_id not in checked:
                checked[video_id] = is_embeddable(video_id)
            if checked[video_id]:
                return watch_url(video_id)
    return None
