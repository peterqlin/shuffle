import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shuffle.db import DEFAULT_DB_PATH, connect, populate_youtube_links, seed, use_lyric_videos  # noqa: E402


def report(band_name: str, title: str, url: str | None) -> None:
    print(f"  {'ok  ' if url else 'MISS'} {band_name} - {title}: {url or 'no embeddable video found'}")


def main() -> None:
    conn = connect(DEFAULT_DB_PATH)
    try:
        seed(conn)
        bands, albums, songs = conn.execute(
            "SELECT (SELECT COUNT(*) FROM bands), (SELECT COUNT(*) FROM albums), (SELECT COUNT(*) FROM songs)"
        ).fetchone()
        print(f"Seeded {DEFAULT_DB_PATH}: {bands} bands, {albums} albums, {songs} songs")
        print("Switching songs to Jaeguchi lyric videos...")
        switched = use_lyric_videos(conn, on_result=lambda band, title, url: print(f"  lyric {band} - {title}: {url}"))
        print(f"Switched {switched} songs to lyric videos.")
        print("Looking up YouTube videos for songs not in the links cache...")
        found, missing = populate_youtube_links(conn, on_result=report)
        linked = conn.execute("SELECT COUNT(*) FROM songs WHERE youtube_link IS NOT NULL").fetchone()[0]
    finally:
        conn.close()
    print(f"Found {found} new videos; {linked}/{songs} songs have a video, {missing} without.")


if __name__ == "__main__":
    main()
