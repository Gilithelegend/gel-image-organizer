from pathlib import Path
import unicodedata

from gel_scanner import scan_gel_folder
from gel_annotations import load_annotation
from gel_settings import load_settings
from PIL import Image


SAMPLE_DATA = Path(__file__).parent.parent / "sample_data"


# Group realistic scanner filenames while keeping test placeholders temporary.
def test_scan_groups_files_by_project_and_gel(tmp_path):
    project_folder = tmp_path / "Project A"
    project_folder.mkdir()
    filenames = [
        "AFEK 2026-12-23 15h29m01s(Fluorescein).jpg",
        "AFEK 2026-12-23 15h29m01s(Fluorescein).tif",
        "AFEK 2026-12-23 15h29m01s(Fluorescein).raw16.tif",
        "AFEK 2026-12-23 15h29m01s.scn",
        "notes.txt",
    ]
    for filename in filenames:
        (project_folder / filename).write_text("temporary test placeholder")

    gels, unrecognized = scan_gel_folder(tmp_path)

    assert len(gels) == 1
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


# Display NFC names while keeping the decomposed source path usable.
def test_scan_normalizes_split_unicode_filename(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    filename = "LAB_2026-12-24_09h10m11sSYBR A\u0302® Gold.jpg"
    image_path = project_folder / filename
    Image.new("RGB", (80, 60), "navy").save(image_path, format="JPEG")
    unrecognized_name = "notes A\u0302.txt"
    (project_folder / unrecognized_name).touch()

    gels, unrecognized = scan_gel_folder(tmp_path)
    gel = gels[0]

    normalized_filename = unicodedata.normalize("NFC", filename)
    assert gel["channel"] == "SYBR Gold"
    assert gel["original_filename"] == normalized_filename
    assert gel["files"] == [normalized_filename]
    assert gel["preview"] == normalized_filename
    assert gel["preview_path"] == image_path
    assert unrecognized == [
        {
            "project": "Project",
            "filename": unicodedata.normalize("NFC", unrecognized_name),
        }
    ]


# Keep a gel without a JPEG and detect its saved JSON notes file.
def test_scan_handles_missing_preview_and_saved_notes(tmp_path):
    project_folder = tmp_path / "Project B"
    project_folder.mkdir()
    (project_folder / "LAB_2026-12-24_09h10m11s.scn").write_text("test file")
    (project_folder / "LAB 2026-12-24 09h10m11s.json").write_text("{}")

    gels, _ = scan_gel_folder(tmp_path)
    second_gel = next(gel for gel in gels if gel["project"] == "Project B")

    assert second_gel["preview"] is None
    assert second_gel["channel"] == ""
    assert second_gel["has_notes"] is True


# Verify that the repository demo has pictures and a complete annotated gel.
def test_sample_data_has_a_complete_picture_demo():
    gels, unrecognized = scan_gel_folder(SAMPLE_DATA)
    projects = {path.name for path in SAMPLE_DATA.iterdir() if path.is_dir()}
    assert projects == {"Project A", "Project B"}
    assert unrecognized == []
    assert all(
        (SAMPLE_DATA / project / "gel_settings.json").is_file()
        for project in projects
    )
    assert len(gels) == 3
    for gel in gels:
        assert gel["preview"]
        with Image.open(gel["project_path"] / gel["preview"]) as preview:
            assert preview.format == "JPEG"

    demo_gel = next(
        gel
        for gel in gels
        if gel["id"] == "Project A/AFEK 2026-12-23 15h29m01s"
    )
    settings = load_settings(demo_gel["project_path"] / "gel_settings.json")
    annotation = load_annotation(demo_gel["notes_path"], settings)
    assert annotation["gel"]["details"] == "S1 time course demo"
    assert len(annotation["lanes"]) == 10
    assert all(lane.get("lane_role") for lane in annotation["lanes"])
    assert len(annotation["bands"]) == 2
    assert annotation["tags"] == ["demo", "time-course"]
    assert demo_gel["annotated_preview"]
    with Image.open(
        demo_gel["project_path"] / demo_gel["annotated_preview"]
    ) as annotated:
        assert annotated.format == "PNG"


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


# Use regular PNG as a preview, but not raw16 or annotated PNG exports.
def test_scan_uses_png_preview_and_excludes_other_png_types(tmp_path):
    project_folder = tmp_path / "Project"
    project_folder.mkdir()
    image_path = project_folder / "LAB_2026-11-19_16h32m34s.png"
    Image.new("RGB", (80, 60), "navy").save(image_path, format="PNG")
    (project_folder / "LAB_2026-11-19_16h32m34s.raw16.png").write_bytes(
        b"raw scanner file"
    )
    annotated_path = (
        project_folder / "LAB_2026-11-19_16h32m34s.annotated.png"
    )
    Image.new("RGB", (80, 60), "white").save(annotated_path, format="PNG")

    gels, unrecognized = scan_gel_folder(tmp_path)

    gel = gels[0]
    assert gel["preview"] == image_path.name
    assert gel["preview_path"] == image_path
    assert gel["original_filename"] == image_path.name
    assert gel["annotated_preview"] == annotated_path.name
    assert gel["annotated_preview_path"] == annotated_path
    assert len(gel["files"]) == 3
    assert unrecognized == []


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
