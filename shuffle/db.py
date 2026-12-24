import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "shuffle.db"
DEFAULT_SEED_PATH = ROOT / "data" / "seed.json"

SCHEMA = """
DROP TABLE IF EXISTS songs;
DROP TABLE IF EXISTS bands;

CREATE TABLE bands (
    band_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE,
    members TEXT
);

CREATE TABLE songs (
    song_id      INTEGER PRIMARY KEY,
    band_id      INTEGER NOT NULL REFERENCES bands(band_id),
    title        TEXT NOT NULL,
    album        TEXT NOT NULL,
    youtube_link TEXT
);
"""


@dataclass(frozen=True)
class Band:
    band_id: int
    name: str
    members: str | None


@dataclass(frozen=True)
class Song:
    song_id: int
    band_id: int
    title: str
    album: str
    youtube_link: str | None


Catalog = dict[int, dict[str, list[Song]]]


def connect(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def seed(conn: sqlite3.Connection, seed_path: Path | str = DEFAULT_SEED_PATH) -> None:
    """Drop and recreate both tables, then load them from the seed JSON."""
    data = json.loads(Path(seed_path).read_text(encoding="utf-8"))
    with conn:
        conn.executescript(SCHEMA)
        for band in data["bands"]:
            cur = conn.execute(
                "INSERT INTO bands (name, members) VALUES (?, ?)",
                (band["name"], band["members"]),
            )
            band_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO songs (band_id, title, album, youtube_link) VALUES (?, ?, ?, ?)",
                [
                    (band_id, track, album["title"], None)
                    for album in band["albums"]
                    for track in album["tracks"]
                ],
            )


def ensure_db(db_path: Path | str = DEFAULT_DB_PATH, seed_path: Path | str = DEFAULT_SEED_PATH) -> None:
    if Path(db_path).exists():
        return
    conn = connect(db_path)
    try:
        seed(conn, seed_path)
    finally:
        conn.close()


def list_bands(conn: sqlite3.Connection) -> list[Band]:
    rows = conn.execute("SELECT band_id, name, members FROM bands ORDER BY band_id").fetchall()
    return [Band(*row) for row in rows]


def get_band(conn: sqlite3.Connection, band_id: int) -> Band | None:
    row = conn.execute(
        "SELECT band_id, name, members FROM bands WHERE band_id = ?", (band_id,)
    ).fetchone()
    return Band(*row) if row else None


def load_catalog(conn: sqlite3.Connection) -> Catalog:
    catalog: Catalog = {}
    rows = conn.execute(
        "SELECT song_id, band_id, title, album, youtube_link FROM songs ORDER BY song_id"
    ).fetchall()
    for row in rows:
        song = Song(*row)
        catalog.setdefault(song.band_id, {}).setdefault(song.album, []).append(song)
    return catalog
