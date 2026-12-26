import json
from pathlib import Path

import pytest

from gel_notes import NOTE_FIELDS, load_notes, save_notes


# Return one realistic set of notes for file and route tests.
def example_notes():
    return {
        "title": "LacI looping, buffer test 1",
        "gel_type": "agarose",
        "gel_percentage": "1.5%",
        "buffer": "TAE",
        "stain_or_dye": "SYBR Safe",
        "lanes": "Ladder\nSample 1",
        "expected_band_size": "500 bp",
        "result": "worked",
        "brightness_crop_changes": "No changes",
        "free_notes": "Example notes",
    }


# Return empty form values when there is not yet a notes file.
def test_load_missing_notes_returns_empty_fields(tmp_path):
    notes_path = tmp_path / "gel.json"

    assert load_notes(notes_path) == {field: "" for field in NOTE_FIELDS}


# Treat notes saved before titles were introduced as having an empty title.
def test_load_legacy_notes_without_title(tmp_path):
    notes_path = tmp_path / "gel.json"
    notes_path.write_text(json.dumps({"gel_type": "agarose"}), encoding="utf-8")

    notes = load_notes(notes_path)

    assert notes["title"] == ""
    assert notes["gel_type"] == "agarose"


# Save and reload all supported notes as JSON.
def test_save_and_load_notes(tmp_path):
    notes_path = tmp_path / "gel.json"
    expected_notes = example_notes()

    save_notes(notes_path, expected_notes)

    assert load_notes(notes_path) == expected_notes
    assert json.loads(notes_path.read_text(encoding="utf-8")) == expected_notes


# Refuse to save notes through a symbolic link to another file.
def test_save_notes_rejects_symlink(tmp_path):
    protected_file = tmp_path / "image.jpg"
    protected_file.write_text("unchanged image data", encoding="utf-8")
    notes_path = tmp_path / "gel.json"
    try:
        notes_path.symlink_to(protected_file)
    except OSError as error:
        pytest.skip(f"Could not create a symlink: {error}")

    with pytest.raises(ValueError, match="symlink"):
        save_notes(notes_path, example_notes())

    assert protected_file.read_text(encoding="utf-8") == "unchanged image data"


# Reject unsupported result choices and non-JSON destination filenames.
def test_save_notes_rejects_invalid_result_and_path(tmp_path):
    notes = example_notes()
    notes["result"] = "maybe"

    with pytest.raises(ValueError, match="result"):
        save_notes(tmp_path / "gel.json", notes)
    with pytest.raises(ValueError, match="JSON"):
        save_notes(tmp_path / "image.jpg", example_notes())
