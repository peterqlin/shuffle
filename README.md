# Shuffle

Proof of concept: pick a K-pop girl group and Shuffle plays a random song from one of its albums in a small YouTube player. Then choose what's next:

1. **Another song from this album**: the next song in that album's shuffled queue. The queue reshuffles once every song has played.
2. **Different album**: the next song from another of the group's albums.
3. **Different band**: a random song from a random album of a different group.

Each choice starts the next song right away. When a song finishes on its own, Shuffle picks the next one for you: option 1 60% of the time, option 2 30% and option 3 10% (`AUTO_NEXT_WEIGHTS` in `shuffle/player.py`).

If a song has no video, the player is replaced by a "Search for a video" link to YouTube search results. Those songs can't end on their own, so pick an option to move on.

The player (`shuffle/youtube_player.py`) is a Streamlit custom component that uses YouTube's IFrame API so it can report when a video ends. One player is kept for the session and loads each new video in place.

## Run

```sh
uv sync
uv run python scripts/seed_db.py   # optional: the app builds shuffle.db on first run
uv run streamlit run app.py
```

## Test

```sh
uv run pytest
```

## Data

`data/seed.json` holds every studio album and EP for 15 groups, taken from English Wikipedia in December 2026. tripleS includes its sub-unit releases, with the unit noted on each album as `unit`. Only main-market releases count, so there are no Japanese albums, single albums or compilations. Track lists are standard editions. `scripts/seed_db.py` drops and rebuilds the SQLite database (`shuffle.db`):

- `bands`: `band_id`, `name`, `members`
- `albums`: `album_id`, `band_id` (references `bands`), `name`, `release_year`
- `songs`: `song_id`, `name`, `album_id` (references `albums`), `youtube_link`. A song's band is its album's band.

The schema version is stored in `PRAGMA user_version`. If the app finds an older `shuffle.db`, it rebuilds it from the seed file and the links cache.

### YouTube links

During setup, each song's `youtube_link` is filled in automatically by `shuffle/youtube.py`. It searches YouTube with `yt-dlp` (no API key needed) and keeps a result only if all of these hold:

- it comes from a trusted channel: the group's own verified channel, its label's verified channel (for example HYBE LABELS, JYP Entertainment or SMTOWN), or its auto-generated "Artist - Topic" channel;
- its title is the song's title once band names and tags such as "Official MV" are removed;
- it isn't an alternate version: sped up, remix, live, instrumental, another language and similar are rejected, while visual-only variants (member or performance versions, visualizers) are allowed but ranked lower;
- YouTube allows it to be embedded.

To swap a video by hand, use the box under the player. **Find another video** opens a YouTube search for the song's official audio in a new tab. Paste the link you want and press **Save**. The link must be a YouTube video that can be embedded. It's saved to `songs.youtube_link` and to the links cache, so rebuilding the database keeps it. Songs without a video show the same box, labelled "Add a video".

Results are cached in `data/youtube_links.json`, so rebuilding the database doesn't search again. Only songs that are missing a link are looked up. To redo a song's lookup, delete its entry from the cache and run `scripts/seed_db.py`.
