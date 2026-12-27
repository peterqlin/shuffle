import pytest

from shuffle import youtube
from shuffle.youtube import find_video_url, score, search_name, title_matches, youtube_search_url


@pytest.mark.parametrize(
    ("video_title", "band", "song"),
    [
        ("BLACKPINK - ‘Typa Girl’ (Official Audio)", "BLACKPINK", "Typa Girl"),
        ("BLACKPINK - ‘뛰어(JUMP)’ M/V", "BLACKPINK", "Jump"),
        ("ITZY - Pocket (예지) (Audio Clip)", "ITZY", "Pocket"),
        ("FIX A DRINK (JEONGYEON)", "TWICE", "Fix a Drink"),
        ("BABYMONSTER - '춤 (CHOOM)' M/V", "BABYMONSTER", "Choom (춤)"),
        ("aespa 에스파 'WDA (Whole Different Animal) (Feat. G-DRAGON)' MV", "aespa", "WDA (Whole Different Animal)"),
        ("i-dle (아이들) 'Mono (Feat. skaiwater)' Official Music Video", "i-dle ((G)I-DLE)", "Mono"),
        ("If You Want (그래도 돼요)", "i-dle ((G)I-DLE)", "If You Want"),
        ("NewJeans (뉴진스) 'Hype Boy' Official MV (MINJI ver.)", "NewJeans", "Hype Boy"),
        ('"Mean Girls” (Official Audio) | KATSEYE', "KATSEYE", "Mean Girls"),
        ('ITZY "WANNABE" M/V @ITZY', "ITZY", "Wannabe"),
        ("BDZ (Korean Ver.)", "TWICE", "BDZ (Korean ver.)"),
        ("BREAKTHROUGH (Korean Ver.)", "TWICE", "Breakthrough (Korean version)"),
        ("FEARLESS (2023 Ver.)", "LE SSERAFIM", "Fearless (2023 version)"),
        ("DYNAMITE (Final Ver.)", "ITZY", "Dynamite (Final version)"),
        ("Dimension (KRE Ver.)", "tripleS", "Dimension (KRE Version)"),
        ("02. IVE - Baddie", "IVE", "Baddie"),
        ("03. Kitsch", "IVE", "Kitsch"),
        ("37.5 Celsius (미열 37.5)", "tripleS", "37.5 Celsius (미열 37.5)"),
        ("NewJeans (뉴진스) 'Hype Boy' Official MV (Performance ver.1)", "NewJeans", "Hype Boy"),
    ],
)
def test_title_matches_official_uploads(video_title, band, song):
    assert title_matches(video_title, band, song)


@pytest.mark.parametrize(
    ("video_title", "band", "song"),
    [
        ('TWICE "Talk that Talk" M/V', "TWICE", "Talk"),
        ("NewJeans (뉴진스) 'Cool With You' & 'Get Up' Official MV (side B)", "NewJeans", "Get Up"),
        ("It’s Me (SpedUp)", "ILLIT", "It's Me"),
        ("LEMONADE (Zedd Extended Mix)", "aespa", "Lemonade"),
        ("BOOMPALA (Short ver.)", "LE SSERAFIM", "Boompala"),
        ("ILLIT (아일릿) ‘체포하겠어 (You’re Under Arrest)’ @TBS「CDTV LIVE! LIVE!」", "ILLIT", "You're Under Arrest"),
        ("aespa 에스파 'LEMONADE' Dance Practice", "aespa", "Lemonade"),
        ("[FULL CAM] ILLIT (아일릿) 'MORE' | @연세대학교", "ILLIT", "More"),
        ("FEARLESS (2023 Ver.)", "LE SSERAFIM", "Fearless"),
        ("Blue Flame (2023 Ver.)", "LE SSERAFIM", "Blue Flame"),
        ("ITZY - Dynamite (Audio Clip)", "ITZY", "Dynamite (Final version)"),
        ("BABYMONSTER - 'BATTER UP' M/V", "BABYMONSTER", "Batter Up (7 version)"),
        ("Dimension", "tripleS", "Dimension (KRE Version)"),
        ("Dimension (AAA Version)", "tripleS", "Dimension (KRE Version)"),
        ("02. IVE - Baddie", "IVE", "Kitsch"),
    ],
)
def test_title_rejects_other_songs_and_versions(video_title, band, song):
    assert not title_matches(video_title, band, song)


def test_band_name_is_only_removed_as_a_whole_word():
    assert title_matches("IVE 'LOVE DIVE' Official MV", "IVE", "Love Dive")


@pytest.mark.parametrize(
    ("video_title", "band", "song"),
    [
        ("IVE (아이브) 'Looks Can Kill' (Color Coded Lyrics)", "IVE", "Looks Can Kill"),
        ("IVE 'LOVE DIVE' Lyrics (아이브 LOVE DIVE 가사) (Color Coded Lyrics)", "IVE", "Love Dive"),
        ("BLACKPINK - Kill This Love (Color Coded Lyrics Eng/Rom/Han/가사)", "BLACKPINK", "Kill This Love"),
        ("(G)I-DLE (여자아이들) 'LATATA' Lyrics [Color Coded HAN|ROM|ENG]", "i-dle ((G)I-DLE)", "Latata"),
        ("(G)I-DLE Allergy Lyrics ((여자)아이들 Allergy 가사) (Color Coded Lyrics)", "i-dle ((G)I-DLE)", "Allergy"),
        ("BLACKPINK Rosé 'Hard to Love' Lyrics (Color Coded Lyrics)", "BLACKPINK", "Hard to Love"),
        ("TWICE (트와이스) feat. Megan Thee Stallion 'Strategy' (Color Coded Lyrics)", "TWICE", "Strategy"),
        ("LE SSERAFIM, ILLIT, and KATSEYE 'Iconic by Mistake' (Color Coded Lyrics)", "KATSEYE", "Iconic by Mistake"),
        ("NewJeans (뉴진스) 'GODS' Lyrics (Color Coded Lyrics) | League of Legends - Worlds 2023 Anthem", "NewJeans", "Gods"),
        ("ILLIT (아일릿) 'It's Me' (Color Coded Lyrics)", "ILLIT", "It's Me"),
    ],
)
def test_lyric_video_matches(video_title, band, song):
    assert youtube.lyric_video_matches(video_title, band, song)


@pytest.mark.parametrize(
    ("video_title", "band", "song"),
    [
        ("BABYMONSTER WILD Lyrics (Color Coded Lyrics)", "IVE", "Wild"),
        ("TWS (투어스) 'Love Options (Cover)' (BESTie(베스티) 'Love Options') (Color Coded Lyrics)", "TWS", "Love Options"),
        ("ITZY - MAFIA In the morning (English ver.) Lyrics (Color Coded Lyrics)", "ITZY", "In the Morning"),
        ("(G)I-DLE - LATATA (English Ver.) (Color Coded Lyrics)", "i-dle ((G)I-DLE)", "Latata"),
        ("BABYMONSTER 'BATTER UP' Lyrics (베이비몬스터 BATTER UP 가사) (Color Coded Lyrics)", "BABYMONSTER", "Batter Up (7 version)"),
        ("BLACKPINK - 'DDU-DU DDU-DU' (JAPANESE VER) 日本語/歌詞 (Color Coded Lyrics Eng/Rom/Kan)", "BLACKPINK", "Ddu-Du Ddu-Du (뚜두뚜두)"),
        ("[FULL ALBUM] KATSEYE (캣츠아이) 'WILD' Lyrics (Color Coded Lyrics by Edyul)", "KATSEYE", "Wild"),
        ("iKON x LISA (BLACKPINK) - CLASSY SAVAGE (Pretty Savage) Lyrics (Color Coded Lyrics)", "BLACKPINK", "Pretty Savage"),
    ],
)
def test_lyric_video_rejects_other_songs_and_versions(video_title, band, song):
    assert not youtube.lyric_video_matches(video_title, band, song)


def entry(title, channel, verified=True, duration=180):
    return {"title": title, "channel": channel, "channel_is_verified": verified, "duration": duration}


def test_score_requires_trusted_channel():
    title = "ILLIT (아일릿) 'More' Official MV"
    assert score(entry(title, "HYB3 LABELS", verified=None), "ILLIT", "More") is None
    assert score(entry(title, "HYBE LABELS"), "ILLIT", "More") is not None
    assert score(entry("More", "ILLIT - Topic", verified=None), "ILLIT", "More") is not None
    assert score(entry(title, "Jiminie10D"), "ILLIT", "More") is None


def test_label_channel_upload_must_name_the_group():
    other_artist = "miss A “다른 남자 말고 너(Only You)” M/V"
    assert score(entry(other_artist, "JYP Entertainment"), "TWICE", "Only You") is None
    assert score(entry('TWICE "Only You" M/V', "JYP Entertainment"), "TWICE", "Only You") is not None


def test_topic_upload_with_version_tag_is_a_different_recording():
    assert score(entry("CELEBRATION (Supergirl ver.)", "LE SSERAFIM - Topic", verified=None), "LE SSERAFIM", "Celebration") is None
    assert score(entry("BDZ (Korean Ver.)", "TWICE - Topic", verified=None), "TWICE", "BDZ (Korean ver.)") is not None
    assert score(entry("CELEBRATION (Supergirl ver.)", "LE SSERAFIM"), "LE SSERAFIM", "Celebration") is None
    assert score(entry("NewJeans (뉴진스) 'Hype Boy' Official MV (MINJI ver.)", "NewJeans"), "NewJeans", "Hype Boy") is not None


def test_score_prefers_plain_official_upload_over_variants():
    plain = score(entry("NewJeans (뉴진스) 'Hurt' Official MV", "HYBE LABELS"), "NewJeans", "Hurt")
    variant = score(entry("NewJeans (뉴진스) 'Hurt' Official MV (Performance ver.)", "HYBE LABELS"), "NewJeans", "Hurt")
    topic = score(entry("Hurt", "NewJeans - Topic", verified=None), "NewJeans", "Hurt")
    assert plain > variant > 0 and plain > topic


def test_score_rejects_bad_durations():
    assert score(entry("More", "ILLIT - Topic", duration=15), "ILLIT", "More") is None
    assert score(entry("More", "ILLIT - Topic", duration=3600), "ILLIT", "More") is None


def test_search_url_uses_plain_band_name():
    assert search_name("i-dle ((G)I-DLE)") == "i-dle"
    assert youtube_search_url("i-dle ((G)I-DLE)", "Love Tease") == (
        "https://www.youtube.com/results?search_query=i-dle+Love+Tease"
    )


def result(video_id, title, channel="Some Fan", verified=None, duration=180):
    return {"id": video_id, **entry(title, channel, verified, duration)}


@pytest.fixture
def fake_search(monkeypatch):
    """Serve the same results for every query and treat every video as embeddable unless listed."""
    state = {"results": [], "lyrics": [], "blocked": set()}
    monkeypatch.setattr(youtube, "_search", lambda query: state["results"])
    monkeypatch.setattr(youtube, "lyric_videos", lambda: state["lyrics"])
    monkeypatch.setattr(youtube, "is_embeddable", lambda video_id: video_id not in state["blocked"])
    return state


def test_find_prefers_official_upload(fake_search):
    fake_search["results"] = [
        result("fanaudio001", "IVE - Wild Bird (Audio)"),
        result("official001", "Wild Bird", "IVE - Topic"),
    ]
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=official001"


def test_find_prefers_lyric_video_over_official_upload(fake_search):
    fake_search["results"] = [result("official001", "Wild Bird", "IVE - Topic")]
    fake_search["lyrics"] = [
        result("lyricother", "IVE (아이브) 'Blackhole' (Color Coded Lyrics)"),
        result("lyricwbird", "IVE (아이브) 'Wild Bird' (Color Coded Lyrics)"),
    ]
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=lyricwbird"


def test_find_skips_lyric_video_that_cannot_be_embedded(fake_search):
    fake_search["results"] = [result("official001", "Wild Bird", "IVE - Topic")]
    fake_search["lyrics"] = [result("lyricwbird", "IVE (아이브) 'Wild Bird' (Color Coded Lyrics)")]
    fake_search["blocked"] = {"lyricwbird"}
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=official001"


def test_find_falls_back_to_close_match_from_any_channel(fake_search):
    fake_search["results"] = [
        result("cover000001", "IVE Wild Bird cover"),
        result("fanaudio001", "IVE - Wild Bird (Audio)"),
    ]
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=fanaudio001"


def test_find_falls_back_to_title_naming_the_song(fake_search):
    fake_search["results"] = [
        result("cover000001", "Wild Bird - IVE (cover by me)"),
        result("speedup0001", "IVE Wild Bird sped up"),
        result("slowed00001", "ive - wild bird ( 𝘀𝗹𝗼𝘄𝗲𝗱 + 𝗿𝗲𝘃𝗲𝗿𝗯 )"),
        result("pianocover1", "아이브(IVE) - Wild Bird 피아노커버"),
        result("lyrics00001", "IVE (아이브) 'Wild Bird' Color Coded Lyrics"),
    ]
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=lyrics00001"


def test_find_falls_back_to_any_song_length_video_then_top_result(fake_search):
    fake_search["results"] = [
        result("longmix0001", "IVE playlist", duration=3600),
        result("cover000001", "dance cover compilation"),
        result("unrelated01", "IVE stage compilation"),
    ]
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=unrelated01"
    fake_search["blocked"] = {"unrelated01"}
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=longmix0001"


def test_find_skips_videos_that_cannot_be_embedded(fake_search):
    fake_search["results"] = [
        result("official001", "Wild Bird", "IVE - Topic"),
        result("fanaudio001", "IVE - Wild Bird (Audio)"),
    ]
    fake_search["blocked"] = {"official001"}
    assert find_video_url("IVE", "Wild Bird") == "https://www.youtube.com/watch?v=fanaudio001"


def test_find_returns_none_when_search_finds_nothing(fake_search):
    assert find_video_url("IVE", "Wild Bird") is None
