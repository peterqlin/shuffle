import json
import shutil
import sqlite3
from dataclasses import replace

import pytest
from streamlit.testing.v1 import AppTest

from shuffle import youtube
from shuffle.db import DEFAULT_DB_PATH, DEFAULT_LINKS_PATH, load_links
from shuffle.youtube import video_id

NEW_VIDEO = "https://youtu.be/VQo4hyWfBQ4?si=shared"


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """Run the app against copies of the database and links cache, so saves don't touch the real ones."""
    db_path, links_path = tmp_path / "shuffle.db", tmp_path / "youtube_links.json"
    shutil.copy(DEFAULT_DB_PATH, db_path)
    shutil.copy(DEFAULT_LINKS_PATH, links_path)
    monkeypatch.setenv("SHUFFLE_DB_PATH", str(db_path))
    monkeypatch.setenv("SHUFFLE_LINKS_PATH", str(links_path))
    monkeypatch.setattr(youtube, "find_video_url", lambda band_name, title: None)
    return db_path, links_path


def click(at: AppTest, label: str) -> AppTest:
    next(b for b in at.button if b.label == label).click()
    return at.run()


def now_playing(at: AppTest):
    return at.session_state.shuffler.current


def players(at: AppTest):
    return [el for el in at.get("bidi_component") if el.proto.component_name == "shuffle_youtube_player"]


def assert_player_shows_current_song(at: AppTest) -> None:
    song = now_playing(at)
    found = players(at)
    if song.youtube_link:
        assert len(found) == 1
        data = json.loads(found[0].proto.json)
        assert data["songId"] == song.song_id
        assert data["videoId"] == video_id(song.youtube_link)
    else:
        assert not found
        assert any("Search for a video" in m.value for m in at.markdown)


def replace_field(at: AppTest):
    return next(t for t in at.text_input if t.label in ("Replace video", "Add a video"))


def test_replace_video_saves_to_db_and_cache(isolated_data, monkeypatch):
    db_path, links_path = isolated_data
    monkeypatch.setattr(youtube, "is_embeddable", lambda vid: True)
    at = AppTest.from_file("../app.py").run()
    at = click(at, "Start")
    song = now_playing(at)
    assert any(b.label == "Find another video" for b in at.get("link_button"))

    replace_field(at).input(NEW_VIDEO)
    at = click(at, "Save")

    assert not at.exception and not at.error
    expected = "https://www.youtube.com/watch?v=VQo4hyWfBQ4"
    assert now_playing(at).song_id == song.song_id
    assert now_playing(at).youtube_link == expected
    assert_player_shows_current_song(at)
    assert any("Video saved" in s.value for s in at.success)
    with sqlite3.connect(db_path) as conn:
        stored = conn.execute("SELECT youtube_link FROM songs WHERE song_id = ?", (song.song_id,)).fetchone()[0]
    assert stored == expected
    cached = [url for albums in load_links(links_path).values() for songs in albums.values() for url in songs.values()]
    assert expected in cached


def test_replace_video_rejects_non_youtube_link(isolated_data):
    db_path, _ = isolated_data
    at = AppTest.from_file("../app.py").run()
    at = click(at, "Start")
    song = now_playing(at)

    replace_field(at).input("https://example.com/video")
    at = click(at, "Save")

    assert any("doesn't look like a YouTube video link" in e.value for e in at.error)
    assert now_playing(at) == song
    with sqlite3.connect(db_path) as conn:
        stored = conn.execute("SELECT youtube_link FROM songs WHERE song_id = ?", (song.song_id,)).fetchone()[0]
    assert stored == song.youtube_link


def test_replace_video_rejects_unembeddable_video(isolated_data, monkeypatch):
    monkeypatch.setattr(youtube, "is_embeddable", lambda vid: False)
    at = AppTest.from_file("../app.py").run()
    at = click(at, "Start")
    song = now_playing(at)

    replace_field(at).input(NEW_VIDEO)
    at = click(at, "Save")

    assert any("doesn't allow that video" in e.value for e in at.error)
    assert now_playing(at) == song


def test_song_without_video_shows_search_link():
    at = AppTest.from_file("../app.py").run()
    at = click(at, "Start")
    shuffler = at.session_state.shuffler
    shuffler.current = replace(shuffler.current, youtube_link=None)
    at = at.run()
    assert_player_shows_current_song(at)
    link = next(m.value for m in at.markdown if "Search for a video" in m.value)
    assert "https://www.youtube.com/results?search_query=" in link
    assert replace_field(at).label == "Add a video"
    assert not any(b.label == "Find another video" for b in at.get("link_button"))


def lock_button(at: AppTest, option: str):
    return at.button(key=f"lock-{option}")


def test_lock_buttons_lock_one_option_at_a_time():
    at = AppTest.from_file("../app.py").run()
    at = click(at, "Start")
    shuffler = at.session_state.shuffler
    options = ("same_album", "different_album", "different_band")
    assert shuffler.locked_option is None
    assert all(lock_button(at, o).proto.type == "secondary" for o in options)

    at = lock_button(at, "same_album").click().run()
    assert shuffler.locked_option == "same_album"
    assert [lock_button(at, o).proto.type for o in options] == ["primary", "secondary", "secondary"]
    assert lock_button(at, "same_album").label == ":material/lock:"

    at = lock_button(at, "different_band").click().run()
    assert shuffler.locked_option == "different_band"
    assert [lock_button(at, o).proto.type for o in options] == ["secondary", "secondary", "primary"]

    at = lock_button(at, "different_band").click().run()
    assert shuffler.locked_option is None
    assert not at.exception


def test_locked_option_decides_every_auto_play():
    at = AppTest.from_file("../app.py").run()
    at = click(at, "Start")
    at = lock_button(at, "same_album").click().run()
    shuffler = at.session_state.shuffler
    song = now_playing(at)
    for _ in range(10):
        shuffler.song_ended(shuffler.current.song_id)
        at = at.run()
        assert (now_playing(at).band_id, now_playing(at).album_id) == (song.band_id, song.album_id)

    at = lock_button(at, "different_band").click().run()
    for _ in range(5):
        before = now_playing(at)
        shuffler.song_ended(before.song_id)
        at = at.run()
        assert now_playing(at).band_id != before.band_id

    at = click(at, "Different album")
    assert shuffler.locked_option == "different_band"
    assert not at.exception


def test_full_flow():
    at = AppTest.from_file("../app.py").run()
    assert not at.exception
    assert not players(at)
    at.selectbox[0].select(2)

    at = click(at, "Start")
    song = now_playing(at)
    assert song.band_id == 2
    assert at.header[0].value == song.name
    assert_player_shows_current_song(at)

    at = click(at, "Another song from this album")
    nxt = now_playing(at)
    assert (nxt.band_id, nxt.album_id) == (song.band_id, song.album_id)
    assert nxt != song
    assert_player_shows_current_song(at)

    at = click(at, "Different album")
    other = now_playing(at)
    assert other.band_id == song.band_id and other.album_id != song.album_id
    assert_player_shows_current_song(at)

    at = click(at, "Different band")
    assert now_playing(at).band_id != song.band_id
    assert_player_shows_current_song(at)
    assert len(at.session_state.shuffler.history) == 4

    at = click(at, "Change band")
    assert now_playing(at) is None
    assert any(b.label == "Start" for b in at.button)
    assert not at.exception
