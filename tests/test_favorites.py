import json

from shuffle.favorites import load_favorites, save_favorites, toggle_favorite

SUPER = ("ILLIT", "Break Even", "Super in Love")
VAMPIRE = ("ITZY", "Born to Be", "Mr. Vampire")


def test_missing_file_means_no_favorites(tmp_path):
    assert load_favorites(tmp_path / "favorites.json") == set()


def test_toggle_adds_then_removes(tmp_path):
    path = tmp_path / "favorites.json"
    assert toggle_favorite(VAMPIRE, path) == {VAMPIRE}
    assert toggle_favorite(SUPER, path) == {SUPER, VAMPIRE}
    assert toggle_favorite(VAMPIRE, path) == {SUPER}
    assert load_favorites(path) == {SUPER}


def test_saves_grouped_by_band_and_album(tmp_path):
    path = tmp_path / "favorites.json"
    same_album = ("ITZY", "Born to Be", "Born to Be")
    save_favorites({VAMPIRE, SUPER, same_album}, path)
    assert json.loads(path.read_text()) == {
        "ILLIT": {"Break Even": ["Super in Love"]},
        "ITZY": {"Born to Be": ["Born to Be", "Mr. Vampire"]},
    }
    assert load_favorites(path) == {VAMPIRE, SUPER, same_album}
