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
