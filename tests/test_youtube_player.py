import pytest

from shuffle.youtube import video_id, watch_url


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.youtube.com/watch?v=UhxW9Njqqu0", "UhxW9Njqqu0"),
        ("https://www.youtube.com/watch?v=-bC4iak3kxg&t=10", "-bC4iak3kxg"),
        ("  https://youtu.be/R2-yomhYAj4?si=abc  ", "R2-yomhYAj4"),
        ("https://m.youtube.com/watch?v=UhxW9Njqqu0", "UhxW9Njqqu0"),
        ("https://music.youtube.com/watch?v=UhxW9Njqqu0&list=RD", "UhxW9Njqqu0"),
        ("https://www.youtube.com/shorts/UhxW9Njqqu0", "UhxW9Njqqu0"),
        ("https://www.youtube.com/embed/UhxW9Njqqu0", "UhxW9Njqqu0"),
        ("https://www.youtube.com/results?search_query=x", None),
        ("https://www.youtube.com/watch?v=short", None),
        ("https://example.com/watch?v=UhxW9Njqqu0", None),
        ("not a link", None),
    ],
)
def test_video_id(url, expected):
    assert video_id(url) == expected


def test_watch_url():
    assert watch_url("UhxW9Njqqu0") == "https://www.youtube.com/watch?v=UhxW9Njqqu0"
