import pytest

from shuffle.youtube import score, search_name, title_matches, youtube_search_url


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
