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
from shuffle.player import Shuffler
from shuffle.youtube_player import youtube_player

DB_PATH = os.environ.get("SHUFFLE_DB_PATH", str(DEFAULT_DB_PATH))
LINKS_PATH = os.environ.get("SHUFFLE_LINKS_PATH", str(DEFAULT_LINKS_PATH))
STAY_ON_ALBUM = "Stay on this album"

st.set_page_config(page_title="Shuffle", layout="centered")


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

st.title("Shuffle")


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


def now_playing_screen() -> None:
    song = shuffler.current
    band = bands[song.band_id]

    with st.container(border=True):
        st.caption("NOW PLAYING")
        st.header(song.name)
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

    st.pills(
        "Stay on this album",
        [STAY_ON_ALBUM],
        default=STAY_ON_ALBUM if shuffler.stay_on_album else None,
        key="stay_on_album",
        on_change=lambda: setattr(shuffler, "stay_on_album", st.session_state.stay_on_album is not None),
        label_visibility="collapsed",
    )
    leaving_help = "Turn off “Stay on this album” to leave this album." if shuffler.stay_on_album else None

    st.write("What next?")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Another song from this album", use_container_width=True):
            shuffler.same_album()
            st.rerun()
    with col2:
        if st.button(
            "Different album", use_container_width=True, disabled=shuffler.stay_on_album, help=leaving_help
        ):
            shuffler.different_album()
            st.rerun()
    with col3:
        if st.button(
            "Different band", use_container_width=True, disabled=shuffler.stay_on_album, help=leaving_help
        ):
            shuffler.different_band()
            st.rerun()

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
