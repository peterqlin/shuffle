import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shuffle.db import DEFAULT_DB_PATH, connect, seed  # noqa: E402


def main() -> None:
    conn = connect(DEFAULT_DB_PATH)
    try:
        seed(conn)
        bands, albums, songs = conn.execute(
            "SELECT COUNT(DISTINCT band_id), COUNT(DISTINCT band_id || '|' || album), COUNT(*) FROM songs"
        ).fetchone()
    finally:
        conn.close()
    print(f"Seeded {DEFAULT_DB_PATH}: {bands} bands, {albums} albums, {songs} songs")


if __name__ == "__main__":
    main()
