import os
from dataclasses import replace

import streamlit as st

from shuffle import youtube
from shuffle.db import (
    DEFAULT_DB_PATH,
    DEFAULT_LINKS_PATH,
    Album,
    Band,
    Catalog,
    Song,
    connect,
    ensure_db,
    list_albums,
    list_bands,
    load_catalog,
    set_youtube_link,
)
from shuffle.favorites import DEFAULT_FAVORITES_PATH, FavoriteKey, load_favorites, toggle_favorite
from shuffle.player import Shuffler
from shuffle.youtube_player import youtube_player

DB_PATH = os.environ.get("SHUFFLE_DB_PATH", str(DEFAULT_DB_PATH))
LINKS_PATH = os.environ.get("SHUFFLE_LINKS_PATH", str(DEFAULT_LINKS_PATH))
FAVORITES_PATH = os.environ.get("SHUFFLE_FAVORITES_PATH", str(DEFAULT_FAVORITES_PATH))
NEXT_OPTIONS = {
    "same_album": "Another song from this album",
    "different_album": "Different album",
    "different_band": "Different band",
}

st.set_page_config(page_title="Shuffle", layout="centered")
# A dropdown closes whenever the page scrolls, so scrolling past the end of its options must not
# carry on into the page.
st.html(
    """<style>
    [data-testid="stSelectboxVirtualDropdown"], [data-testid="stSelectboxVirtualDropdown"] * {
        overscroll-behavior: contain;
    }
    </style>"""
)


@st.cache_data
def load_data(db_path: str, links_path: str) -> tuple[dict[int, Band], dict[int, Album], Catalog]:
    ensure_db(db_path, links_path=links_path)
    conn = connect(db_path)
    try:
        bands = {band.band_id: band for band in list_bands(conn)}
        return bands, list_albums(conn), load_catalog(conn)
    finally:
        conn.close()


def album_label(album_id: int) -> str:
    album = albums[album_id]
    return f"{album.name} ({album.release_year})" if album.release_year else album.name


def save_video(song: Song, pasted: str) -> str | None:
    """Store a pasted YouTube link for a song; returns an error message if it can't be used."""
    vid = youtube.video_id(pasted)
    if vid is None:
        return "That doesn't look like a YouTube video link."
    if not youtube.is_embeddable(vid):
        return "YouTube doesn't allow that video to play inside other sites. Try a different upload."
    url = youtube.watch_url(vid)
    conn = connect(DB_PATH)
    try:
        set_youtube_link(conn, song.song_id, url, LINKS_PATH)
    finally:
        conn.close()
    shuffler.replace_song(replace(song, youtube_link=url))
    load_data.clear()
    return None


def video_replacer(song: Song, band: Band) -> None:
    if song.youtube_link:
        st.link_button(
            "Find another video",
            youtube.youtube_search_url(band.name, song.name, "official audio"),
            help="Opens a YouTube search in a new tab. Copy the link of the video you want and paste it below.",
        )
    with st.form(key=f"replace-video-{song.song_id}", clear_on_submit=True, border=False):
        field, save = st.columns([5, 1], vertical_alignment="bottom")
        pasted = field.text_input(
            "Replace video" if song.youtube_link else "Add a video",
            placeholder="Paste a YouTube link",
        )
        submitted = save.form_submit_button("Save", use_container_width=True)
    if submitted and pasted.strip():
        error = save_video(song, pasted)
        if error:
            st.error(error)
        else:
            st.session_state.video_saved = song.song_id
            st.rerun()
    if st.session_state.pop("video_saved", None) == song.song_id:
        st.success("Video saved.")


bands, albums, catalog = load_data(DB_PATH, LINKS_PATH)

if "shuffler" not in st.session_state:
    st.session_state.shuffler = Shuffler(catalog)
shuffler: Shuffler = st.session_state.shuffler
favorites = load_favorites(FAVORITES_PATH)


def all_songs() -> list[Song]:
    return [song for band_albums in shuffler.catalog.values() for songs in band_albums.values() for song in songs]


def favorite_key(song: Song) -> FavoriteKey:
    return bands[song.band_id].name, albums[song.album_id].name, song.name


def favorite_songs(keys: set[FavoriteKey]) -> list[Song]:
    return [song for song in all_songs() if favorite_key(song) in keys]


def star_button(song: Song) -> None:
    starred = favorite_key(song) in favorites
    if st.button(
        "Starred" if starred else "Star",
        key="star",
        icon=":material/star:",
        type="primary" if starred else "secondary",
        help="Remove from your favorites" if starred else "Add to your favorites",
    ):
        shuffler.update_playlist(favorite_songs(toggle_favorite(favorite_key(song), FAVORITES_PATH)))
        st.rerun()

st.title("Shuffle")


def song_label(song: Song) -> str:
    return f"{song.name} — {bands[song.band_id].name} · {album_label(song.album_id)}"


def queue_searched_song() -> None:
    song_id = st.session_state.song_search
    if song_id is None:
        return
    song = next(s for s in all_songs() if s.song_id == song_id)
    if not shuffler.enqueue(song):
        st.toast(f"Added “{song.name}” to the queue")
    st.session_state.song_search = None


def song_search() -> None:
    songs = {song.song_id: song for song in sorted(all_songs(), key=lambda s: (s.name.casefold(), s.song_id))}
    st.selectbox(
        "Search for a song",
        options=list(songs),
        index=None,
        format_func=lambda song_id: song_label(songs[song_id]),
        placeholder="Type part of a song name",
        filter_mode="contains",
        key="song_search",
        on_change=queue_searched_song,
    )


def up_next_list() -> None:
    if not shuffler.up_next:
        return
    with st.expander(f"Up next ({len(shuffler.up_next)})", expanded=True):
        for i, queued in enumerate(shuffler.up_next):
            label, remove = st.columns([12, 1], vertical_alignment="center")
            label.markdown(f"{i + 1}. **{queued.name}** — {bands[queued.band_id].name}")
            if remove.button(":material/close:", key=f"unqueue-{i}", type="tertiary", help="Remove from the queue"):
                shuffler.remove_from_queue(i)
                st.rerun()


def start_screen() -> None:
    st.subheader("Pick your favorite group")
    band_id = st.selectbox(
        "Group",
        options=list(bands),
        format_func=lambda bid: bands[bid].name,
        label_visibility="collapsed",
    )
    if st.button("Start", type="primary", use_container_width=True):
        shuffler.start(band_id)
        st.rerun()

    st.subheader("Listen to your favorites")
    songs = favorite_songs(favorites)
    if songs:
        st.caption(f"{len(songs)} starred {'song' if len(songs) == 1 else 'songs'}")
    else:
        st.caption("Star songs while they play to add them here.")
    if st.button("Shuffle favorites", icon=":material/star:", disabled=not songs, use_container_width=True):
        shuffler.start_playlist(songs)
        st.rerun()


def now_playing_screen() -> None:
    song = shuffler.current
    band = bands[song.band_id]

    with st.container(border=True):
        st.caption("NOW PLAYING · FAVORITES" if shuffler.playlist else "NOW PLAYING")
        title, star = st.columns([5, 1], vertical_alignment="center")
        title.header(song.name)
        with star:
            star_button(song)
        st.markdown(f"**{band.name}** · *{album_label(song.album_id)}*")
        if band.members:
            st.caption(f"Members: {band.members}")
        if song.youtube_link:
            ended = youtube_player(song, key="player")
            if ended is not None and shuffler.song_ended(ended):
                st.rerun()
        else:
            st.markdown(f"[Search for a video]({youtube.youtube_search_url(band.name, song.name)})")
        video_replacer(song, band)

    st.write("What next?")
    if shuffler.playlist and st.button("Next favorite", icon=":material/star:", type="primary", width="stretch"):
        shuffler.next_in_playlist()
        st.rerun()
    for column, (option, label) in zip(st.columns([3, 2, 2]), NEXT_OPTIONS.items()):
        with column, st.container(horizontal=True, gap="small"):
            if st.button(label, width="stretch"):
                getattr(shuffler, option)()
                st.rerun()
            locked = shuffler.locked_option == option
            if st.button(
                ":material/lock:" if locked else ":material/lock_open:",
                key=f"lock-{option}",
                type="primary" if locked else "secondary",
                help=f"Unlock “{label}”" if locked else f"Always play “{label}” next",
                width="content",
            ):
                shuffler.toggle_lock(option)
                st.rerun()

    song_search()
    up_next_list()

    if st.button("Change band", type="tertiary"):
        shuffler.current = None
        st.rerun()

    with st.expander(f"History ({len(shuffler.history)})"):
        for i, played in enumerate(reversed(shuffler.history), start=1):
            st.markdown(f"{i}. **{played.name}** — {bands[played.band_id].name}, *{album_label(played.album_id)}*")


if shuffler.current is None:
    start_screen()
else:
    now_playing_screen()
