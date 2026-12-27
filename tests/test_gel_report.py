import base64
from io import BytesIO
import json
from pathlib import Path
import re

from app import create_app, load_gels
from gel_report import build_report_html, lane_ranges, split_lane_fields
from gel_settings import copy_settings_template
from PIL import Image


ROOT = Path(__file__).parent.parent


# Create one scanner image and its project settings for report tests.
def create_report_gel(
    project_folder: Path,
    stem: str,
    extension: str,
    annotation: dict | None = None,
) -> Path:
    project_folder.mkdir(parents=True, exist_ok=True)
    settings_path = project_folder / "gel_settings.json"
    if not settings_path.exists():
        copy_settings_template(
            ROOT / "settings_templates" / "s1_minicircle.json",
            settings_path,
        )
    image_path = project_folder / f"{stem}{extension}"
    Image.new("RGB", (1700, 500), "white").save(image_path)
    if annotation is not None:
        notes_path = project_folder / f"{stem}.json"
        notes_path.write_text(json.dumps(annotation), encoding="utf-8")
    return image_path


# Return an annotated sample note with gel, lane, tag, and band data.
def annotated_notes(title: str) -> dict:
    lanes = [{"minicircle": "HA_6", "enzyme": "S1", "time_min": "1"}]
    lanes.extend({} for _ in range(9))
    return {
        "gel": {
            "details": title,
            "experiment_type": "S1 time course",
            "gel_type": "denaturing",
            "acrylamide_percent": 10,
            "running_buffer": "TBE",
            "pre_run": "1 hour",
            "power": "450 V",
            "run_time": "20 min",
            "stain": "SYBR Gold",
            "lane_count": 10,
            "loading_dye": "F dye ++",
            "ladder": "none",
            "quality_flags": ["smile"],
            "notebook_page": "7",
            "conclusion": "Clear bands",
            "next_step": "Repeat",
            "first_lane_position": 8,
            "last_lane_position": 92,
        },
        "lanes": lanes,
        "bands": [{"name": "DS MC", "position": 45, "lanes": [1, 2]}],
        "tags": ["report-test"],
    }


# Embed only a scaled annotated picture and refresh it when notes change.
def test_report_embeds_annotated_images_and_refreshes_notes(tmp_path):
    project_folder = tmp_path / "Project A"
    stem = "LAB 2026-03-01 09h10m11s"
    image_path = create_report_gel(
        project_folder, stem, ".tif", annotated_notes("Report sample")
    )
    original_image = image_path.read_bytes()
    create_report_gel(
        project_folder,
        "LAB 2026-03-02 09h10m11s",
        ".jpg",
    )
    gels, _, settings_by_project = load_gels(
        tmp_path, generate_previews=False
    )

    report = build_report_html(gels, settings_by_project)
    match = re.search(r'src="data:image/png;base64,([^"]+)"', report)
    assert match
    with Image.open(BytesIO(base64.b64decode(match.group(1)))) as embedded:
        assert embedded.width <= 1600
    assert "Report sample" in report
    assert "HA_6" in report
    assert "DS MC" in report
    assert "Clear bands" in report
    assert "Not annotated yet" in report
    assert "LAB 2026-03-02 09h10m11s.jpg" in report
    assert "<script" not in report
    assert "https://" not in report
    assert "@page { size: A4" in report
    assert (project_folder / f"{stem}.annotated.png").is_file()
    assert not (project_folder / ".gel-image-organizer-preview-cache").exists()
    assert image_path.read_bytes() == original_image

    updated = annotated_notes("Report sample")
    updated["lanes"][0]["minicircle"] = "HA_5"
    updated["gel"]["conclusion"] = "Updated result"
    (project_folder / f"{stem}.json").write_text(
        json.dumps(updated), encoding="utf-8"
    )
    refreshed_gels, _, refreshed_settings = load_gels(
        tmp_path, generate_previews=False
    )
    refreshed_report = build_report_html(refreshed_gels, refreshed_settings)
    assert "Updated result" in refreshed_report
    assert "HA_5" in refreshed_report
    assert image_path.read_bytes() == original_image


# Export only selected gels and always leave hidden gels out of the report.
def test_report_route_respects_selection_and_hidden_gels(tmp_path):
    stem_a = "LAB 2026-03-01 09h10m11s"
    stem_b = "LAB 2026-03-02 09h10m11s"
    create_report_gel(
        tmp_path / "Project A", stem_a, ".jpg", annotated_notes("Selected gel")
    )
    hidden_notes = annotated_notes("Hidden gel")
    hidden_notes["hidden"] = True
    create_report_gel(
        tmp_path / "Project B", stem_b, ".jpg", hidden_notes
    )
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()

    assert b"Export report" in client.get("/").data

    response = client.post(
        "/export-report",
        data={
            "gel_ids": [
                f"Project A/{stem_a}",
                f"Project B/{stem_b}",
            ]
        },
    )
    report = response.get_data(as_text=True)

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert "Gels: 1" in report
    assert "Selected gel" in report
    assert "Hidden gel" not in report


# Use current list filters when no gels are explicitly selected.
def test_report_route_uses_filters_without_selected_gels(tmp_path):
    stem_a = "LAB 2026-03-01 09h10m11s"
    stem_b = "LAB 2026-03-02 09h10m11s"
    create_report_gel(
        tmp_path / "Project A", stem_a, ".jpg", annotated_notes("Filtered gel")
    )
    create_report_gel(tmp_path / "Project B", stem_b, ".jpg")
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.post(
        "/export-report",
        data={"filter_project": "Project A", "filter_sort": "date"},
    )
    report = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Filtered gel" in report
    assert "Project B" not in report
    assert "LAB 2026-03-02 09h10m11s.jpg" not in report


# Write neighbouring lane numbers as one short range.
def test_lane_ranges_joins_neighbouring_lanes():
    assert lane_ranges([2, 3, 4, 5, 7]) == "2–5, 7"
    assert lane_ranges([9, 3]) == "3, 9"


# Pull values repeated in every filled lane out of the lane table.
def test_split_lane_fields_separates_same_and_changing_values():
    lanes = [
        {"lane_role": "ladder"},
        {"lane_role": "sample", "minicircle": "HA_5", "time_min": "1"},
        {"lane_role": "sample", "minicircle": "HA_5", "time_min": "3"},
    ]
    fields = [
        ("lane_role", "Lane role"),
        ("minicircle", "Minicircle"),
        ("time_min", "Time (min)"),
    ]

    same, changing = split_lane_fields(lanes, fields)

    assert same == {"lanes 2–3": [("Minicircle", "HA_5")]}
    assert changing == [("lane_role", "Lane role"), ("time_min", "Time (min)")]
