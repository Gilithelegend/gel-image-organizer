from pathlib import Path

from app import create_app


SAMPLE_DATA = Path(__file__).parent.parent / "sample_data"


# Create a test client for pages that read the sample project folders.
def make_test_client():
    app = create_app(SAMPLE_DATA)
    app.config["TESTING"] = True
    return app.test_client()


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
    image_path.write_bytes(b"sample image bytes")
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

    response = client.post(
        gel_url,
        data={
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
            "lane_0_replicate": "A",
            "lane_0_exclude_from_analysis": "no",
        },
    )

    assert response.status_code == 302
    assert image_path.read_bytes() == b"sample image bytes"
    notes_path = project_folder / "LAB 2026-12-25 10h11m12s.json"
    assert notes_path.is_file()
    saved_data = notes_path.read_text(encoding="utf-8")
    assert '"title": "LacI looping, buffer test 1"' in saved_data
    assert '"experiment_type": "S1 time course"' in saved_data
    assert '"minicircle": "HA_5"' in saved_data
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
    assert b"LAB 2026-12-25 10h11m12s.jpg" in export.data
    assert export.data.count(b"\r\n") == 11
