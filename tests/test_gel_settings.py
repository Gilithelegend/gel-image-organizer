import json
from pathlib import Path

from gel_annotations import load_annotation, make_display_name, make_export_rows
from gel_settings import (
    copy_settings_template,
    load_settings,
)


ROOT = Path(__file__).parent.parent
TEMPLATES = ROOT / "settings_templates"


# Copy either ready-made settings template into a project's settings file.
def test_copy_project_settings_template(tmp_path):
    settings_path = tmp_path / "gel_settings.json"

    copy_settings_template(TEMPLATES / "s1_minicircle.json", settings_path)

    settings = load_settings(settings_path)
    assert "library PCR check" in settings["experiment_types"]
    assert settings["defaults"]["thickness_mm"] == 1


# Keep old notes and titles readable while supplying default lane rows.
def test_load_annotation_preserves_legacy_title(tmp_path):
    notes_path = tmp_path / "gel.json"
    notes_path.write_text(
        json.dumps({"title": "LacI looping", "free_notes": "Old note"}),
        encoding="utf-8",
    )
    settings = load_settings(TEMPLATES / "s1_minicircle.json")

    annotation = load_annotation(notes_path, settings)

    assert annotation["title"] == "LacI looping"
    assert annotation["gel"]["details"] == "LacI looping"
    assert annotation["free_notes"] == "Old note"
    assert len(annotation["lanes"]) == 10


# Use scanner time until there is annotation, then compose the display name.
def test_make_display_name_and_csv_rows():
    gel = {
        "date": "2026-11-19",
        "time": "16h32m34s",
        "channel": "Fluorescein",
        "project": "Project",
        "files": ["gel.jpg", "gel.tif"],
        "display_name": "",
        "annotation": {
            "title": "",
            "gel": {
                "details": "pooled nick-control",
                "experiment_type": "S1 time course",
                "lane_count": 1,
            },
            "lanes": [{"minicircle": "pool of four"}],
        },
    }

    name, annotated = make_display_name(gel, gel["annotation"])
    gel["display_name"] = name
    headers, rows = make_export_rows([gel])

    assert annotated is True
    assert name == "2026-11-19_S1-time-course_pooled-nick-control_1632"
    assert len(rows) == 1
    assert rows[0]["original_files"] == "gel.jpg; gel.tif"
    assert "lane_minicircle" in headers
