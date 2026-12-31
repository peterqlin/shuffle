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
        self.locked_option: str | None = None
        self.playlist: list[Song] | None = None
        self.playlist_queue: deque[Song] = deque()
        self.up_next: deque[Song] = deque()
        self.playing_queued = False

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
        self.playlist = None
        return self._play(song)

    def _play(self, song: Song, queued: bool = False) -> Song:
        self.current = song
        self.playing_queued = queued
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

    def _play_queued(self, song: Song) -> Song:
        """Play a song the user picked, taking it out of its album's queue so it doesn't come up
        again before the rest of the album."""
        key = (song.band_id, song.album_id)
        self.last_played[key] = song
        queue = self.queues.get(key) or self._refill(key)
        self.queues[key] = deque(s for s in queue if s.song_id != song.song_id)
        return self._play(song, queued=True)

    def enqueue(self, song: Song) -> bool:
        """Add a song to the up-next queue, which plays before autoplay picks anything. If the queue
        is empty and the song playing wasn't queued, the song plays now instead. Returns whether it
        started playing."""
        if self.up_next or self.playing_queued:
            self.up_next.append(song)
            return False
        self._play_queued(song)
        return True

    def remove_from_queue(self, index: int) -> None:
        del self.up_next[index]

    def start_playlist(self, songs: list[Song]) -> Song:
        """Shuffle through only these songs until one of the album or band options is chosen."""
        if not songs:
            raise ValueError("playlist is empty")
        self.playlist = list(songs)
        self.playlist_queue = deque()
        return self.next_in_playlist()

    def next_in_playlist(self) -> Song:
        if not self.playlist:
            raise RuntimeError("no playlist is playing; call start_playlist() first")
        if not self.playlist_queue:
            songs = list(self.playlist)
            self.rng.shuffle(songs)
            if len(songs) > 1 and songs[0] == self.current:
                swap = self.rng.randrange(1, len(songs))
                songs[0], songs[swap] = songs[swap], songs[0]
            self.playlist_queue = deque(songs)
        return self._play(self.playlist_queue.popleft())

    def update_playlist(self, songs: list[Song]) -> None:
        """Change which songs the playing playlist holds, keeping the queued order of those that stay.
        An empty playlist stops playlist mode."""
        if self.playlist is None:
            return
        if not songs:
            self.playlist = None
            self.playlist_queue = deque()
            return
        ids = {s.song_id for s in songs}
        self.playlist = list(songs)
        self.playlist_queue = deque(s for s in self.playlist_queue if s.song_id in ids)

    def replace_song(self, song: Song) -> None:
        """Swap in an updated copy of a song (e.g. a new youtube_link) everywhere it's held."""

        def swap(held: Song) -> Song:
            return song if held.song_id == song.song_id else held

        album = self.catalog[song.band_id][song.album_id]
        album[:] = [swap(s) for s in album]
        for key, queue in self.queues.items():
            self.queues[key] = deque(swap(s) for s in queue)
        self.last_played = {key: swap(s) for key, s in self.last_played.items()}
        self.history = [swap(s) for s in self.history]
        if self.playlist is not None:
            self.playlist = [swap(s) for s in self.playlist]
        self.playlist_queue = deque(swap(s) for s in self.playlist_queue)
        self.up_next = deque(swap(s) for s in self.up_next)
        if self.current is not None:
            self.current = swap(self.current)

    def toggle_lock(self, option: str) -> None:
        """Lock auto-play to one option, or unlock it if that option is already locked."""
        if option not in AUTO_NEXT_WEIGHTS:
            raise ValueError(f"unknown option {option!r}")
        self.locked_option = None if self.locked_option == option else option

    def auto_next(self) -> Song:
        """Play the next song in the up-next queue if there is one, or the next playlist song while a
        playlist is playing. Otherwise play the locked option if there is one, or pick one of the
        three options at random, weighted by AUTO_NEXT_WEIGHTS."""
        self._require_current()
        if self.up_next:
            return self._play_queued(self.up_next.popleft())
        if self.playlist:
            return self.next_in_playlist()
        if self.locked_option is not None:
            return getattr(self, self.locked_option)()
        option = self.rng.choices(list(AUTO_NEXT_WEIGHTS), weights=list(AUTO_NEXT_WEIGHTS.values()))[0]
        return getattr(self, option)()

    def song_ended(self, song_id: int) -> Song | None:
        """Auto-play the next song if the song that ended is still the one playing."""
        if self.current is None or self.current.song_id != song_id:
            return None
        return self.auto_next()
