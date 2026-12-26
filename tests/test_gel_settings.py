import json
from pathlib import Path

from gel_annotations import (
    load_annotation,
    make_display_name,
    make_export_rows,
    parse_tags,
)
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
    assert settings["band_names_by_experiment"]["S1 time course"] == (
        "denaturing_s1"
    )
    assert settings["band_names_by_experiment"]["library PCR check"] == (
        "native_library_pcr"
    )
    assert settings["band_names"]["denaturing_s1"] == [
        "stuck in well",
        "DS MC",
        "SS MC",
        "SS linear, full length",
        "short fragment",
        "smear",
    ]
    assert settings["band_names"]["native_library_pcr"] == [
        "library product (~170 bp)",
        "higher bands",
        "primers or primer dimer",
        "ladder band (size)",
    ]
    assert settings["gel_type_presets"]["denaturing"] == {
        "acrylamide_percent": 10,
        "pre_run": "1 hour",
        "power": "450 V",
    }
    assert settings["gel_type_presets"]["native"] == {}
    assert "linked_scan_types" not in settings
    settings["linked_scan_types"] = ["old relationship"]
    legacy_settings_path = tmp_path / "old-settings.json"
    legacy_settings_path.write_text(json.dumps(settings), encoding="utf-8")
    assert "linked_scan_types" not in load_settings(legacy_settings_path)
    empty_annotation = load_annotation(tmp_path / "new-gel.json", settings)
    assert make_display_name(
        {"date": "2026-11-19", "time": "16h32m34s"},
        empty_annotation,
        settings,
    ) == ("2026-11-19_1632", False)


# Keep old settings compatible and reject gel presets for unknown fields.
def test_gel_type_presets_are_optional_and_validated(tmp_path):
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    settings.pop("gel_type_presets")
    old_settings = tmp_path / "old-settings.json"
    old_settings.write_text(json.dumps(settings), encoding="utf-8")

    assert load_settings(old_settings)["gel_type_presets"] == {}

    settings["gel_type_presets"] = {"denaturing": {"unknown_field": "value"}}
    old_settings.write_text(json.dumps(settings), encoding="utf-8")
    try:
        load_settings(old_settings)
    except ValueError as error:
        assert "preset" in str(error)
    else:
        raise AssertionError("Invalid preset fields should be rejected.")


# Upgrade older project settings from the fallback template without losing choices.
def test_old_project_settings_get_missing_template_keys(tmp_path):
    settings = load_settings(TEMPLATES / "generic.json")
    settings["experiment_types"].append("My experiment")
    experiment_field = next(
        field for field in settings["gel_fields"]
        if field["name"] == "experiment_type"
    )
    experiment_field["options"].append("My experiment")
    minicircle_field = next(
        field for field in settings["lane_fields"]
        if field["name"] == "minicircle"
    )
    minicircle_field["options"].append("My sample")
    for key in (
        "band_names",
        "band_names_by_experiment",
        "band_name_aliases",
        "gel_type_presets",
    ):
        settings.pop(key, None)

    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    settings_path = project_folder / "gel_settings.json"
    settings_path.write_text(json.dumps(settings), encoding="utf-8")

    upgraded = load_settings(settings_path)
    persisted = json.loads(settings_path.read_text(encoding="utf-8"))

    assert "My experiment" in upgraded["experiment_types"]
    upgraded_experiment_field = next(
        field for field in upgraded["gel_fields"]
        if field["name"] == "experiment_type"
    )
    assert "My experiment" in upgraded_experiment_field["options"]
    upgraded_minicircle = next(
        field for field in upgraded["lane_fields"]
        if field["name"] == "minicircle"
    )
    assert "My sample" in upgraded_minicircle["options"]
    assert upgraded["band_names"]["denaturing_s1"] == [
        "stuck in well",
        "DS MC",
        "SS MC",
        "SS linear, full length",
        "short fragment",
        "smear",
    ]
    assert upgraded["band_name_aliases"]
    assert upgraded["gel_type_presets"]["denaturing"]["power"] == "450 V"
    assert persisted["_template_source"] == "s1_minicircle.json"


# Give new experiment types the prior type's lane and band configuration.
def test_new_experiment_type_copies_lane_and_band_setup():
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    source_fields = list(
        settings["lane_fields_by_experiment"]["S1 time course"]
    )

    add_dropdown_option(
        settings,
        "experiment_type",
        "New S1 experiment",
        "S1 time course",
    )

    assert settings["lane_fields_by_experiment"]["New S1 experiment"] == (
        source_fields
    )
    assert settings["band_names_by_experiment"]["New S1 experiment"] == (
        "denaturing_s1"
    )


# Give a free-text Other experiment the full project band list.
def test_new_experiment_from_other_gets_fallback_band_list():
    settings = load_settings(TEMPLATES / "s1_minicircle.json")

    add_dropdown_option(
        settings,
        "experiment_type",
        "Other project experiment",
        "__other__",
    )
    category = settings["band_names_by_experiment"][
        "Other project experiment"
    ]

    assert settings["lane_fields_by_experiment"][
        "Other project experiment"
    ] == settings["default_lane_fields"]
    assert settings["band_names"][category] == list(
        dict.fromkeys(
            name
            for names in settings["band_names"].values()
            for name in names
        )
    )


# Keep project-wide band choices when adding a name for an unmapped type.
def test_custom_band_list_starts_with_all_project_names():
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    all_names = list(
        dict.fromkeys(
            name
            for names in settings["band_names"].values()
            for name in names
        )
    )

    add_dropdown_option(settings, "band_names:custom", "project-specific band")

    assert settings["band_names"]["custom"] == [
        *all_names,
        "project-specific band",
    ]


# Reject experiment-to-band mappings that use unknown names.
def test_band_name_templates_are_validated(tmp_path):
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    settings["band_names_by_experiment"]["S1 time course"] = "missing_list"
    settings_path = tmp_path / "bad-band-settings.json"
    settings_path.write_text(json.dumps(settings), encoding="utf-8")

    try:
        load_settings(settings_path)
    except ValueError as error:
        assert "Band-name templates" in str(error)
    else:
        raise AssertionError("Invalid band-name lists should be rejected.")


# Display older saved S1 band names with current labels without rewriting notes.
def test_old_band_names_load_with_current_labels(tmp_path):
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    notes_path = tmp_path / "old-bands.json"
    old_notes = {
        "gel": {"lane_count": 10},
        "bands": [
            {"name": "DS MC (closed circle)", "position": 25, "lanes": [1, 4]},
            {
                "name": "double-strand minicircle",
                "position": 50,
                "lanes": [2],
            },
            {
                "name": "SS MC (other strand nicked)",
                "position": 65,
                "lanes": [5],
            },
            {
                "name": "single-strand minicircle",
                "position": 75,
                "lanes": [3],
            },
            {
                "name": "SS linear, full length",
                "position": 90,
                "lanes": [6],
            },
        ],
    }
    notes_path.write_text(json.dumps(old_notes), encoding="utf-8")
    original_notes = notes_path.read_text(encoding="utf-8")

    annotation = load_annotation(notes_path, settings)

    assert annotation["bands"] == [
        {
            "name": "DS MC",
            "position": 25.0,
            "lanes": [1, 4],
        },
        {"name": "DS MC", "position": 50.0, "lanes": [2]},
        {"name": "SS MC", "position": 65.0, "lanes": [5]},
        {"name": "SS MC", "position": 75.0, "lanes": [3]},
        {"name": "SS linear, full length", "position": 90.0, "lanes": [6]},
    ]
    assert notes_path.read_text(encoding="utf-8") == original_notes


# Reject old-band aliases that point outside all configured band lists.
def test_band_name_aliases_are_validated(tmp_path):
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    settings["band_name_aliases"]["old name"] = "missing band"
    settings_path = tmp_path / "bad-aliases.json"
    settings_path.write_text(json.dumps(settings), encoding="utf-8")

    try:
        load_settings(settings_path)
    except ValueError as error:
        assert "aliases" in str(error)
    else:
        raise AssertionError("Invalid band-name aliases should be rejected.")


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
    assert annotation["bands"] == []
    assert make_display_name(
        {"date": "2026-11-19", "time": "16h32m34s"}, annotation, settings
    ) == ("LacI looping", True)
    assert len(annotation["lanes"]) == 10


# Normalize the supported space- and comma-separated tag format.
def test_parse_tags():
    assert parse_tags("#Kinetics, #rescan best-gel kinetics") == [
        "kinetics",
        "rescan",
        "best-gel",
    ]


# Use project field defaults for a new annotation without overwriting old lanes.
def test_project_field_defaults(tmp_path):
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    settings["field_defaults"] = {
        "gel": {"details": "Project default", "running_buffer": "TB"},
        "lane": {"minicircle": "HA_5", "time_min": "3"},
    }

    new_annotation = load_annotation(tmp_path / "new.json", settings)

    assert new_annotation["gel"]["details"] == "Project default"
    assert new_annotation["gel"]["running_buffer"] == "TB"
    assert all(
        lane["minicircle"] == "HA_5" and lane["time_min"] == "3"
        for lane in new_annotation["lanes"]
    )

    old_notes = tmp_path / "old.json"
    old_notes.write_text(
        json.dumps(
            {
                "gel": {"lane_count": 10, "details": "Saved details"},
                "lanes": [{"minicircle": "HA_6"}],
            }
        ),
        encoding="utf-8",
    )
    old_annotation = load_annotation(old_notes, settings)
    assert old_annotation["gel"]["details"] == "Saved details"
    assert old_annotation["lanes"][0]["minicircle"] == "HA_6"
    assert "time_min" not in old_annotation["lanes"][0]

    old_title_notes = tmp_path / "old-title.json"
    old_title_notes.write_text(
        json.dumps({"title": "Old saved title"}),
        encoding="utf-8",
    )
    old_title = load_annotation(old_title_notes, settings)
    assert old_title["gel"]["details"] == "Old saved title"


# Keep old lane values in notes, but export only fields still configured.
def test_removed_lane_fields_stay_loaded_but_are_not_exported(tmp_path):
    removed_fields = {
        "prep_batch",
        "s1_stock",
        "replicate",
        "exclude_from_analysis",
        "exclude_reason",
    }
    settings = load_settings(TEMPLATES / "s1_minicircle.json")
    configured_fields = {field["name"] for field in settings["lane_fields"]}

    assert removed_fields.isdisjoint(configured_fields)
    assert "time_min" in configured_fields
    lane_field_names = [field["name"] for field in settings["lane_fields"]]
    assert lane_field_names.index("minicircle_label") == (
        lane_field_names.index("minicircle") + 1
    )
    minicircle_label = next(
        field
        for field in settings["lane_fields"]
        if field["name"] == "minicircle_label"
    )
    assert minicircle_label["options"] == [
        "unlabeled",
        "fluorescein-labeled",
    ]
    for fields in [
        settings["default_lane_fields"],
        *settings["lane_fields_by_experiment"].values(),
    ]:
        assert removed_fields.isdisjoint(fields)
        if "minicircle" in fields:
            assert fields.index("minicircle_label") == (
                fields.index("minicircle") + 1
            )
        else:
            assert "minicircle_label" not in fields

    notes_path = tmp_path / "gel.json"
    old_lane = {
        "prep_batch": "2026-11-18",
        "s1_stock": "old stock",
        "replicate": "A",
        "exclude_from_analysis": "no",
        "exclude_reason": "old reason",
        "time_min": "3",
    }
    notes_path.write_text(
        json.dumps({"gel": {"lane_count": 10}, "lanes": [old_lane]}),
        encoding="utf-8",
    )
    annotation = load_annotation(notes_path, settings)
    assert annotation["lanes"][0].get("minicircle_label", "") == ""
    gel = {
        "date": "2026-11-19",
        "time": "16h32m34s",
        "channel": "Fluorescein",
        "project": "Project",
        "files": ["gel.jpg"],
        "display_name": "2026-11-19_S1-time-course_1632",
        "annotation": annotation,
    }

    headers, rows = make_export_rows([gel], {"Project": settings})

    assert all(f"lane_{name}" not in headers for name in removed_fields)
    assert "lane_time_min" in headers
    assert "lane_minicircle_label" in headers
    assert rows[0]["lane_time_min"] == "3"
    assert rows[0]["lane_minicircle_label"] == ""
    assert all(annotation["lanes"][0][name] == old_lane[name] for name in removed_fields)


# Prefer a saved Name exactly, or build the automatic date/experiment/time name.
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
    assert name == "pooled_nick-control"
    assert len(rows) == 1
    assert rows[0]["original_files"] == "gel.jpg; gel.tif"
    assert rows[0]["display_name"] == "pooled_nick-control"
    assert "lane_minicircle" in headers

    gel["annotation"]["gel"]["details"] = ""
    automatic_name, _ = make_display_name(gel, gel["annotation"])
    assert automatic_name == "2026-11-19_S1-time-course_1632"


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
