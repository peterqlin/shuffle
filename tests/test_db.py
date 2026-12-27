import json
import sqlite3

import pytest

from shuffle.db import (
    DEFAULT_SEED_PATH,
    SCHEMA_VERSION,
    connect,
    ensure_db,
    get_band,
    list_albums,
    list_bands,
    load_catalog,
    load_links,
    populate_youtube_links,
    save_links,
    seed,
    set_youtube_link,
    use_lyric_videos,
)


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "test.db")
    seed(c, links_path=tmp_path / "links.json")
    yield c
    c.close()


def fake_finder(band_name, title):
    return None if title == "Tally" else f"https://www.youtube.com/watch?v={len(title):011d}"


def test_populate_fills_links_and_cache(conn, tmp_path):
    links_path = tmp_path / "links.json"
    found, missing = populate_youtube_links(conn, fake_finder, links_path)
    total = conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]
    assert (found, missing) == (total - 1, 1)

    tally = conn.execute("SELECT youtube_link FROM songs WHERE name = 'Tally'").fetchone()[0]
    assert tally is None
    venom = conn.execute("SELECT youtube_link FROM songs WHERE name = 'Pink Venom'").fetchone()[0]
    assert venom == fake_finder("BLACKPINK", "Pink Venom")
    assert load_links(links_path)["BLACKPINK"]["Born Pink"]["Pink Venom"] == venom
    assert "Tally" not in load_links(links_path)["BLACKPINK"]["Born Pink"]


def test_populate_only_looks_up_missing_links(conn, tmp_path):
    links_path = tmp_path / "links.json"
    populate_youtube_links(conn, fake_finder, links_path)
    looked_up = []
    populate_youtube_links(conn, lambda b, t: looked_up.append(t), links_path)
    assert looked_up == ["Tally"]


def test_use_lyric_videos_replaces_saved_links(conn, tmp_path):
    links_path = tmp_path / "links.json"
    populate_youtube_links(conn, fake_finder, links_path)
    lyric = "https://www.youtube.com/watch?v=lyricvenom1"
    same = fake_finder("BLACKPINK", "Shut Down")
    lyrics = {"Pink Venom": lyric, "Shut Down": same, "Tally": "https://www.youtube.com/watch?v=lyrictally1"}

    changed = use_lyric_videos(conn, lambda band, title: lyrics.get(title), links_path)

    assert changed == 2
    links = load_links(links_path)["BLACKPINK"]["Born Pink"]
    assert links["Pink Venom"] == lyric
    assert links["Shut Down"] == same
    assert links["Tally"] == lyrics["Tally"]
    assert conn.execute("SELECT youtube_link FROM songs WHERE name = 'Pink Venom'").fetchone()[0] == lyric
    assert links["Typa Girl"] == fake_finder("BLACKPINK", "Typa Girl")


def test_set_youtube_link_updates_db_and_cache(conn, tmp_path):
    links_path = tmp_path / "links.json"
    song_id = conn.execute("SELECT song_id FROM songs WHERE name = 'Tally'").fetchone()[0]
    url = "https://www.youtube.com/watch?v=VQo4hyWfBQ4"

    set_youtube_link(conn, song_id, url, links_path)

    assert conn.execute("SELECT youtube_link FROM songs WHERE song_id = ?", (song_id,)).fetchone()[0] == url
    assert load_links(links_path)["BLACKPINK"]["Born Pink"]["Tally"] == url


def test_set_youtube_link_survives_rebuild(conn, tmp_path):
    links_path = tmp_path / "links.json"
    song_id = conn.execute("SELECT song_id FROM songs WHERE name = 'Tally'").fetchone()[0]
    url = "https://www.youtube.com/watch?v=VQo4hyWfBQ4"
    set_youtube_link(conn, song_id, url, links_path)

    seed(conn, links_path=links_path)

    assert conn.execute("SELECT youtube_link FROM songs WHERE name = 'Tally'").fetchone()[0] == url


def test_set_youtube_link_replaces_only_that_song(conn, tmp_path):
    links_path = tmp_path / "links.json"
    populate_youtube_links(conn, fake_finder, links_path)
    before = dict(conn.execute("SELECT song_id, youtube_link FROM songs").fetchall())
    song_id = next(iter(before))

    set_youtube_link(conn, song_id, "https://www.youtube.com/watch?v=VQo4hyWfBQ4", links_path)

    after = dict(conn.execute("SELECT song_id, youtube_link FROM songs").fetchall())
    assert {k for k in before if before[k] != after[k]} == {song_id}


def test_set_youtube_link_unknown_song(conn, tmp_path):
    with pytest.raises(KeyError):
        set_youtube_link(conn, 999_999, "https://www.youtube.com/watch?v=VQo4hyWfBQ4", tmp_path / "links.json")


def test_seed_applies_cached_links(tmp_path):
    links_path = tmp_path / "links.json"
    save_links({"ITZY": {"Motto": {"Glitch": "https://www.youtube.com/watch?v=abcdefghijk"}}}, links_path)
    c = connect(tmp_path / "cached.db")
    seed(c, links_path=links_path)
    rows = c.execute("SELECT name FROM songs WHERE youtube_link IS NOT NULL").fetchall()
    c.close()
    assert rows == [("Glitch",)]


def test_ensure_db_builds_once_and_retries_only_missing_songs(tmp_path):
    db_path, links_path = tmp_path / "new.db", tmp_path / "links.json"
    calls = []

    def finder(band_name, title):
        calls.append(title)
        return fake_finder(band_name, title)

    ensure_db(db_path, links_path=links_path, finder=finder)
    first_run = len(calls)
    c = connect(db_path)
    missing = [row[0] for row in c.execute("SELECT name FROM songs WHERE youtube_link IS NULL")]
    c.close()
    assert first_run > 0 and len(missing) == 1

    ensure_db(db_path, links_path=links_path, finder=finder)
    assert calls[first_run:] == missing


def test_ensure_db_fills_gaps_without_replacing_saved_links(tmp_path):
    db_path, links_path = tmp_path / "new.db", tmp_path / "links.json"
    ensure_db(db_path, links_path=links_path, finder=lambda band_name, title: None)
    c = connect(db_path)
    song_id = c.execute("SELECT song_id FROM songs ORDER BY song_id LIMIT 1").fetchone()[0]
    set_youtube_link(c, song_id, "https://www.youtube.com/watch?v=handpicked1", links_path)
    c.close()

    ensure_db(db_path, links_path=links_path, finder=lambda band_name, title: "https://www.youtube.com/watch?v=found000001")

    c = connect(db_path)
    links = dict(c.execute("SELECT song_id, youtube_link FROM songs").fetchall())
    c.close()
    assert links.pop(song_id) == "https://www.youtube.com/watch?v=handpicked1"
    assert set(links.values()) == {"https://www.youtube.com/watch?v=found000001"}


def test_shipped_links_cache_covers_most_songs(tmp_path):
    c = connect(tmp_path / "shipped.db")
    seed(c)
    linked, total = c.execute("SELECT COUNT(youtube_link), COUNT(*) FROM songs").fetchone()
    c.close()
    assert linked / total > 0.9


def test_seed_matches_seed_file(conn):
    data = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    expected_songs = sum(len(a["tracks"]) for b in data["bands"] for a in b["albums"])
    assert len(list_bands(conn)) == len(data["bands"])
    assert conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0] == expected_songs


def seed_albums() -> list[tuple[str, dict]]:
    data = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    return [(band["name"], album) for band in data["bands"] for album in band["albums"]]


def test_every_band_has_its_seed_albums(conn):
    expected = {}
    for band_name, album in seed_albums():
        expected[band_name] = expected.get(band_name, 0) + 1
    catalog = load_catalog(conn)
    for band in list_bands(conn):
        assert len(catalog[band.band_id]) == expected[band.name] >= 2, band.name


def test_seed_albums_have_unique_titles_and_tracks():
    seen = set()
    for band_name, album in seed_albums():
        assert (band_name, album["title"]) not in seen
        seen.add((band_name, album["title"]))
        assert album["tracks"] and len(set(album["tracks"])) == len(album["tracks"]), album["title"]


def test_seed_is_idempotent(conn):
    before = conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]
    bands_before = len(list_bands(conn))
    seed(conn)
    assert conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0] == before
    assert len(list_bands(conn)) == bands_before


def test_songs_have_no_band_column(conn):
    columns = [row[1] for row in conn.execute("PRAGMA table_info(songs)")]
    assert columns == ["song_id", "name", "album_id", "youtube_link"]


def test_album_foreign_key_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO songs (name, album_id) VALUES ('x', 9999)")


@pytest.mark.parametrize(
    "values",
    ["(NULL, 1)", "('x', NULL)"],
    ids=["name", "album_id"],
)
def test_name_and_album_id_not_null(conn, values):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(f"INSERT INTO songs (name, album_id) VALUES {values}")


def test_albums_hold_band_name_and_release_year(conn):
    data = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    expected = [(b["name"], a["title"], int(a["released"][:4])) for b in data["bands"] for a in b["albums"]]
    bands = {band.band_id: band.name for band in list_bands(conn)}
    albums = list_albums(conn)
    assert [(bands[a.band_id], a.name, a.release_year) for a in albums.values()] == expected
    assert len(albums) == len(seed_albums())


def test_album_band_foreign_key_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO albums (band_id, name) VALUES (9999, 'x')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO albums (band_id, name) VALUES (NULL, 'x')")


def test_catalog_takes_band_from_album(conn):
    albums = list_albums(conn)
    for band_id, band_albums in load_catalog(conn).items():
        for album_id, songs in band_albums.items():
            assert albums[album_id].band_id == band_id
            assert all(song.band_id == band_id and song.album_id == album_id for song in songs)


def test_songs_point_at_their_album(conn):
    rows = conn.execute(
        """SELECT b.name, a.name, a.release_year, s.name
           FROM songs s JOIN albums a USING (album_id) JOIN bands b USING (band_id)
           WHERE s.name = 'Pink Venom'"""
    ).fetchall()
    assert rows == [("BLACKPINK", "Born Pink", 2022, "Pink Venom")]


def test_ensure_db_rebuilds_outdated_schema(tmp_path):
    db_path, links_path = tmp_path / "old.db", tmp_path / "links.json"
    old = sqlite3.connect(db_path)
    old.executescript(
        """CREATE TABLE bands (band_id INTEGER PRIMARY KEY, name TEXT, members TEXT);
           CREATE TABLE songs (song_id INTEGER PRIMARY KEY, band_id INTEGER, title TEXT,
                               album TEXT, youtube_link TEXT);
           INSERT INTO bands (name) VALUES ('old');"""
    )
    old.close()

    ensure_db(db_path, links_path=links_path, finder=fake_finder)
    c = connect(db_path)
    columns = [row[1] for row in c.execute("PRAGMA table_info(songs)")]
    assert c.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert len(list_albums(c)) == len(seed_albums())
    c.close()
    assert "album_id" in columns and "album" not in columns and "band_id" not in columns


def test_get_band(conn):
    band = get_band(conn, 1)
    assert band.name == "BLACKPINK"
    assert "Lisa" in band.members
    assert get_band(conn, 9999) is None
