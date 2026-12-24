from dataclasses import replace

from streamlit.testing.v1 import AppTest


def click(at: AppTest, label: str) -> AppTest:
    next(b for b in at.button if b.label == label).click()
    return at.run()


def now_playing(at: AppTest):
    return at.session_state.shuffler.current


def assert_player_shows_current_song(at: AppTest) -> None:
    song = now_playing(at)
    videos = at.get("video")
    if song.youtube_link:
        assert len(videos) == 1
        assert videos[0].proto.url.endswith(song.youtube_link.split("v=")[1])
        assert videos[0].proto.autoplay
    else:
        assert not videos
        assert any("Search for a video" in m.value for m in at.markdown)


def test_song_without_video_shows_search_link():
    at = AppTest.from_file("../app.py").run()
    at = click(at, "Start")
    shuffler = at.session_state.shuffler
    shuffler.current = replace(shuffler.current, youtube_link=None)
    at = at.run()
    assert_player_shows_current_song(at)
    link = next(m.value for m in at.markdown if "Search for a video" in m.value)
    assert "https://www.youtube.com/results?search_query=" in link


def test_full_flow():
    at = AppTest.from_file("../app.py").run()
    assert not at.exception
    assert not at.get("video")
    at.selectbox[0].select(2)

    at = click(at, "Start")
    song = now_playing(at)
    assert song.band_id == 2
    assert at.header[0].value == song.title
    assert_player_shows_current_song(at)

    at = click(at, "Another song from this album")
    nxt = now_playing(at)
    assert (nxt.band_id, nxt.album) == (song.band_id, song.album)
    assert nxt != song
    assert_player_shows_current_song(at)

    at = click(at, "Different album")
    other = now_playing(at)
    assert other.band_id == song.band_id and other.album != song.album
    assert_player_shows_current_song(at)

    at = click(at, "Different band")
    assert now_playing(at).band_id != song.band_id
    assert_player_shows_current_song(at)
    assert len(at.session_state.shuffler.history) == 4

    at = click(at, "Change band")
    assert now_playing(at) is None
    assert any(b.label == "Start" for b in at.button)
    assert not at.exception
