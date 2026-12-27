import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "shuffle.db"
DEFAULT_SEED_PATH = ROOT / "data" / "seed.json"
DEFAULT_LINKS_PATH = ROOT / "data" / "youtube_links.json"

SCHEMA_VERSION = 5

SCHEMA = f"""
DROP TABLE IF EXISTS songs;
DROP TABLE IF EXISTS albums;
DROP TABLE IF EXISTS bands;

CREATE TABLE bands (
    band_id INTEGER PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE,
    members TEXT
);

CREATE TABLE albums (
    album_id     INTEGER PRIMARY KEY,
    band_id      INTEGER NOT NULL REFERENCES bands(band_id),
    name         TEXT NOT NULL,
    release_year INTEGER
);

CREATE TABLE songs (
    song_id      INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    album_id     INTEGER NOT NULL REFERENCES albums(album_id),
    youtube_link TEXT
);

PRAGMA user_version = {SCHEMA_VERSION};
"""


@dataclass(frozen=True)
class Band:
    band_id: int
    name: str
    members: str | None


@dataclass(frozen=True)
class Album:
    album_id: int
    band_id: int
    name: str
    release_year: int | None


@dataclass(frozen=True)
class Song:
    """A song row, with band_id taken from the song's album."""

    song_id: int
    band_id: int
    name: str
    album_id: int
    youtube_link: str | None


Catalog = dict[int, dict[int, list[Song]]]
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
    """Drop and recreate all tables, then load them from the seed JSON and the links cache."""
    data = json.loads(Path(seed_path).read_text(encoding="utf-8"))
    links = load_links(links_path)
    with conn:
        conn.executescript(SCHEMA)
        for band in data["bands"]:
            band_id = conn.execute(
                "INSERT INTO bands (name, members) VALUES (?, ?)",
                (band["name"], band["members"]),
            ).lastrowid
            band_links = links.get(band["name"], {})
            for album in band["albums"]:
                album_id = conn.execute(
                    "INSERT INTO albums (band_id, name, release_year) VALUES (?, ?, ?)",
                    (band_id, album["title"], int(album["released"][:4])),
                ).lastrowid
                album_links = band_links.get(album["title"], {})
                conn.executemany(
                    "INSERT INTO songs (name, album_id, youtube_link) VALUES (?, ?, ?)",
                    [(track, album_id, album_links.get(track)) for track in album["tracks"]],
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
        """SELECT s.song_id, b.name, a.name, s.name
           FROM songs s
           JOIN albums a USING (album_id)
           JOIN bands b ON b.band_id = a.band_id
           WHERE s.youtube_link IS NULL ORDER BY s.song_id"""
    ).fetchall()
    links = load_links(links_path)
    found = 0
    for song_id, band_name, album_name, song_name in rows:
        url = finder(band_name, song_name)
        if on_result:
            on_result(band_name, song_name, url)
        if url is None:
            continue
        found += 1
        with conn:
            conn.execute("UPDATE songs SET youtube_link = ? WHERE song_id = ?", (url, song_id))
        links.setdefault(band_name, {}).setdefault(album_name, {})[song_name] = url
        save_links(links, links_path)
    return found, len(rows) - found


def use_lyric_videos(
    conn: sqlite3.Connection,
    finder: Finder | None = None,
    links_path: Path | str = DEFAULT_LINKS_PATH,
    on_result: Callable[[str, str, str], None] | None = None,
) -> int:
    """Point every song that has a Jaeguchi lyric video at it, replacing any saved link.

    Returns how many songs changed.
    """
    if finder is None:
        from shuffle.youtube import find_lyric_video as finder

    rows = conn.execute(
        """SELECT s.song_id, b.name, a.name, s.name, s.youtube_link
           FROM songs s
           JOIN albums a USING (album_id)
           JOIN bands b ON b.band_id = a.band_id
           ORDER BY s.song_id"""
    ).fetchall()
    changed = 0
    for song_id, band_name, album_name, song_name, current in rows:
        url = finder(band_name, song_name)
        if url is None or url == current:
            continue
        changed += 1
        if on_result:
            on_result(band_name, song_name, url)
        with conn:
            conn.execute("UPDATE songs SET youtube_link = ? WHERE song_id = ?", (url, song_id))
        links = load_links(links_path)
        links.setdefault(band_name, {}).setdefault(album_name, {})[song_name] = url
        save_links(links, links_path)
    return changed


def set_youtube_link(
    conn: sqlite3.Connection, song_id: int, url: str, links_path: Path | str = DEFAULT_LINKS_PATH
) -> None:
    """Point a song at a different video, in the DB and in the links cache so a rebuild keeps it."""
    row = conn.execute(
        """SELECT b.name, a.name, s.name
           FROM songs s
           JOIN albums a USING (album_id)
           JOIN bands b ON b.band_id = a.band_id
           WHERE s.song_id = ?""",
        (song_id,),
    ).fetchone()
    if row is None:
        raise KeyError(f"no song with song_id {song_id}")
    band_name, album_name, song_name = row
    with conn:
        conn.execute("UPDATE songs SET youtube_link = ? WHERE song_id = ?", (url, song_id))
    links = load_links(links_path)
    links.setdefault(band_name, {}).setdefault(album_name, {})[song_name] = url
    save_links(links, links_path)


def ensure_db(
    db_path: Path | str = DEFAULT_DB_PATH,
    seed_path: Path | str = DEFAULT_SEED_PATH,
    links_path: Path | str = DEFAULT_LINKS_PATH,
    finder: Finder | None = None,
) -> None:
    """Build the database on first run, or rebuild it if its schema is out of date, then look up
    a video for any song that still has none. Links already saved are never replaced."""
    conn = connect(db_path)
    try:
        if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            seed(conn, seed_path, links_path)
        if conn.execute("SELECT 1 FROM songs WHERE youtube_link IS NULL LIMIT 1").fetchone():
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


def list_albums(conn: sqlite3.Connection) -> dict[int, Album]:
    rows = conn.execute(
        "SELECT album_id, band_id, name, release_year FROM albums ORDER BY album_id"
    ).fetchall()
    return {row[0]: Album(*row) for row in rows}


def load_catalog(conn: sqlite3.Connection) -> Catalog:
    catalog: Catalog = {}
    rows = conn.execute(
        """SELECT s.song_id, a.band_id, s.name, s.album_id, s.youtube_link
           FROM songs s JOIN albums a USING (album_id)
           ORDER BY s.song_id"""
    ).fetchall()
    for row in rows:
        song = Song(*row)
        catalog.setdefault(song.band_id, {}).setdefault(song.album_id, []).append(song)
    return catalog
