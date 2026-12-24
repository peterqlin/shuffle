import json
import sqlite3

import pytest

from shuffle.db import DEFAULT_SEED_PATH, connect, get_band, list_bands, load_catalog, seed


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "test.db")
    seed(c)
    yield c
    c.close()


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
