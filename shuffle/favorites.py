import json
from pathlib import Path

from shuffle.db import ROOT

DEFAULT_FAVORITES_PATH = ROOT / "data" / "favorites.json"

FavoriteKey = tuple[str, str, str]
"""A song's band name, album name and title, which stay the same when the database is rebuilt."""


def load_favorites(path: Path | str = DEFAULT_FAVORITES_PATH) -> set[FavoriteKey]:
    path = Path(path)
    if not path.exists():
        return set()
    data: dict[str, dict[str, list[str]]] = json.loads(path.read_text(encoding="utf-8"))
    return {(band, album, song) for band, albums in data.items() for album, songs in albums.items() for song in songs}


def save_favorites(favorites: set[FavoriteKey], path: Path | str = DEFAULT_FAVORITES_PATH) -> None:
    """Write favorites grouped by band, then album, as a list of song titles."""
    data: dict[str, dict[str, list[str]]] = {}
    for band, album, song in sorted(favorites):
        data.setdefault(band, {}).setdefault(album, []).append(song)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def toggle_favorite(key: FavoriteKey, path: Path | str = DEFAULT_FAVORITES_PATH) -> set[FavoriteKey]:
    """Star the song, or unstar it if it's already starred; returns the updated favorites."""
    favorites = load_favorites(path)
    favorites ^= {key}
    save_favorites(favorites, path)
    return favorites
