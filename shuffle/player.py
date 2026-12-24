import random
from collections import deque

from shuffle.db import Catalog, Song

AUTO_NEXT_WEIGHTS = {"same_album": 60, "different_album": 30, "different_band": 10}


class Shuffler:
    """Keeps one shuffled queue per album and moves through them."""

    def __init__(self, catalog: Catalog, rng: random.Random | None = None):
        if not catalog:
            raise ValueError("catalog is empty")
        self.catalog = catalog
        self.rng = rng or random.Random()
        self.queues: dict[tuple[int, int], deque[Song]] = {}
        self.last_played: dict[tuple[int, int], Song] = {}
        self.current: Song | None = None
        self.history: list[Song] = []

    def _refill(self, key: tuple[int, int]) -> deque[Song]:
        band_id, album_id = key
        songs = list(self.catalog[band_id][album_id])
        self.rng.shuffle(songs)
        last = self.last_played.get(key)
        if len(songs) > 1 and songs[0] == last:
            swap = self.rng.randrange(1, len(songs))
            songs[0], songs[swap] = songs[swap], songs[0]
        queue = deque(songs)
        self.queues[key] = queue
        return queue

    def _next_from(self, band_id: int, album_id: int) -> Song:
        key = (band_id, album_id)
        queue = self.queues.get(key)
        if not queue:
            queue = self._refill(key)
        song = queue.popleft()
        self.last_played[key] = song
        self.current = song
        self.history.append(song)
        return song

    def _require_current(self) -> Song:
        if self.current is None:
            raise RuntimeError("nothing is playing yet; call start() first")
        return self.current

    def start(self, band_id: int) -> Song:
        album_id = self.rng.choice(sorted(self.catalog[band_id]))
        return self._next_from(band_id, album_id)

    def same_album(self) -> Song:
        current = self._require_current()
        return self._next_from(current.band_id, current.album_id)

    def different_album(self) -> Song:
        current = self._require_current()
        albums = sorted(self.catalog[current.band_id])
        others = [a for a in albums if a != current.album_id] or albums
        return self._next_from(current.band_id, self.rng.choice(others))

    def different_band(self) -> Song:
        current = self._require_current()
        bands = sorted(self.catalog)
        others = [b for b in bands if b != current.band_id] or bands
        return self.start(self.rng.choice(others))

    def auto_next(self) -> Song:
        """Pick one of the three options at random, weighted by AUTO_NEXT_WEIGHTS."""
        self._require_current()
        option = self.rng.choices(list(AUTO_NEXT_WEIGHTS), weights=list(AUTO_NEXT_WEIGHTS.values()))[0]
        return getattr(self, option)()

    def song_ended(self, song_id: int) -> Song | None:
        """Auto-play the next song if the song that ended is still the one playing."""
        if self.current is None or self.current.song_id != song_id:
            return None
        return self.auto_next()
