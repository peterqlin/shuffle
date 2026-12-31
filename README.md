# Shuffle

Why this exists: I wanted to explore kpop girl groups without having to pay for spotify premium or manually sort through youtube playlists.

Pick an artist and Shuffle plays a random song from one of its albums in a small YouTube player. Then choose what's next:

1. **Another song from this album**: the next song in that album's shuffled queue. The queue reshuffles once every song has played.
2. **Different album**: the next song from another of the group's albums.
3. **Different band**: a random song from a random album of a different group.

Each choice starts the next song right away. When a song finishes on its own, Shuffle picks the next one for you: option 1 (60%), option 2 (30%), and option 3 (10%).

Each option has a lock button next to it. Lock an option to make it the only choice when a song finishes on its own. For example, lock option 1 to keep playing songs from the current album. Only one option can be locked at a time, and pressing the lock again unlocks it. The option buttons still work while one is locked.

Press **Star** next to a song's title to add it to your favorites, and press it again to remove it. On the start screen, **Shuffle favorites** under "Listen to your favorites" plays only your starred songs in a shuffled order, and plays each one before any song repeats. **Next favorite** skips to the next one, and when a song finishes on its own the next favorite plays. Choosing one of the three options leaves your favorites and goes back to normal shuffling. Favorites are saved in `data/favorites.json`, which isn't checked into git.

To play a particular song, type part of its name in **Search for a song** below the options and pick it from the list. If nothing is queued, it plays right away. While a song you picked is playing, more picks go into **Up next** and play in order when each song finishes, before autoplay chooses anything, including your favorites or a locked option. Autoplay takes over again once the queue is empty. The option buttons still play a song right away without clearing the queue, and the **×** next to a queued song removes it. A picked song won't come up again from its album's queue until the rest of the album has played.

## Run

```sh
uv sync
uv run streamlit run app.py
```

The first run builds the local database, which takes a minute or two while it looks up any songs that don't have a video yet.

## Test

```sh
uv run pytest
```

## Music catalog

The catalog covers 15 K-pop girl groups, taken from Wikipedia: every Korean studio album, EP and single album, plus Japanese albums, EPs and singles. Digital singles that never appeared on any of those, including promotional singles, soundtrack songs and collaborations the group is credited on, are collected in one "Singles" album per group. Each song appears once per group. A Japanese release lists only its Japanese originals, so Japanese versions of Korean songs, remixes and instrumentals are left out, and a song on both a single and a later album is listed under the single. Compilations are not included, and track lists are standard editions. tripleS includes its sub-unit releases.

## Videos

Every song gets a video during setup. Shuffle first looks for the song on [Jaeguchi's](https://www.youtube.com/@jaeguchi) color coded lyrics channel. Those videos play the album track alone, without the intros, outros and sound effects music videos often add. Without one, Shuffle searches YouTube and prefers an official upload of that exact song: one from the group's own channel, its label or its official audio channel that isn't an alternate version such as sped up, remixed, live or in another language. When there's no official upload, it uses the closest match it can find, such as a lyric video or a fan upload of the audio, and skips covers, reactions and fancams where it can.

Found links are saved. Running setup again only looks up songs that have no video yet, so it never replaces a video that's already saved, including ones you've changed yourself.

To switch saved songs over to Jaeguchi's lyric videos, run `uv run python scripts/seed_db.py`. It rebuilds the database and points every song that has a lyric video at it, replacing any saved link, including ones you've changed yourself. Then it looks up videos for any songs still missing one.

To change a song's video, use the box under the player. **Find another video** opens a YouTube search in a new tab. Paste the link you want and press **Save**. The new video plays right away and is kept from then on.
