from pathlib import Path

from app import create_app


SAMPLE_DATA = Path(__file__).parent.parent / "sample_data"


# Create a test client for pages that read the sample project folders.
def make_test_client():
    app = create_app(SAMPLE_DATA)
    app.config["TESTING"] = True
    return app.test_client()


# Show all gels with the newest one first and a message for a missing preview.
def test_gel_list_shows_gels_and_default_sort():
    response = make_test_client().get("/")
    page = response.get_data(as_text=True)

    assert response.status_code == 200
    assert page.index("2026-12-24") < page.index("2026-12-23")
    assert "no preview" in page
    assert "Fluorescein" in page
    assert page.index("<th>Preview</th>") < page.index("<th>Title</th>")
    assert page.index("<th>Title</th>") < page.index("<th>Project</th>")
    assert "(no title)" in page
    normalized_page = " ".join(page.split())
    assert (
        '<a href="/gel/Project%20B/LAB%202026-12-24%2009h10m11s"> '
        "(no title) </a>"
    ) in normalized_page
    assert "<td> Project B </td>" in normalized_page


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


# Load a gel page and save notes without changing its image file.
def test_gel_page_saves_and_loads_notes(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    image_path = project_folder / "LAB 2026-12-25 10h11m12s.jpg"
    image_path.write_bytes(b"sample image bytes")
    app = create_app(tmp_path)
    app.config["TESTING"] = True
    client = app.test_client()
    gel_url = "/gel/Project/LAB%202026-12-25%2010h11m12s"

    response = client.get(gel_url)
    assert response.status_code == 200
    assert b"no preview" not in response.data

    response = client.post(
        gel_url,
        data={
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
        },
    )

    assert response.status_code == 302
    assert image_path.read_bytes() == b"sample image bytes"
    notes_path = project_folder / "LAB 2026-12-25 10h11m12s.json"
    assert notes_path.is_file()
    assert b'"title": "LacI looping, buffer test 1"' in notes_path.read_bytes()
    saved_page = client.get(response.headers["Location"])
    assert saved_page.data.index(b'name="title"') < saved_page.data.index(
        b'name="gel_type"'
    )
    assert b'value="LacI looping, buffer test 1"' in saved_page.data
    assert b"Example notes" in saved_page.data
    list_page = client.get("/")
    normalized_list_page = b" ".join(list_page.data.split())
    assert (
        b'<a href="/gel/Project/LAB%202026-12-25%2010h11m12s"> '
        b"LacI looping, buffer test 1 </a>"
    ) in normalized_list_page
