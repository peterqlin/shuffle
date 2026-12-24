import random

import pytest

from shuffle.db import Song
from shuffle.player import Shuffler


def make_catalog() -> dict:
    catalog = {}
    song_id = 0
    for band_id, albums in {1: {"A": 4, "B": 3}, 2: {"C": 5, "D": 2}, 3: {"E": 1}}.items():
        catalog[band_id] = {}
        for album, count in albums.items():
            songs = []
            for n in range(count):
                song_id += 1
                songs.append(Song(song_id, band_id, f"{album}{n}", album, None))
            catalog[band_id][album] = songs
    return catalog


@pytest.fixture
def shuffler() -> Shuffler:
    return Shuffler(make_catalog(), rng=random.Random(42))


def test_start_plays_song_from_chosen_band(shuffler):
    song = shuffler.start(2)
    assert song.band_id == 2
    assert shuffler.current == song


def test_same_album_plays_every_song_before_repeating(shuffler):
    first = shuffler.start(1)
    size = len(shuffler.catalog[1][first.album])
    played = [first] + [shuffler.same_album() for _ in range(size - 1)]
    assert {s.album for s in played} == {first.album}
    assert len(set(played)) == size


def test_reshuffle_never_repeats_song_back_to_back():
    for seed in range(200):
        s = Shuffler(make_catalog(), rng=random.Random(seed))
        prev = s.start(1)
        for _ in range(30):
            nxt = s.same_album()
            assert nxt != prev
            prev = nxt


def test_single_song_album_repeats(shuffler):
    song = shuffler.start(3)
    assert shuffler.same_album() == song


def test_different_album_changes_album(shuffler):
    shuffler.start(1)
    for _ in range(50):
        before = shuffler.current
        after = shuffler.different_album()
        assert after.band_id == before.band_id
        assert after.album != before.album


def test_different_album_with_one_album_stays(shuffler):
    shuffler.start(3)
    assert shuffler.different_album().album == "E"


def test_different_band_changes_band(shuffler):
    shuffler.start(1)
    for _ in range(50):
        before = shuffler.current
        assert shuffler.different_band().band_id != before.band_id


def test_album_queue_resumes_after_leaving(shuffler):
    first = shuffler.start(1)
    second = shuffler.same_album()
    shuffler.different_album()
    back = shuffler.different_album()
    assert back.album == first.album
    assert back not in (first, second)


def test_history_records_every_play(shuffler):
    shuffler.start(1)
    shuffler.same_album()
    shuffler.different_band()
    assert len(shuffler.history) == 3
    assert shuffler.history[-1] == shuffler.current


def test_options_require_start(shuffler):
    with pytest.raises(RuntimeError):
        shuffler.same_album()
