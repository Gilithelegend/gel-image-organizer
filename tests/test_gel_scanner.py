from pathlib import Path

from gel_scanner import scan_gel_folder
from PIL import Image


SAMPLE_DATA = Path(__file__).parent.parent / "sample_data"


# Group each project's matching export files into gels.
def test_scan_groups_files_by_project_and_gel():
    gels, unrecognized = scan_gel_folder(SAMPLE_DATA)

    assert len(gels) == 2
    first_gel = next(gel for gel in gels if gel["project"] == "Project A")
    assert first_gel["id"] == "Project A/AFEK 2026-12-23 15h29m01s"
    assert first_gel["channel"] == "Fluorescein"
    assert len(first_gel["files"]) == 4
    assert first_gel["preview"] == (
        "AFEK 2026-12-23 15h29m01s(Fluorescein).jpg"
    )
    assert first_gel["original_filename"] == (
        "AFEK 2026-12-23 15h29m01s(Fluorescein).jpg"
    )
    assert unrecognized == [
        {"project": "Project A", "filename": "notes.txt"}
    ]


# Keep a gel without a JPEG and detect its saved JSON notes file.
def test_scan_handles_missing_preview_and_saved_notes():
    gels, _ = scan_gel_folder(SAMPLE_DATA)
    second_gel = next(gel for gel in gels if gel["project"] == "Project B")

    assert second_gel["preview"] is None
    assert second_gel["channel"] == ""
    assert second_gel["has_notes"] is True


# Report invalid main-folder paths instead of silently scanning nothing.
def test_scan_rejects_missing_folder(tmp_path):
    missing_folder = tmp_path / "missing"

    try:
        scan_gel_folder(missing_folder)
    except FileNotFoundError as error:
        assert str(missing_folder) in str(error)
    else:
        raise AssertionError("Expected FileNotFoundError")


# Group the app's annotated PNG beside its original scanner files.
def test_scan_groups_annotated_png_with_its_gel(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    (project_folder / "LAB_2026-11-19_16h32m34s.jpg").touch()
    (project_folder / "LAB 2026-11-19 16h32m34s.annotated.png").touch()

    gels, _ = scan_gel_folder(tmp_path)

    assert len(gels) == 1
    assert gels[0]["preview"] == "LAB_2026-11-19_16h32m34s.jpg"
    assert gels[0]["annotated_preview"] == (
        "LAB 2026-11-19 16h32m34s.annotated.png"
    )


# Make a cached small JPEG from a normal TIFF while preserving the original.
def test_scan_makes_cached_preview_from_normal_tiff(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    raw_tiff = project_folder / "LAB_2026-11-19_16h32m34s.raw16.tif"
    raw_tiff.write_bytes(b"raw scanner file")
    tiff_path = project_folder / "LAB_2026-11-19_16h32m34s.tif"
    Image.new("RGB", (1200, 900), "navy").save(tiff_path, format="TIFF")
    original_bytes = tiff_path.read_bytes()

    gels, unrecognized = scan_gel_folder(tmp_path)

    gel = gels[0]
    cached_preview = project_folder / gel["preview"]
    assert gel["original_filename"] == raw_tiff.name
    assert cached_preview.is_file()
    assert cached_preview.parent.name == ".gel-image-organizer-preview-cache"
    assert unrecognized == []
    assert tiff_path.read_bytes() == original_bytes
    with Image.open(cached_preview) as preview:
        assert preview.format == "JPEG"
        assert preview.size == (640, 480)


# Let annotation routes scan TIFF gels without writing image previews.
def test_scan_can_skip_tiff_preview_creation(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    tiff_path = project_folder / "LAB_2026-11-19_16h32m34s.tif"
    Image.new("RGB", (80, 60), "navy").save(tiff_path, format="TIFF")
    original_bytes = tiff_path.read_bytes()

    gels, _ = scan_gel_folder(tmp_path, generate_previews=False)

    assert gels[0]["preview"] is None
    assert not (project_folder / ".gel-image-organizer-preview-cache").exists()
    assert tiff_path.read_bytes() == original_bytes
