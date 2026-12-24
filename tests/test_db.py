import json
import sqlite3

import pytest

from shuffle.db import (
    DEFAULT_SEED_PATH,
    connect,
    ensure_db,
    get_band,
    list_bands,
    load_catalog,
    load_links,
    populate_youtube_links,
    save_links,
    seed,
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

    tally = conn.execute("SELECT youtube_link FROM songs WHERE title = 'Tally'").fetchone()[0]
    assert tally is None
    venom = conn.execute("SELECT youtube_link FROM songs WHERE title = 'Pink Venom'").fetchone()[0]
    assert venom == fake_finder("BLACKPINK", "Pink Venom")
    assert load_links(links_path)["BLACKPINK"]["Born Pink"]["Pink Venom"] == venom
    assert "Tally" not in load_links(links_path)["BLACKPINK"]["Born Pink"]


def test_populate_only_looks_up_missing_links(conn, tmp_path):
    links_path = tmp_path / "links.json"
    populate_youtube_links(conn, fake_finder, links_path)
    looked_up = []
    populate_youtube_links(conn, lambda b, t: looked_up.append(t), links_path)
    assert looked_up == ["Tally"]


def test_seed_applies_cached_links(tmp_path):
    links_path = tmp_path / "links.json"
    save_links({"ITZY": {"Motto": {"Glitch": "https://www.youtube.com/watch?v=abcdefghijk"}}}, links_path)
    c = connect(tmp_path / "cached.db")
    seed(c, links_path=links_path)
    rows = c.execute("SELECT title FROM songs WHERE youtube_link IS NOT NULL").fetchall()
    c.close()
    assert rows == [("Glitch",)]


def test_ensure_db_builds_and_populates_once(tmp_path):
    db_path, links_path = tmp_path / "new.db", tmp_path / "links.json"
    calls = []

    def finder(band_name, title):
        calls.append(title)
        return fake_finder(band_name, title)

    ensure_db(db_path, links_path=links_path, finder=finder)
    first_run = len(calls)
    ensure_db(db_path, links_path=links_path, finder=finder)
    assert first_run > 0 and len(calls) == first_run
    c = connect(db_path)
    missing = c.execute("SELECT COUNT(*) FROM songs WHERE youtube_link IS NULL").fetchone()[0]
    c.close()
    assert missing == 1


def test_shipped_links_cache_covers_most_songs(tmp_path):
    c = connect(tmp_path / "shipped.db")
    seed(c)
    linked, total = c.execute("SELECT COUNT(youtube_link), COUNT(*) FROM songs").fetchone()
    c.close()
    assert linked / total > 0.9


def test_seed_matches_seed_file(conn):
    data = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    expected_songs = sum(len(a["tracks"]) for b in data["bands"] for a in b["albums"])
    assert len(list_bands(conn)) == len(data["bands"]) == 10
    assert conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0] == expected_songs


def test_every_band_has_two_albums(conn):
    catalog = load_catalog(conn)
    for band in list_bands(conn):
        assert len(catalog[band.band_id]) == 2, band.name


def test_seed_is_idempotent(conn):
    before = conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]
    seed(conn)
    assert conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0] == before
    assert len(list_bands(conn)) == 10


def test_foreign_key_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO songs (band_id, title, album) VALUES (9999, 'x', 'y')")


def test_title_and_album_not_null(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO songs (band_id, title, album) VALUES (1, NULL, 'y')")


def test_get_band(conn):
    band = get_band(conn, 1)
    assert band.name == "BLACKPINK"
    assert "Lisa" in band.members
    assert get_band(conn, 9999) is None
