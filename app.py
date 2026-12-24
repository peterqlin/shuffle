import streamlit as st

from shuffle.db import Album, Band, Catalog, connect, ensure_db, list_albums, list_bands, load_catalog
from shuffle.player import Shuffler
from shuffle.youtube import youtube_search_url
from shuffle.youtube_player import youtube_player

st.set_page_config(page_title="Shuffle", layout="centered")


@st.cache_data
def load_data() -> tuple[dict[int, Band], dict[int, Album], Catalog]:
    ensure_db()
    conn = connect()
    try:
        bands = {band.band_id: band for band in list_bands(conn)}
        return bands, list_albums(conn), load_catalog(conn)
    finally:
        conn.close()


def album_label(album_id: int) -> str:
    album = albums[album_id]
    return f"{album.name} ({album.release_year})" if album.release_year else album.name


bands, albums, catalog = load_data()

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
        st.header(song.title)
        st.markdown(f"**{band.name}** · *{album_label(song.album_id)}*")
        if band.members:
            st.caption(f"Members: {band.members}")
        if song.youtube_link:
            ended = youtube_player(song, key="player")
            if ended is not None and shuffler.song_ended(ended):
                st.rerun()
        else:
            st.markdown(f"[Search for a video]({youtube_search_url(band.name, song.title)})")

    st.write("What next?")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Another song from this album", use_container_width=True):
            shuffler.same_album()
            st.rerun()
    with col2:
        if st.button("Different album", use_container_width=True):
            shuffler.different_album()
            st.rerun()
    with col3:
        if st.button("Different band", use_container_width=True):
            shuffler.different_band()
            st.rerun()

    if st.button("Change band", type="tertiary"):
        shuffler.current = None
        st.rerun()

    with st.expander(f"History ({len(shuffler.history)})"):
        for i, played in enumerate(reversed(shuffler.history), start=1):
            st.markdown(f"{i}. **{played.title}** — {bands[played.band_id].name}, *{album_label(played.album_id)}*")


if shuffler.current is None:
    start_screen()
else:
    now_playing_screen()
