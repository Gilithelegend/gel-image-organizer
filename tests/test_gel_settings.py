import json
from pathlib import Path

from gel_annotations import load_annotation, make_display_name, make_export_rows
from gel_settings import (
    add_dropdown_option,
    copy_settings_template,
    load_settings,
    save_settings,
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
    empty_annotation = load_annotation(tmp_path / "new-gel.json", settings)
    assert make_display_name(
        {"date": "2026-11-19", "time": "16h32m34s"},
        empty_annotation,
        settings,
    ) == ("16h32m34s", False)


# Keep old notes and titles readable while supplying default lane rows.
def test_load_annotation_preserves_legacy_title(tmp_path):
    notes_path = tmp_path / "gel.json"
    notes_path.write_text(
        json.dumps(
            {
                "title": "LacI looping",
                "free_notes": "Old note",
                "lanes": "Ladder\nSample 1",
            }
        ),
        encoding="utf-8",
    )
    settings = load_settings(TEMPLATES / "s1_minicircle.json")

    annotation = load_annotation(notes_path, settings)

    assert annotation["title"] == "LacI looping"
    assert annotation["gel"]["details"] == "LacI looping"
    assert annotation["free_notes"] == "Old note"
    assert annotation["legacy_lanes"] == "Ladder\nSample 1"
    assert make_display_name(
        {"date": "2026-11-19", "time": "16h32m34s"}, annotation, settings
    ) == ("2026-11-19_LacI-looping_1632", True)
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
                "details": "pooled_nick-control",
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
    assert name == "2026-11-19_S1-time-course_pooled_nick-control_1632"
    assert len(rows) == 1
    assert rows[0]["original_files"] == "gel.jpg; gel.tif"
    assert "lane_minicircle" in headers


# Store new dropdown and band names in the JSON settings file.
def test_add_dropdown_option_and_band_name(tmp_path):
    settings_path = tmp_path / "gel_settings.json"
    copy_settings_template(TEMPLATES / "s1_minicircle.json", settings_path)
    settings = load_settings(settings_path)

    add_dropdown_option(settings, "minicircle", "HA_NEW")
    add_dropdown_option(settings, "band_names:denaturing_s1", "new band")
    save_settings(settings_path, settings)
    saved_settings = load_settings(settings_path)

    minicircle_field = next(
        field for field in saved_settings["lane_fields"]
        if field["name"] == "minicircle"
    )
    assert "HA_NEW" in minicircle_field["options"]
    assert "new band" in saved_settings["band_names"]["denaturing_s1"]
