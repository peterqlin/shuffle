import random
from dataclasses import replace

import pytest

from shuffle.db import Song
from shuffle.player import AUTO_NEXT_WEIGHTS, Shuffler


def make_catalog() -> dict:
    catalog = {}
    song_id = 0
    for band_id, albums in {1: {10: 4, 11: 3}, 2: {20: 5, 21: 2}, 3: {30: 1}}.items():
        catalog[band_id] = {}
        for album_id, count in albums.items():
            songs = []
            for n in range(count):
                song_id += 1
                songs.append(Song(song_id, band_id, f"{album_id}-{n}", album_id, None))
            catalog[band_id][album_id] = songs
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
    size = len(shuffler.catalog[1][first.album_id])
    played = [first] + [shuffler.same_album() for _ in range(size - 1)]
    assert {s.album_id for s in played} == {first.album_id}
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
        assert after.album_id != before.album_id


def test_different_album_with_one_album_stays(shuffler):
    shuffler.start(3)
    assert shuffler.different_album().album_id == 30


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
    assert back.album_id == first.album_id
    assert back not in (first, second)


def test_history_records_every_play(shuffler):
    shuffler.start(1)
    shuffler.same_album()
    shuffler.different_band()
    assert len(shuffler.history) == 3
    assert shuffler.history[-1] == shuffler.current


def test_auto_next_follows_60_30_10_weights(shuffler, monkeypatch):
    shuffler.start(1)
    counts = {name: 0 for name in AUTO_NEXT_WEIGHTS}
    for name in counts:
        monkeypatch.setattr(shuffler, name, lambda name=name: counts.__setitem__(name, counts[name] + 1))
    trials = 20_000
    for _ in range(trials):
        shuffler.auto_next()
    for name, weight in AUTO_NEXT_WEIGHTS.items():
        assert counts[name] / trials == pytest.approx(weight / 100, abs=0.015)
    assert list(AUTO_NEXT_WEIGHTS.values()) == [60, 30, 10]


def test_auto_next_plays_a_real_next_song(shuffler):
    shuffler.start(1)
    for _ in range(100):
        before = shuffler.current
        after = shuffler.auto_next()
        assert after is shuffler.current
        only_song = len(shuffler.catalog[before.band_id][before.album_id]) == 1
        assert after != before or only_song


@pytest.mark.parametrize("option", list(AUTO_NEXT_WEIGHTS))
def test_auto_next_always_plays_locked_option(shuffler, monkeypatch, option):
    shuffler.start(1)
    shuffler.toggle_lock(option)
    counts = {name: 0 for name in AUTO_NEXT_WEIGHTS}
    for name in counts:
        monkeypatch.setattr(shuffler, name, lambda name=name: counts.__setitem__(name, counts[name] + 1))
    for _ in range(200):
        shuffler.auto_next()
    assert counts == {name: 200 if name == option else 0 for name in AUTO_NEXT_WEIGHTS}


def test_toggle_lock_switches_and_unlocks(shuffler):
    shuffler.toggle_lock("same_album")
    assert shuffler.locked_option == "same_album"
    shuffler.toggle_lock("different_album")
    assert shuffler.locked_option == "different_album"
    shuffler.toggle_lock("different_album")
    assert shuffler.locked_option is None
    with pytest.raises(ValueError):
        shuffler.toggle_lock("start")


def test_song_ended_advances_only_for_current_song(shuffler):
    first = shuffler.start(1)
    assert shuffler.song_ended(first.song_id + 1000) is None
    assert shuffler.current == first
    nxt = shuffler.song_ended(first.song_id)
    assert nxt is shuffler.current and nxt != first
    assert shuffler.song_ended(first.song_id) is None
    assert len(shuffler.history) == 2


def test_replace_song_updates_every_copy(shuffler):
    first = shuffler.start(1)
    shuffler.same_album()
    shuffler.same_album()
    current = shuffler.current
    updated = replace(current, youtube_link="https://www.youtube.com/watch?v=VQo4hyWfBQ4")

    shuffler.replace_song(updated)

    assert shuffler.current == updated
    assert shuffler.history[-1] == updated
    assert updated in shuffler.catalog[1][current.album_id]
    assert current not in shuffler.catalog[1][current.album_id]
    assert shuffler.history[0] == first


def test_replace_song_keeps_queue_order(shuffler):
    shuffler.start(1)
    key = (1, shuffler.current.album_id)
    queued = list(shuffler.queues[key])
    target = queued[0]
    updated = replace(target, youtube_link="https://www.youtube.com/watch?v=VQo4hyWfBQ4")

    shuffler.replace_song(updated)

    assert [s.song_id for s in shuffler.queues[key]] == [s.song_id for s in queued]
    assert shuffler.same_album() == updated


def test_song_ended_before_start_does_nothing(shuffler):
    assert shuffler.song_ended(1) is None


def test_options_require_start(shuffler):
    with pytest.raises(RuntimeError):
        shuffler.same_album()


def songs_by_id(shuffler, ids):
    return [s for albums in shuffler.catalog.values() for songs in albums.values() for s in songs if s.song_id in ids]


def test_playlist_plays_every_song_before_repeating(shuffler):
    playlist = songs_by_id(shuffler, {1, 6, 12, 15})
    played = [shuffler.start_playlist(playlist)] + [shuffler.next_in_playlist() for _ in range(3)]
    assert sorted(s.song_id for s in played) == [1, 6, 12, 15]
    for _ in range(50):
        before = shuffler.current
        assert shuffler.auto_next() != before


def test_playlist_ignores_locked_option(shuffler):
    shuffler.toggle_lock("different_band")
    playlist = songs_by_id(shuffler, {1, 2})
    shuffler.start_playlist(playlist)
    for _ in range(20):
        assert shuffler.auto_next().song_id in {1, 2}


def test_album_options_leave_playlist(shuffler):
    shuffler.start_playlist(songs_by_id(shuffler, {1, 2}))
    shuffler.different_band()
    assert shuffler.playlist is None
    assert shuffler.current.band_id != 1


def test_update_playlist_drops_removed_songs_from_queue(shuffler):
    shuffler.start_playlist(songs_by_id(shuffler, {1, 2, 3}))
    shuffler.update_playlist(songs_by_id(shuffler, {1, 2}))
    for _ in range(10):
        assert shuffler.next_in_playlist().song_id in {1, 2}
    shuffler.update_playlist([])
    assert shuffler.playlist is None
    with pytest.raises(RuntimeError):
        shuffler.next_in_playlist()


def test_update_playlist_without_playlist_does_nothing(shuffler):
    shuffler.start(1)
    shuffler.update_playlist(songs_by_id(shuffler, {1}))
    assert shuffler.playlist is None


def test_start_playlist_rejects_empty(shuffler):
    with pytest.raises(ValueError):
        shuffler.start_playlist([])


def test_enqueue_with_empty_queue_plays_now_and_drops_song_from_album_queue(shuffler):
    shuffler.start(1)
    target = shuffler.catalog[2][20][3]
    assert shuffler.enqueue(target) is True
    assert shuffler.current == shuffler.history[-1] == target
    assert not shuffler.up_next
    rest = [shuffler.same_album() for _ in range(4)]
    assert target not in rest
    assert {s.album_id for s in rest} == {20}


def test_queue_plays_in_order_before_autoplay(shuffler):
    shuffler.start(1)
    first, second, third = shuffler.catalog[2][20][0], shuffler.catalog[3][30][0], shuffler.catalog[2][21][1]
    assert shuffler.enqueue(first) is True
    assert shuffler.enqueue(second) is False
    assert shuffler.enqueue(third) is False
    assert shuffler.current == first
    assert list(shuffler.up_next) == [second, third]

    assert shuffler.song_ended(first.song_id) == second
    assert shuffler.song_ended(second.song_id) == third
    assert not shuffler.up_next
    assert shuffler.playing_queued
    after = shuffler.song_ended(third.song_id)
    assert after is shuffler.current
    assert not shuffler.playing_queued


def test_enqueue_plays_now_again_once_autoplay_resumes(shuffler):
    shuffler.start(1)
    first = shuffler.catalog[2][20][0]
    shuffler.enqueue(first)
    shuffler.song_ended(first.song_id)
    target = shuffler.catalog[3][30][0]
    assert shuffler.enqueue(target) is True
    assert shuffler.current == target


def test_options_keep_queue_for_next_autoplay(shuffler):
    shuffler.start(1)
    first, second = shuffler.catalog[2][20][0], shuffler.catalog[3][30][0]
    shuffler.enqueue(first)
    shuffler.enqueue(second)
    shuffler.different_album()
    assert list(shuffler.up_next) == [second]
    assert shuffler.enqueue(first) is False
    assert shuffler.song_ended(shuffler.current.song_id) == second


def test_queue_comes_before_locked_option_and_playlist(shuffler):
    shuffler.toggle_lock("different_band")
    favorite = songs_by_id(shuffler, {1})
    shuffler.start_playlist(favorite)
    queued, later = shuffler.catalog[2][20][0], shuffler.catalog[2][20][1]
    shuffler.enqueue(queued)
    shuffler.enqueue(later)
    assert shuffler.song_ended(queued.song_id) == later
    assert shuffler.song_ended(later.song_id) == favorite[0]


def test_remove_from_queue(shuffler):
    shuffler.start(1)
    a, b, c = (shuffler.catalog[2][20][n] for n in range(3))
    for song in (a, b, c):
        shuffler.enqueue(song)
    shuffler.remove_from_queue(0)
    assert list(shuffler.up_next) == [c]


def test_replace_song_updates_queued_copy(shuffler):
    shuffler.start(1)
    a, b = shuffler.catalog[2][20][0], shuffler.catalog[2][20][1]
    shuffler.enqueue(a)
    shuffler.enqueue(b)
    updated = replace(b, youtube_link="https://www.youtube.com/watch?v=VQo4hyWfBQ4")
    shuffler.replace_song(updated)
    assert list(shuffler.up_next) == [updated]
