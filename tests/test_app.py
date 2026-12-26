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
