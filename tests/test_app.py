from io import BytesIO
import json
from pathlib import Path

from app import create_app
from gel_scanner import scan_gel_folder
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
    assert b"Old note remains visible" in response.data
    assert b"old data ignored" not in response.data
    assert b"Linked scans" not in response.data


# Show gels with the newest first and scanner time until annotation exists.
def test_gel_list_shows_gels_and_default_sort():
    response = make_test_client().get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert page.index("2026-12-24") < page.index("2026-12-23")
    assert "no preview" in page
    assert "Fluorescein" in page
    assert page.index("<th>Preview</th>") < page.index("<th>Display name</th>")
    assert page.index("<th>Display name</th>") < page.index("<th>Project</th>")
    normalized_page = " ".join(page.split())
    assert (
        '<a href="/gel/Project%20B/LAB%202026-12-24%2009h10m11s"> '
        "09h10m11s </a>"
    ) in normalized_page
    assert "<td>Project B</td>" in normalized_page


# Filter the gel list by project and sort it by project name.
def test_gel_list_filters_and_sorts_by_project():
    response = make_test_client().get("/?project=Project%20B&sort=project")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Project B" in page
    assert "2026-12-23" not in page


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


# Show unrecognized files on their own page.
def test_unrecognized_files_page():
    response = make_test_client().get("/unrecognized")

    assert response.status_code == 200
    assert b"notes.txt" in response.data


# Serve a registered preview and reject a gel without a JPEG.
def test_preview_route():
    client = make_test_client()

    assert client.get(
        "/image/Project%20A/AFEK%202026-12-23%2015h29m01s"
    ).status_code == 200
    assert client.get(
        "/image/Project%20B/LAB%202026-12-24%2009h10m11s"
    ).status_code == 404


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
    assert b"copy-lanes" in response.data
    assert b"All lanes" in response.data
    assert b"Linked scans" not in response.data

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
    assert b'value="LacI looping, buffer test 1"' in saved_page.data
    list_page = client.get("/")
    normalized_list_page = b" ".join(list_page.data.split())
    assert (
        b'<a href="/gel/Project/LAB%202026-12-25%2010h11m12s"> '
        b"2026-12-25_S1-time-course_LacI-looping,-buffer-test-1_1011 </a>"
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
        assert annotated_image.size[0] == 200
        assert annotated_image.size[1] > 100
        assert annotated_image.getpixel((0, 0)) == (255, 255, 255)
    assert client.get(
        "/annotated/Project/LAB%202026-12-25%2010h11m12s"
    ).status_code == 200
    generated_export = client.get("/export.csv")
    assert b"annotated.png" not in generated_export.data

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
