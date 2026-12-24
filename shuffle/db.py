import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "shuffle.db"
DEFAULT_SEED_PATH = ROOT / "data" / "seed.json"
DEFAULT_LINKS_PATH = ROOT / "data" / "youtube_links.json"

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
Links = dict[str, dict[str, dict[str, str]]]
Finder = Callable[[str, str], str | None]


def connect(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def load_links(links_path: Path | str = DEFAULT_LINKS_PATH) -> Links:
    path = Path(links_path)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_links(links: Links, links_path: Path | str = DEFAULT_LINKS_PATH) -> None:
    Path(links_path).write_text(
        json.dumps(links, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )


def seed(
    conn: sqlite3.Connection,
    seed_path: Path | str = DEFAULT_SEED_PATH,
    links_path: Path | str = DEFAULT_LINKS_PATH,
) -> None:
    """Drop and recreate both tables, then load them from the seed JSON and the links cache."""
    data = json.loads(Path(seed_path).read_text(encoding="utf-8"))
    links = load_links(links_path)
    with conn:
        conn.executescript(SCHEMA)
        for band in data["bands"]:
            cur = conn.execute(
                "INSERT INTO bands (name, members) VALUES (?, ?)",
                (band["name"], band["members"]),
            )
            band_id = cur.lastrowid
            band_links = links.get(band["name"], {})
            conn.executemany(
                "INSERT INTO songs (band_id, title, album, youtube_link) VALUES (?, ?, ?, ?)",
                [
                    (band_id, track, album["title"], band_links.get(album["title"], {}).get(track))
                    for album in band["albums"]
                    for track in album["tracks"]
                ],
            )


def populate_youtube_links(
    conn: sqlite3.Connection,
    finder: Finder | None = None,
    links_path: Path | str = DEFAULT_LINKS_PATH,
    on_result: Callable[[str, str, str | None], None] | None = None,
) -> tuple[int, int]:
    """Look up a video for every song without a youtube_link, saving hits to the DB and the cache.

    Returns (found, still_missing).
    """
    if finder is None:
        from shuffle.youtube import find_video_url as finder

    rows = conn.execute(
        """SELECT s.song_id, b.name, s.album, s.title
           FROM songs s JOIN bands b USING (band_id)
           WHERE s.youtube_link IS NULL ORDER BY s.song_id"""
    ).fetchall()
    links = load_links(links_path)
    found = 0
    for song_id, band_name, album, title in rows:
        url = finder(band_name, title)
        if on_result:
            on_result(band_name, title, url)
        if url is None:
            continue
        found += 1
        with conn:
            conn.execute("UPDATE songs SET youtube_link = ? WHERE song_id = ?", (url, song_id))
        links.setdefault(band_name, {}).setdefault(album, {})[title] = url
        save_links(links, links_path)
    return found, len(rows) - found


def ensure_db(
    db_path: Path | str = DEFAULT_DB_PATH,
    seed_path: Path | str = DEFAULT_SEED_PATH,
    links_path: Path | str = DEFAULT_LINKS_PATH,
    finder: Finder | None = None,
) -> None:
    """Build the database on first run, filling in YouTube links."""
    if Path(db_path).exists():
        return
    conn = connect(db_path)
    try:
        seed(conn, seed_path, links_path)
        populate_youtube_links(conn, finder, links_path)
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
