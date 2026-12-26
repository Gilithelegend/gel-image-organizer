import json
from collections.abc import Mapping
from pathlib import Path


NOTE_FIELDS = (
    "title",
    "gel_type",
    "gel_percentage",
    "buffer",
    "stain_or_dye",
    "lanes",
    "expected_band_size",
    "result",
    "brightness_crop_changes",
    "free_notes",
)
RESULT_OPTIONS = ("", "worked", "did not work", "unclear")


# Load saved gel notes, or return empty values when no notes file exists.
def load_notes(notes_path: Path) -> dict[str, str]:
    if notes_path.suffix.lower() != ".json":
        raise ValueError("Notes must be stored in a JSON file.")
    if notes_path.is_symlink():
        raise ValueError("Refusing to read a symlink as a notes file.")
    if not notes_path.exists():
        return {field: "" for field in NOTE_FIELDS}

    with notes_path.open(encoding="utf-8") as notes_file:
        notes = json.load(notes_file)
    if not isinstance(notes, dict):
        raise ValueError("The notes file must contain a JSON object.")

    loaded_notes = {}
    for field in NOTE_FIELDS:
        value = notes.get(field, "")
        if not isinstance(value, str):
            raise ValueError(f"The {field} note must be text.")
        loaded_notes[field] = value
    if loaded_notes["result"] not in RESULT_OPTIONS:
        raise ValueError("The saved result is not a supported choice.")
    return loaded_notes


# Save only the allowed text fields to this gel's JSON notes file.
def save_notes(notes_path: Path, form_values: Mapping[str, str]) -> None:
    if notes_path.suffix.lower() != ".json":
        raise ValueError("Notes must be stored in a JSON file.")
    if notes_path.is_symlink():
        raise ValueError("Refusing to write through a symlink.")

    notes = {field: form_values.get(field, "") for field in NOTE_FIELDS}
    if notes["result"] not in RESULT_OPTIONS:
        raise ValueError("Choose worked, did not work, or unclear for the result.")

    with notes_path.open("w", encoding="utf-8") as notes_file:
        json.dump(notes, notes_file, indent=2, ensure_ascii=False)
        notes_file.write("\n")
