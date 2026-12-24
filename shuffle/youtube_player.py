"""A YouTube player component that autoplays and tells Python when a video ends.

One player instance lives for as long as the component stays mounted. When the app
reruns with a new song, the existing player loads the new video instead of being
rebuilt, so playback continues in an iframe the browser has already let play sound.
"""

import re
from urllib.parse import parse_qs, urlparse

import streamlit as st

from shuffle.db import Song

PLAYER_WIDTH = 400
PLAYER_HEIGHT = 225

JS = """
function loadYouTubeApi() {
    if (window.YT && window.YT.Player) {
        return Promise.resolve(window.YT);
    }
    if (!window.__shuffleYouTubeApi) {
        window.__shuffleYouTubeApi = new Promise((resolve) => {
            const previous = window.onYouTubeIframeAPIReady;
            window.onYouTubeIframeAPIReady = () => {
                if (previous) previous();
                resolve(window.YT);
            };
            const script = document.createElement("script");
            script.src = "https://www.youtube.com/iframe_api";
            document.head.appendChild(script);
        });
    }
    return window.__shuffleYouTubeApi;
}

export default function (component) {
    const { data, parentElement, setTriggerValue } = component;
    const { videoId, songId, width, height } = data;

    let host = parentElement.querySelector(".shuffle-player");
    if (!host) {
        host = document.createElement("div");
        host.className = "shuffle-player";
        parentElement.appendChild(host);
    }
    host.onEnded = () => setTriggerValue("ended", host.songId);

    if (host.songId !== songId) {
        host.songId = songId;
        host.videoId = videoId;
        if (host.ready) {
            host.player.loadVideoById(videoId);
        } else if (!host.player) {
            loadYouTubeApi().then((YT) => {
                if (host.player || !host.isConnected) return;
                const target = document.createElement("div");
                host.appendChild(target);
                const firstVideoId = host.videoId;
                host.player = new YT.Player(target, {
                    width,
                    height,
                    videoId: firstVideoId,
                    playerVars: { autoplay: 1, playsinline: 1, rel: 0 },
                    events: {
                        onReady: (event) => {
                            host.ready = true;
                            if (host.videoId !== firstVideoId) {
                                event.target.loadVideoById(host.videoId);
                            } else {
                                event.target.playVideo();
                            }
                        },
                        onStateChange: (event) => {
                            if (event.data === YT.PlayerState.ENDED) host.onEnded();
                        },
                    },
                });
            });
        }
    }

    return () => {
        if (host.player) host.player.destroy();
        host.remove();
    };
}
"""

_component = st.components.v2.component("shuffle_youtube_player", js=JS, isolate_styles=False)


def video_id(url: str) -> str | None:
    parsed = urlparse(url)
    if parsed.hostname == "youtu.be":
        candidate = parsed.path.lstrip("/")
    else:
        candidate = parse_qs(parsed.query).get("v", [""])[0]
    return candidate if re.fullmatch(r"[\w-]{11}", candidate) else None


def youtube_player(song: Song, key: str) -> int | None:
    """Render the player for a song; returns the song_id of a video that just ended, if any."""
    result = _component(
        data={
            "videoId": video_id(song.youtube_link),
            "songId": song.song_id,
            "width": PLAYER_WIDTH,
            "height": PLAYER_HEIGHT,
        },
        key=key,
        on_ended_change=lambda: None,
    )
    return result.ended
