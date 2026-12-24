import pytest

from shuffle.youtube_player import video_id


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://www.youtube.com/watch?v=UhxW9Njqqu0", "UhxW9Njqqu0"),
        ("https://www.youtube.com/watch?v=-bC4iak3kxg&t=10", "-bC4iak3kxg"),
        ("https://youtu.be/R2-yomhYAj4", "R2-yomhYAj4"),
        ("https://www.youtube.com/results?search_query=x", None),
        ("https://www.youtube.com/watch?v=short", None),
    ],
)
def test_video_id(url, expected):
    assert video_id(url) == expected
