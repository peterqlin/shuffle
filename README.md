# Shuffle

Proof of concept: pick a K-pop girl group and Shuffle plays a random song from one of its albums. Then choose what's next:

1. **Another song from this album**: the next song in that album's shuffled queue. The queue reshuffles once every song has played.
2. **Different album**: the next song from another of the group's albums.
3. **Different band**: a random song from a random album of a different group.

Nothing actually plays yet. `youtube_link` is empty for every song.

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

`data/seed.json` holds the 2 most recent studio albums or EPs for 10 groups, taken from English Wikipedia in December 2026. Only main-market releases count, so there are no Japanese albums, single albums or compilations. Track lists are standard editions. `scripts/seed_db.py` drops and rebuilds the `bands` and `songs` tables in SQLite (`shuffle.db`).
