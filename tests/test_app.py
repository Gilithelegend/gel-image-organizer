from io import BytesIO, StringIO
import csv
import json
from pathlib import Path
import re
from zipfile import ZipFile

from app import create_app
from gel_scanner import scan_gel_folder
from gel_settings import load_settings
from PIL import Image


SAMPLE_DATA = Path(__file__).parent.parent / "sample_data"


# Create a test client for pages that read the sample project folders.
def make_test_client():
    app = create_app(SAMPLE_DATA)
    app.config["TESTING"] = True
    return app.test_client()


# Create a small real JPEG for image-copy tests.
def write_test_jpeg(image_path):
    Image.new("RGB", (200, 100), "navy").save(image_path, format="JPEG")


# Serve an NFC-displayed preview from its actual decomposed filename.
def test_image_route_serves_split_unicode_filename(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    filename = "LAB_2026-12-24_09h10m11sSYBR A\u0302® Gold.jpg"
    write_test_jpeg(project_folder / filename)
    client = create_app(tmp_path).test_client()

    response = client.get("/image/Project/LAB%202026-12-24%2009h10m11s")

    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"


# Serve an imager PNG as the gel preview.
def test_image_route_serves_png_preview(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    filename = "LAB_2026-12-24_09h10m11s.png"
    Image.new("RGB", (80, 60), "navy").save(
        project_folder / filename, format="PNG"
    )
    client = create_app(tmp_path).test_client()

    response = client.get("/image/Project/LAB%202026-12-24%2009h10m11s")

    assert response.status_code == 200
    assert response.mimetype == "image/png"


# Build a valid annotation form with chosen gel and first-lane values.
def make_annotation_form(settings, details, running_buffer, minicircle):
    form = {"bands": "[]"}
    gel_values = {
        "details": details,
        "experiment_type": "S1 time course",
        "lane_count": "10",
        "first_lane_position": "8",
        "last_lane_position": "92",
        "running_buffer": running_buffer,
    }
    for field in settings["gel_fields"]:
        if field["type"] == "checkboxes":
            continue
        form[f"gel_{field['name']}"] = gel_values.get(
            field["name"],
            field["options"][0] if field["type"] == "select" else "",
        )
    fields_by_name = {
        field["name"]: field for field in settings["lane_fields"]
    }
    for lane_index in range(10):
        for name in settings["lane_fields_by_experiment"]["S1 time course"]:
            field = fields_by_name[name]
            value = ""
            if lane_index == 0 and name == "minicircle":
                value = minicircle
            elif field["type"] == "select":
                value = field["options"][0]
            form[f"lane_{lane_index}_{name}"] = value
    return form


# Keep old note values available after installing structured project settings.
def test_legacy_notes_remain_visible(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    write_test_jpeg(project_folder / "LAB 2026-12-25 10h11m12s.jpg")
    (project_folder / "LAB 2026-12-25 10h11m12s.json").write_text(
        json.dumps(
            {
                "title": "Old gel title",
                "gel_type": "agarose",
                "lanes": "Ladder\nSample 1",
                "free_notes": "Old note remains visible",
                "linked_scans": "old data ignored",
            }
        ),
        encoding="utf-8",
    )
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )

    response = client.get("/gel/Project/LAB%202026-12-25%2010h11m12s")

    assert response.status_code == 200
    assert b'value="Old gel title"' in response.data
    assert b"<h1>Old gel title</h1>" in response.data
    assert b">Name</label>" in response.data
    assert b">Details</label>" not in response.data
    assert b"Old note remains visible" in response.data
    assert b"old data ignored" not in response.data
    assert b"Linked scans" not in response.data
    assert re.search(rb'id="add-band"(?![^>]*disabled)', response.data)
    assert b"No picture is available for this gel." not in response.data
    assert b"No picture is available for this gel." not in response.data
    assert b'id="top-save"' in response.data
    assert b'id="bottom-save"' in response.data
    assert b"Unsaved changes" not in response.data
    assert b"annotations.js?v=4" in response.data


# Keep the Name save button immediately after its input.
def test_top_save_stays_next_to_name():
    response = make_test_client().get(
        "/gel/Project%20A/AFEK%202026-12-23%2015h29m01s"
    )
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert page.index('id="gel_details"') < page.index('id="top-save"')
    assert ".gel-name-row .gel-field { flex: 0 1 auto; }" in page


# Show gels newest first with automatic names and separate scan metadata.
def test_gel_list_shows_gels_and_default_sort():
    response = make_test_client().get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Download import template" in page
    assert "Import annotations" in page
    assert 'name="annotations"' in page
    assert page.index("2026-12-24") < page.index("2026-12-23")
    assert "No JPEG or TIF found. Export one from the imager software." not in page
    assert "Fluorescein" in page
    assert page.index("<th>Preview</th>") < page.index("<th>Display name</th>")
    assert (
        page.index("<th>Display name</th>")
        < page.index("<th>Original file</th>")
    )
    assert (
        page.index("<th>Original file</th>")
        < page.index("<th>Project</th>")
    )
    assert page.index("<th>Date</th>") < page.index("<th>Time</th>")
    assert page.index("<th>Time</th>") < page.index("<th>Channel</th>")
    assert page.index('id="minicircle"') < page.index('id="label"')
    normalized_page = " ".join(page.split())
    assert (
        '<a href="/gel/Project%20B/LAB%202026-12-24%2009h10m11s"> '
        "2026-12-24_0910 </a>"
    ) in normalized_page
    assert "<td>09h10m11s</td>" in normalized_page
    assert "<td>Project B</td>" in normalized_page


# Filter the gel list by project and sort it by project name.
def test_gel_list_filters_and_sorts_by_project():
    response = make_test_client().get("/?project=Project%20B&sort=project")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Project B" in page
    assert "2026-12-23" not in page


# Keep the missing-preview hint visible when a project has no picture files.
def test_gel_list_shows_hint_for_missing_preview(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    (project_folder / "LAB 2026-12-25 10h11m12s.scn").write_text("test file")
    client = create_app(tmp_path).test_client()

    page = client.get("/").get_data(as_text=True)

    assert "No JPEG or TIF found. Export one from the imager software." in page


# Let the sample demo open both project pages and show its saved annotations.
def test_sample_demo_gel_pages_open_with_images_and_bands():
    client = make_test_client()
    demo_url = "/gel/Project%20A/AFEK%202026-12-23%2015h29m01s"
    second_project_url = "/gel/Project%20B/LAB%202026-12-24%2009h10m11s"

    demo_page = client.get(demo_url)
    assert demo_page.status_code == 200
    assert b"<h1>S1 time course demo</h1>" in demo_page.data
    assert b'"DS MC"' in demo_page.data
    assert b'"SS MC"' in demo_page.data
    assert b'value="demo time-course"' in demo_page.data
    assert client.get(
        "/annotated/Project%20A/AFEK%202026-12-23%2015h29m01s"
    ).status_code == 200
    assert client.get(second_project_url).status_code == 200


# Filter by tags and add a tag to multiple gels without changing other notes.
def test_bulk_tags_filters_search_and_export(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    first_image = project_folder / "LAB 2026-12-25 10h11m12s.jpg"
    second_image = project_folder / "LAB 2026-12-26 10h11m13s.jpg"
    write_test_jpeg(first_image)
    write_test_jpeg(second_image)
    first_notes = project_folder / "LAB 2026-12-25 10h11m12s.json"
    second_notes = project_folder / "LAB 2026-12-26 10h11m13s.json"
    first_data = {
        "free_notes": "keep this note",
        "linked_scans": [{"gel_id": "old"}],
        "tags": ["rescan"],
    }
    second_data = {"conclusion": "keep this too"}
    first_notes.write_text(json.dumps(first_data), encoding="utf-8")
    second_notes.write_text(json.dumps(second_data), encoding="utf-8")

    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    gels, _ = scan_gel_folder(tmp_path)

    response = client.post(
        "/tags/bulk",
        data={"gel_ids": [gel["id"] for gel in gels], "tag": "#KINETICS"},
    )

    assert response.status_code == 302
    assert json.loads(first_notes.read_text(encoding="utf-8")) == {
        **first_data,
        "tags": ["rescan", "kinetics"],
    }
    assert json.loads(second_notes.read_text(encoding="utf-8")) == {
        **second_data,
        "tags": ["kinetics"],
    }

    list_page = client.get("/?tag=rescan").get_data(as_text=True)
    assert "#rescan" in list_page
    assert "10h11m12s" in list_page
    assert "10h11m13s" not in list_page
    search_page = client.get("/?search=kinetics").get_data(as_text=True)
    assert "10h11m12s" in search_page
    assert "10h11m13s" in search_page

    gel_page = client.get("/gel/Project/LAB%202026-12-25%2010h11m12s")
    assert gel_page.status_code == 200
    assert b'value="rescan kinetics"' in gel_page.data
    assert b'data-tag="rescan"' in gel_page.data
    assert b"Linked scans" not in gel_page.data

    export = client.get("/export.csv")
    headers = export.data.decode("utf-8-sig").splitlines()[0]
    assert "tags" in headers
    assert "linked_scans" not in headers
    assert b"#rescan; #kinetics" in export.data


# Hide gels from the list and export, then reveal and unhide them safely.
def test_hidden_gels_are_excluded_and_can_be_shown(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    hidden_filename = "LAB 2026-12-25 10h11m12s.jpg"
    visible_filename = "LAB 2026-12-26 10h11m13s.jpg"
    hidden_image = project_folder / hidden_filename
    visible_image = project_folder / visible_filename
    write_test_jpeg(hidden_image)
    write_test_jpeg(visible_image)
    image_bytes = (hidden_image.read_bytes(), visible_image.read_bytes())
    hidden_notes_path = project_folder / "LAB 2026-12-25 10h11m12s.json"
    original_notes = {
        "gel": {
            "details": "Hidden target",
            "experiment_type": "S1 time course",
            "lane_count": 10,
        },
        "lanes": [
            {"minicircle": "HA_6", "minicircle_label": "fluorescein-labeled"}
        ],
        "tags": ["secret"],
        "conclusion": "Keep these notes.",
    }
    hidden_notes_path.write_text(
        json.dumps(original_notes), encoding="utf-8"
    )
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    gels, _ = scan_gel_folder(tmp_path)
    hidden_id = next(gel["id"] for gel in gels if hidden_filename in gel["files"])
    gel_url = "/gel/Project/LAB%202026-12-25%2010h11m12s"

    hide_response = client.post(
        "/gels/hide", data={"gel_ids": hidden_id}
    )
    hidden_notes = json.loads(hidden_notes_path.read_text(encoding="utf-8"))
    default_list = client.get("/").get_data(as_text=True)
    hidden_search = client.get("/?search=secret").get_data(as_text=True)
    hidden_label_filter = client.get(
        "/?label=fluorescein-labeled"
    ).get_data(as_text=True)
    unlabeled_filter = client.get("/?label=unlabeled").get_data(as_text=True)
    export = client.get("/export.csv")

    assert hide_response.status_code == 302
    assert hidden_notes == {**original_notes, "hidden": True}
    assert "Hidden target" not in default_list
    assert "Hidden target" not in hidden_search
    assert '<option value="secret"' not in hidden_search
    assert "fluorescein-labeled" not in hidden_label_filter
    assert visible_filename in unlabeled_filter
    assert hidden_filename not in unlabeled_filter
    assert hidden_filename.encode() not in export.data
    assert b"lane_minicircle_label" in export.data

    visible_hidden_list = client.get("/?show_hidden=yes").get_data(as_text=True)
    assert "Hidden target" in visible_hidden_list
    assert 'class="hidden-gel"' in visible_hidden_list
    assert "<strong class=\"hidden-mark\">hidden</strong>" in visible_hidden_list
    assert "Unhide selected gels" in visible_hidden_list
    filtered_hidden_list = client.get(
        "/?show_hidden=yes&label=fluorescein-labeled"
    ).get_data(as_text=True)
    assert "Hidden target" in filtered_hidden_list

    unhide_response = client.post(
        "/gels/unhide",
        data={"gel_ids": hidden_id, "show_hidden": "yes"},
    )
    assert unhide_response.status_code == 302
    assert json.loads(hidden_notes_path.read_text(encoding="utf-8")) == original_notes

    gel_page = client.get(gel_url).get_data(as_text=True)
    assert "Hide this gel" in gel_page
    client.post(gel_url + "/visibility")
    hidden_page = client.get(gel_url).get_data(as_text=True)
    assert "Unhide this gel" in hidden_page
    assert json.loads(hidden_notes_path.read_text(encoding="utf-8")) == {
        **original_notes,
        "hidden": True,
    }
    client.post(gel_url + "/visibility")
    assert json.loads(hidden_notes_path.read_text(encoding="utf-8")) == original_notes
    assert (hidden_image.read_bytes(), visible_image.read_bytes()) == image_bytes


# Include unannotated gels and their settings choices in the import template.
def test_import_template_includes_every_visible_gel_and_allowed_values(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    write_test_jpeg(project_folder / "LAB 2026-12-25 10h11m12s.jpg")
    write_test_jpeg(project_folder / "LAB 2026-12-26 10h11m13s.jpg")
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )

    response = client.get("/import-template.zip")

    assert response.status_code == 200
    with ZipFile(BytesIO(response.data)) as archive:
        assert set(archive.namelist()) == {
            "gel_annotations.csv",
            "allowed_values.txt",
        }
        rows = list(
            csv.DictReader(
                StringIO(archive.read("gel_annotations.csv").decode("utf-8-sig"))
            )
        )
        allowed_values = archive.read("allowed_values.txt").decode("utf-8")
    assert len(rows) == 20
    assert len({row["original_files"] for row in rows}) == 2
    assert "Minicircle label (minicircle_label)" in allowed_values
    assert "fluorescein-labeled" in allowed_values


# Preview and apply imports without overwriting existing fields or touching images.
def test_import_preview_apply_conflicts_custom_values_and_overwrite(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    image_path = project_folder / "LAB 2026-12-25 10h11m12s.jpg"
    write_test_jpeg(image_path)
    original_image = image_path.read_bytes()
    notes_path = project_folder / "LAB 2026-12-25 10h11m12s.json"
    original_notes = {
        "gel": {
            "details": "Keep this name",
            "running_buffer": "TB",
            "lane_count": 10,
        },
        "lanes": [{"minicircle": "HA_6"}],
        "bands": [{"name": "old band", "position": 50, "lanes": [1]}],
        "tags": ["existing"],
    }
    notes_path.write_text(json.dumps(original_notes), encoding="utf-8")
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    settings_path = project_folder / "gel_settings.json"
    original_settings = settings_path.read_bytes()

    export = client.get("/export.csv")
    rows = list(
        csv.DictReader(StringIO(export.data.decode("utf-8-sig")))
    )
    for index, row in enumerate(rows):
        row["gel_details"] = "Imported name"
        row["gel_running_buffer"] = "TBE" if index == 0 else "TB"
        row["gel_quality_flags"] = '["custom flag"]'
        row["lane_minicircle"] = "Custom circle" if index < 2 else ""
        row["tags"] = "#imported"
        row["bands"] = "not imported"
        row["display_name"] = "not imported"
        row["date"] = "1900-01-01"
    rows.append(
        dict(rows[0], project="Missing", original_files="missing.jpg")
    )
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    upload_bytes = output.getvalue().encode("utf-8")
    preview = client.post(
        "/import/annotations",
        data={"annotations": (BytesIO(upload_bytes), "changes.csv")},
        content_type="multipart/form-data",
    )

    assert preview.status_code == 200
    assert b"Rows that match no gel" in preview.data
    assert b"missing.jpg" in preview.data
    assert b"Running buffer" in preview.data
    assert b"Custom circle" in preview.data
    assert b"Fields to change" in preview.data
    assert json.loads(notes_path.read_text(encoding="utf-8")) == original_notes
    token = re.search(rb'name="token" value="([^"]+)"', preview.data).group(1)

    applied = client.post("/import/apply", data={"token": token.decode("ascii")})

    assert applied.status_code == 302
    saved = json.loads(notes_path.read_text(encoding="utf-8"))
    assert saved["gel"]["details"] == "Keep this name"
    assert saved["gel"]["running_buffer"] == "TB"
    assert saved["gel"]["quality_flags"] == ["custom flag"]
    assert saved["lanes"][0]["minicircle"] == "HA_6"
    assert saved["lanes"][1]["minicircle"] == "Custom circle"
    assert saved["bands"] == original_notes["bands"]
    assert saved["tags"] == ["existing", "needs-review"]
    gel_page = client.get(
        "/gel/Project/LAB%202026-12-25%2010h11m12s"
    ).data
    assert b'value="__other__" selected>Other...</option>' in gel_page
    assert b'value="Custom circle"' in gel_page
    assert b'name="other_gel_quality_flags"' in gel_page
    assert b'value="custom flag"' in gel_page
    assert image_path.read_bytes() == original_image
    assert settings_path.read_bytes() == original_settings
    assert not list(project_folder.glob("*.annotated.png"))

    overwrite_rows = list(
        csv.DictReader(
            StringIO(client.get("/export.csv").data.decode("utf-8-sig"))
        )
    )
    for row in overwrite_rows:
        row["gel_details"] = "Overwritten name"
        row["gel_running_buffer"] = "TBE"
    overwrite_output = StringIO(newline="")
    overwrite_writer = csv.DictWriter(
        overwrite_output, fieldnames=overwrite_rows[0].keys()
    )
    overwrite_writer.writeheader()
    overwrite_writer.writerows(overwrite_rows)
    overwrite_preview = client.post(
        "/import/annotations",
        data={
            "annotations": (
                BytesIO(overwrite_output.getvalue().encode("utf-8")),
                "overwrite.csv",
            ),
            "overwrite_existing": "yes",
        },
        content_type="multipart/form-data",
    )
    overwrite_token = re.search(
        rb'name="token" value="([^"]+)"', overwrite_preview.data
    ).group(1)
    assert b"Existing values will be overwritten." in overwrite_preview.data
    assert client.post(
        "/import/apply", data={"token": overwrite_token.decode("ascii")}
    ).status_code == 302
    overwritten = json.loads(notes_path.read_text(encoding="utf-8"))
    assert overwritten["gel"]["details"] == "Overwritten name"
    assert overwritten["gel"]["running_buffer"] == "TBE"
    assert overwritten["tags"] == ["existing", "needs-review"]


# Hiding an unannotated gel creates only its hidden mark, not a fake annotation.
def test_hiding_unannotated_gel_only_adds_hidden_mark(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    filename = "LAB 2026-12-25 10h11m12s.jpg"
    write_test_jpeg(project_folder / filename)
    client = create_app(tmp_path).test_client()
    gels, _ = scan_gel_folder(tmp_path)

    response = client.post("/gels/hide", data={"gel_ids": gels[0]["id"]})
    notes = json.loads(
        (project_folder / "LAB 2026-12-25 10h11m12s.json").read_text(
            encoding="utf-8"
        )
    )
    default_list = client.get("/").get_data(as_text=True)
    shown_list = client.get("/?show_hidden=yes").get_data(as_text=True)

    assert response.status_code == 302
    assert notes == {"hidden": True}
    assert filename not in default_list
    assert "10h11m12s" in shown_list
    assert "<td>no</td>" in shown_list


# Copy another annotated gel into the form without saving its JSON notes.
def test_copy_annotation_stays_unsaved_until_save(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    write_test_jpeg(project_folder / "LAB 2026-12-25 10h11m12s.jpg")
    write_test_jpeg(project_folder / "LAB 2026-12-26 10h11m13s.jpg")
    source_notes = project_folder / "LAB 2026-12-25 10h11m12s.json"
    source_notes.write_text(
        json.dumps(
            {
                "gel": {
                    "details": "Copied details",
                    "experiment_type": "S1 time course",
                    "lane_count": 10,
                },
                "lanes": [{"minicircle": "HA_6"}],
                "tags": ["source-tag"],
                "bands": [
                    {"name": "stuck in well", "position": 25, "lanes": [1]}
                ],
            }
        ),
        encoding="utf-8",
    )
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    gels, _ = scan_gel_folder(tmp_path)
    source_id = next(gel["id"] for gel in gels if "10h11m12s" in gel["time"])
    target_url = "/gel/Project/LAB%202026-12-26%2010h11m13s"
    target_notes = project_folder / "LAB 2026-12-26 10h11m13s.json"

    invalid_copy = client.post(target_url, data={"copy_from": "missing"})
    assert invalid_copy.status_code == 400

    response = client.post(
        target_url + "/copy", data={"source_gel_id": source_id}
    )
    copied_page = client.get(response.headers["Location"])

    assert response.status_code == 302
    assert copied_page.status_code == 200
    assert b'value="Copied details"' in copied_page.data
    assert b'value="source-tag"' in copied_page.data
    assert b"HA_6" in copied_page.data
    assert b'"name": "stuck in well"' in copied_page.data
    assert not target_notes.exists()
    settings = load_settings(project_folder / "gel_settings.json")
    form = make_annotation_form(settings, "Copied details", "TBE", "HA_6")
    form["copy_from"] = source_id
    form["tags"] = "source-tag"
    form["bands"] = json.dumps(
        [{"name": "stuck in well", "position": 25, "lanes": [1]}]
    )
    saved_response = client.post(response.headers["Location"], data=form)
    saved_copy = json.loads(target_notes.read_text(encoding="utf-8"))
    assert saved_response.status_code == 302
    assert saved_copy["gel"]["details"] == "Copied details"
    assert saved_copy["lanes"][0]["minicircle"] == "HA_6"
    assert saved_copy["tags"] == ["source-tag"]
    assert saved_copy["bands"] == [
        {"name": "stuck in well", "position": 25.0, "lanes": [1]}
    ]


# Save field defaults to settings and prefill a new gel without saving its notes.
def test_save_and_apply_project_defaults(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    write_test_jpeg(project_folder / "LAB 2026-12-25 10h11m12s.jpg")
    write_test_jpeg(project_folder / "LAB 2026-12-26 10h11m13s.jpg")
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    settings_path = project_folder / "gel_settings.json"
    settings = load_settings(settings_path)
    first_url = "/gel/Project/LAB%202026-12-25%2010h11m12s"
    first_notes = project_folder / "LAB 2026-12-25 10h11m12s.json"
    form = make_annotation_form(settings, "Reusable details", "TB", "HA_6")

    response = client.post(first_url + "/defaults", data=form)
    saved_settings = load_settings(settings_path)

    assert response.status_code == 302
    assert not first_notes.exists()
    assert saved_settings["field_defaults"]["gel"]["details"] == "Reusable details"
    assert saved_settings["field_defaults"]["gel"]["running_buffer"] == "TB"
    assert saved_settings["field_defaults"]["lane"]["minicircle"] == "HA_6"

    new_page = client.get("/gel/Project/LAB%202026-12-26%2010h11m13s")
    assert new_page.status_code == 200
    assert b'value="Reusable details"' in new_page.data
    assert re.search(rb'value="TB"\s+selected', new_page.data)
    assert re.search(rb'value="HA_6"\s+selected', new_page.data)
    assert not (project_folder / "LAB 2026-12-26 10h11m13s.json").exists()
    assert client.get("/").data.count(b"<td>no</td>") == 2


# Save a gel-type preset into settings without saving annotations or images.
def test_save_gel_type_preset_updates_only_project_settings(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    image_path = project_folder / "LAB 2026-12-25 10h11m12s.jpg"
    write_test_jpeg(image_path)
    original_image = image_path.read_bytes()
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    gel_url = "/gel/Project/LAB%202026-12-25%2010h11m12s"
    page = client.get(gel_url)

    assert page.status_code == 200
    assert b"Save these values as the preset for this gel type" in page.data
    assert b'"acrylamide_percent": 10' in page.data
    assert b'"pre_run": "1 hour"' in page.data
    assert b'"power": "450 V"' in page.data

    response = client.post(
        gel_url + "/gel-type-preset",
        data={
            "gel_gel_type": "denaturing",
            "gel_acrylamide_percent": "12",
            "gel_pre_run": "45 min",
            "gel_power": "500 V",
        },
    )

    settings = load_settings(project_folder / "gel_settings.json")
    assert response.status_code == 302
    assert settings["gel_type_presets"]["denaturing"] == {
        "acrylamide_percent": 12.0,
        "pre_run": "45 min",
        "power": "500 V",
    }
    assert settings["gel_type_presets"]["native"] == {}
    assert not (project_folder / "LAB 2026-12-25 10h11m12s.json").exists()
    assert image_path.read_bytes() == original_image


# Show unrecognized files on their own page.
def test_unrecognized_files_page(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    (project_folder / "notes.txt").write_text("temporary test file")
    (project_folder / "notes (1).txt").write_text("temporary duplicate")
    (project_folder / "export (2).raw16.tif").write_text("temporary duplicate")
    (project_folder / "notes (2) extra.txt").write_text("not a duplicate suffix")
    response = create_app(tmp_path).test_client().get("/unrecognized")

    assert response.status_code == 200
    assert b"notes.txt" in response.data
    assert response.data.count(
        b"looks like a duplicate copy made by Finder or the browser"
    ) == 2


# Serve previews from both configured sample projects.
def test_preview_route():
    client = make_test_client()

    assert client.get(
        "/image/Project%20A/AFEK%202026-12-23%2015h29m01s"
    ).status_code == 200
    assert client.get(
        "/image/Project%20B/LAB%202026-12-24%2009h10m11s"
    ).status_code == 200


# Return 404 for a gel that has no usable preview file.
def test_preview_route_rejects_missing_picture(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    (project_folder / "LAB 2026-12-25 10h11m12s.scn").write_text("test file")
    client = create_app(tmp_path).test_client()

    assert client.get("/image/Project/LAB%202026-12-25%2010h11m12s").status_code == 404


# Serve the cached JPEG preview when a gel only has a normal TIFF file.
def test_tiff_preview_route(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    tiff_path = project_folder / "LAB 2026-12-25 10h11m12s.tif"
    Image.new("RGB", (900, 600), "navy").save(tiff_path, format="TIFF")
    original_bytes = tiff_path.read_bytes()
    client = create_app(tmp_path).test_client()

    response = client.get(
        "/image/Project/LAB%202026-12-25%2010h11m12s"
    )

    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"
    assert tiff_path.read_bytes() == original_bytes
    assert (
        project_folder
        / ".gel-image-organizer-preview-cache"
        / f"{tiff_path.name}.preview.jpg"
    ).is_file()


# Load a gel page and save structured annotation without changing its image.
def test_gel_page_saves_annotation_and_exports_csv(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    image_path = project_folder / "LAB 2026-12-25 10h11m12s.jpg"
    write_test_jpeg(image_path)
    original_image_bytes = image_path.read_bytes()
    notes_path = project_folder / "LAB 2026-12-25 10h11m12s.json"
    old_lane = {
        "prep_batch": "2026-11-18",
        "s1_stock": "old stock",
        "replicate": "A",
        "exclude_from_analysis": "no",
        "exclude_reason": "old reason",
    }
    notes_path.write_text(
        json.dumps({"gel": {"lane_count": 10}, "lanes": [old_lane]}),
        encoding="utf-8",
    )
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    gel_url = "/gel/Project/LAB%202026-12-25%2010h11m12s"

    settings_page = client.get("/project/Project/settings")
    assert settings_page.status_code == 200
    assert b"s1_minicircle" in settings_page.data
    setup_response = client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    assert setup_response.status_code == 302
    response = client.get(gel_url)
    assert response.status_code == 200
    assert b"no preview" not in response.data
    assert b"fill-series" in response.data
    assert b"All lanes" in response.data
    assert b"Hide this gel" in response.data
    assert b"Linked scans" not in response.data
    assert b"1. Gel" in response.data
    assert b"2. Lanes" in response.data
    assert b"3. Picture" in response.data
    assert b"Copy annotation from this gel" in response.data
    assert b"Save these gel values as project defaults" in response.data
    save_bar = response.data.split(b'id="save-bar"', 1)[1]
    assert b"First lane position" in save_bar
    assert b"Last lane position" in save_bar
    assert b"Raise the first number or lower the last number" in save_bar
    assert b"<summary>First / last lane position</summary>" not in response.data
    assert b"Add new option..." in response.data
    assert b'class="add-option"' not in response.data
    assert b"Original file: LAB 2026-12-25 10h11m12s.jpg" in response.data
    assert b"Experiment type: \xe2\x80\x94" in response.data
    assert b">Name</label>" in response.data
    assert b">Details</label>" not in response.data
    assert (
        response.data.index(b'id="fill-series"')
        < response.data.index(b"Select lane rows using the first column")
        < response.data.index(b'class="lane-table-wrap"')
    )

    form_data = {
        "gel_details": "LacI looping, buffer test 1",
        "gel_experiment_type": "S1 time course",
        "gel_gel_type": "denaturing",
        "gel_thickness_mm": "1",
        "gel_running_buffer": "TBE",
        "gel_stain": "SYBR Gold",
        "gel_lane_count": "10",
        "gel_loading_dye": "F dye ++",
        "gel_ladder": "none",
        "gel_quality_flags": ["saturated"],
        "gel_after_run": ["quantified"],
        "gel_first_lane_position": "8",
        "gel_last_lane_position": "92",
        "lane_0_lane_role": "sample",
        "lane_0_minicircle": "HA_5",
        "lane_0_enzyme": "S1",
        "lane_0_s1_dilution": "1:10",
        "lane_0_time_min": "1",
    }
    response = client.post(gel_url, data=form_data)

    assert response.status_code == 302
    assert image_path.read_bytes() == original_image_bytes
    invalid_annotation = dict(form_data, gel_first_lane_position="nan")
    invalid_response = client.post(gel_url, data=invalid_annotation)
    assert invalid_response.status_code == 400
    assert image_path.read_bytes() == original_image_bytes
    assert notes_path.is_file()
    saved_data = notes_path.read_text(encoding="utf-8")
    assert '"title": "LacI looping, buffer test 1"' in saved_data
    assert '"experiment_type": "S1 time course"' in saved_data
    assert '"minicircle": "HA_5"' in saved_data
    assert '"first_lane_position": 8.0' in saved_data
    assert '"last_lane_position": 92.0' in saved_data
    saved_annotation = json.loads(saved_data)
    assert all(
        saved_annotation["lanes"][0][name] == old_lane[name]
        for name in old_lane
    )
    dropdown_response = client.post(
        "/project/Project/options",
        json={"field": "minicircle", "option": "HA_NEW"},
    )
    band_response = client.post(
        "/project/Project/options",
        json={
            "field": "band_names:denaturing_s1",
            "option": "new experimental band",
        },
    )
    assert dropdown_response.status_code == 200
    assert band_response.status_code == 200
    settings_data = (project_folder / "gel_settings.json").read_text(
        encoding="utf-8"
    )
    assert "HA_NEW" in settings_data
    assert "new experimental band" in settings_data
    saved_page = client.get(response.headers["Location"])
    assert b"Experiment type: S1 time course" in saved_page.data
    assert b'value="LacI looping, buffer test 1"' in saved_page.data
    list_page = client.get("/")
    normalized_list_page = b" ".join(list_page.data.split())
    assert (
        b'<a href="/gel/Project/LAB%202026-12-25%2010h11m12s"> '
        b"LacI looping, buffer test 1 </a>"
    ) in normalized_list_page
    assert client.get("/?search=HA_5").status_code == 200
    assert client.get("/?experiment_type=S1%20time%20course").status_code == 200
    assert client.get("/?minicircle=HA_5").status_code == 200
    export = client.get("/export.csv")
    assert export.status_code == 200
    assert b"original_files" in export.data
    assert b"tags" in export.data
    assert b"linked_scans" not in export.data
    assert b"LAB 2026-12-25 10h11m12s.jpg" in export.data
    assert b"LacI looping, buffer test 1" in export.data
    assert export.data.count(b"\r\n") == 11
    csv_headers = export.data.decode("utf-8").splitlines()[0]
    assert "lane_prep_batch" not in csv_headers
    assert "lane_s1_stock" not in csv_headers
    assert "lane_replicate" not in csv_headers
    assert "lane_exclude_from_analysis" not in csv_headers
    assert "lane_exclude_reason" not in csv_headers

    image_response = client.post(gel_url + "/annotated", data=form_data)
    assert image_response.status_code == 302
    annotated_path = project_folder / "LAB 2026-12-25 10h11m12s.annotated.png"
    assert annotated_path.is_file()
    assert image_path.read_bytes() == original_image_bytes
    with Image.open(annotated_path) as annotated_image:
        assert annotated_image.size[0] > 200
        assert annotated_image.size[1] > 100
        assert annotated_image.getpixel((0, 0)) == (255, 255, 255)
    assert client.get(
        "/annotated/Project/LAB%202026-12-25%2010h11m12s"
    ).status_code == 200
    generated_export = client.get("/export.csv")
    assert b"annotated.png" not in generated_export.data
    assert b"LacI looping, buffer test 1" in generated_export.data

    uploaded_image = BytesIO()
    Image.new("RGB", (30, 20), "red").save(uploaded_image, format="PNG")
    upload_response = client.post(
        gel_url + "/annotated-upload",
        data={"annotated_image": (BytesIO(uploaded_image.getvalue()), "mine.png")},
        content_type="multipart/form-data",
    )
    assert upload_response.status_code == 302
    with Image.open(annotated_path) as uploaded_copy:
        assert uploaded_copy.size == (30, 20)
    assert image_path.read_bytes() == original_image_bytes


# Save band names and lane selections and draw only in the image's right margin.
def test_band_marks_save_export_and_render_in_margin(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    image_path = project_folder / "LAB 2026-12-25 10h11m12s.jpg"
    write_test_jpeg(image_path)
    original_image = image_path.read_bytes()
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    gel_url = "/gel/Project/LAB%202026-12-25%2010h11m12s"
    page = client.get(gel_url)
    assert b'id="add-band"' in page.data
    assert b"Add band" in page.data
    assert b"Click on the picture at the height of the band" in page.data
    assert b"Bands are saved when you click Save." in page.data
    assert b'id="band-table"' in page.data
    assert b"Click the gel image to position a band." not in page.data
    assert b'id="make-annotated-image"' in page.data
    assert b"position: fixed" in page.data
    assert b'"S1 time course": "denaturing_s1"' in page.data

    bands = [
        {"name": "DS MC", "position": 50, "lanes": [1, 3]},
        {"name": "smear", "position": 70, "lanes": [2]},
    ]
    settings = load_settings(project_folder / "gel_settings.json")
    form = make_annotation_form(settings, "Band test", "TBE", "HA_5")
    form["bands"] = json.dumps(bands)
    response = client.post(gel_url, data=form)
    saved = json.loads(
        (project_folder / "LAB 2026-12-25 10h11m12s.json").read_text(
            encoding="utf-8"
        )
    )

    assert response.status_code == 302
    assert saved["bands"] == [
        {"name": "DS MC", "position": 50.0, "lanes": [1, 3]},
        {"name": "smear", "position": 70.0, "lanes": [2]},
    ]
    saved_page = client.get(response.headers["Location"])
    assert b'data-state="saved"' in saved_page.data
    assert b'"DS MC"' in saved_page.data
    exported = client.get("/export.csv")
    rows = list(
        csv.DictReader(
            exported.data.decode("utf-8-sig").splitlines()
        )
    )
    assert rows[0]["bands"] == "DS MC"
    assert rows[1]["bands"] == "smear"
    assert rows[2]["bands"] == "DS MC"
    assert rows[3]["bands"] == ""

    image_response = client.post(gel_url + "/annotated", data=form)
    annotated_path = project_folder / "LAB 2026-12-25 10h11m12s.annotated.png"
    assert image_response.status_code == 302
    with Image.open(annotated_path) as annotated:
        strip_height = annotated.height - 100
        band_y = strip_height + 50
        assert annotated.width > 200
        assert annotated.getpixel((206, band_y)) == (0, 0, 0)
        gel_pixel = annotated.getpixel((100, band_y))
        assert gel_pixel[2] > 100 and gel_pixel[0] < 20
    assert image_path.read_bytes() == original_image


    invalid_bands = [
        [{"name": "unknown", "position": 50, "lanes": [1]}],
        [{"name": "smear", "position": 101, "lanes": [1]}],
        [{"name": "smear", "position": 50, "lanes": [11]}],
    ]
    for band_data in invalid_bands:
        invalid_form = dict(form, bands=json.dumps(band_data))
        invalid_response = client.post(gel_url, data=invalid_form)
        assert invalid_response.status_code == 400
    assert image_path.read_bytes() == original_image


# Allow bands for an experiment without an experiment-specific mapping.
def test_unmapped_experiment_can_save_project_band_names(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    image_path = project_folder / "LAB 2026-12-25 10h11m12s.jpg"
    write_test_jpeg(image_path)
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )
    gel_url = "/gel/Project/LAB%202026-12-25%2010h11m12s"
    page = client.get(gel_url)
    assert b'id="add-band"' in page.data
    assert b"Choose an experiment type in part 1 first" not in page.data

    settings = load_settings(project_folder / "gel_settings.json")
    form = make_annotation_form(settings, "Other experiment", "TBE", "HA_5")
    form["gel_experiment_type"] = "__other__"
    form["other_gel_experiment_type"] = "Other experiment"
    form["bands"] = json.dumps(
        [{"name": "DS MC", "position": 45, "lanes": [1, 2]}]
    )
    response = client.post(gel_url, data=form)
    saved = json.loads(
        (project_folder / "LAB 2026-12-25 10h11m12s.json").read_text(
            encoding="utf-8"
        )
    )

    assert response.status_code == 302
    assert saved["bands"] == [
        {"name": "DS MC", "position": 45.0, "lanes": [1, 2]}
    ]


# Copy the selected experiment's lane and band setup to a new option.
def test_new_experiment_option_endpoint_copies_setup(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    client.post(
        "/project/Project/settings", data={"template": "s1_minicircle.json"}
    )

    response = client.post(
        "/project/Project/options",
        json={
            "field": "experiment_type",
            "option": "New experiment",
            "source_experiment_type": "S1 time course",
        },
    )
    settings = load_settings(project_folder / "gel_settings.json")

    assert response.status_code == 200
    assert settings["lane_fields_by_experiment"]["New experiment"] == (
        settings["lane_fields_by_experiment"]["S1 time course"]
    )
    assert settings["band_names_by_experiment"]["New experiment"] == (
        "denaturing_s1"
    )
