import json
import re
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
    r"live|karaoke|demo|remastered|edit|cam|teaser|trailer|highlight|medley|film|practice|"
    r"english|japanese|chinese)\b|@"
)
VISUAL_VARIANT_WORDS = re.compile(r"\b(ver|version|performance|choreography|visualizer)\b")


def search_name(band_name: str) -> str:
    """Band name without a parenthetical alias, e.g. 'i-dle ((G)I-DLE)' -> 'i-dle'."""
    return re.sub(r"\s*\(.*\)\s*$", "", band_name).strip()


def _band_aliases(band_name: str) -> list[str]:
    aliases = {band_name.lower(), search_name(band_name).lower()}
    alias = re.search(r"\((.*)\)\s*$", band_name)
    if alias:
        aliases.add(alias.group(1).lower())
    return sorted(aliases, key=len, reverse=True)


def _normalize(text: str) -> str:
    return re.sub(r"[^0-9a-z]", "", text.lower())


def _core_title(title: str) -> str:
    return PARENTHETICAL.sub("", title).strip() or title


def _variant_words(pattern: re.Pattern, text: str, song_title: str) -> set[str]:
    """Variant words in text that aren't part of the song's own title."""
    return set(pattern.findall(text)) - set(pattern.findall(song_title.lower()))


def youtube_search_url(band_name: str, title: str) -> str:
    query = f"{search_name(band_name)} {title}"
    return "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": query})


def title_matches(video_title: str, band_name: str, song_title: str) -> bool:
    """True when the video title, minus band names and tags like 'Official MV', is the song title.

    Parenthetical parts (member credits, features, Korean or English alternates) may be
    dropped, or one of them may itself be the title, as in "'뛰어(JUMP)' M/V".
    """
    text = video_title.lower()
    for alias in _band_aliases(band_name):
        text = text.replace(alias, " ")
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
    """Rank the uploader: 2 for the group's or its label's verified channel, 1 for its Topic channel."""
    channel = (entry.get("channel") or entry.get("uploader") or "").strip().lower()
    band = _normalize(search_name(band_name))
    if channel == f"{search_name(band_name).lower()} - topic":
        return 1
    if entry.get("channel_is_verified") and (
        _normalize(channel).startswith(band) or _normalize(channel) in LABEL_CHANNELS
    ):
        return 2
    return None


def score(entry: dict, band_name: str, title: str) -> int | None:
    """Rank a search result for a song; None means it isn't an official upload of the song."""
    duration = entry.get("duration")
    if duration is not None and not MIN_SECONDS <= duration <= MAX_SECONDS:
        return None
    if not title_matches(entry.get("title") or "", band_name, title):
        return None
    channel_rank = trusted_channel(entry, band_name)
    if channel_rank is None:
        return None
    visual_variant = bool(_variant_words(VISUAL_VARIANT_WORDS, (entry.get("title") or "").lower(), title))
    return channel_rank * 2 - visual_variant


def is_embeddable(video_id: str) -> bool:
    url = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(
        {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"}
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


def find_video_url(band_name: str, title: str) -> str | None:
    """Search YouTube for an official, embeddable upload of a song and return its watch URL."""
    name = search_name(band_name)
    for query in (f"{name} {title}", f"{name} {title} official audio", f"{name} - Topic {title}"):
        ranked = []
        for position, entry in enumerate(_search(query)):
            points = score(entry, band_name, title)
            if points is not None and entry.get("id"):
                ranked.append((-points, position, entry["id"]))
        for _, _, video_id in sorted(ranked):
            if is_embeddable(video_id):
                return f"https://www.youtube.com/watch?v={video_id}"
    return None
