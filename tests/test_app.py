from streamlit.testing.v1 import AppTest


def click(at: AppTest, label: str) -> AppTest:
    next(b for b in at.button if b.label == label).click()
    return at.run()


def now_playing(at: AppTest):
    return at.session_state.shuffler.current


def test_full_flow():
    at = AppTest.from_file("../app.py").run()
    assert not at.exception
    at.selectbox[0].select(2)

    at = click(at, "Start")
    song = now_playing(at)
    assert song.band_id == 2
    assert at.header[0].value == song.title

    at = click(at, "Another song from this album")
    nxt = now_playing(at)
    assert (nxt.band_id, nxt.album) == (song.band_id, song.album)
    assert nxt != song

    at = click(at, "Different album")
    other = now_playing(at)
    assert other.band_id == song.band_id and other.album != song.album

    at = click(at, "Different band")
    assert now_playing(at).band_id != song.band_id
    assert len(at.session_state.shuffler.history) == 4

    at = click(at, "Change band")
    assert now_playing(at) is None
    assert any(b.label == "Start" for b in at.button)
    assert not at.exception
