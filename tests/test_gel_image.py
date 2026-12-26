from unittest.mock import patch

from PIL import Image

from gel_image import create_annotated_image, make_lane_label


# Draw the display name and original scanner filename together in the footer.
def test_annotated_image_footer_includes_original_filename(tmp_path):
    cache_folder = tmp_path / ".gel-image-organizer-preview-cache"
    cache_folder.mkdir()
    source_path = cache_folder / "scan.tif.preview.jpg"
    Image.new("RGB", (80, 60), "white").save(source_path, format="JPEG")

    with patch(
        "gel_image.ImageDraw.ImageDraw.text", autospec=True
    ) as draw_text:
        create_annotated_image(
            source_path,
            tmp_path / "gel.annotated.png",
            {
                "gel": {"first_lane_position": 8, "last_lane_position": 92},
                "lanes": [],
            },
            "Gel display name",
            "scan.tif",
        )

    assert any(
        call.args[2] == "Gel display name | scan.tif"
        for call in draw_text.call_args_list
    )


# Create annotated output from a valid PNG preview.
def test_annotated_image_accepts_png_preview(tmp_path):
    source_path = tmp_path / "scan.png"
    output_path = tmp_path / "gel.annotated.png"
    Image.new("RGB", (80, 60), "navy").save(source_path, format="PNG")

    create_annotated_image(
        source_path,
        output_path,
        {
            "gel": {"first_lane_position": 8, "last_lane_position": 92},
            "lanes": [],
        },
        "Gel display name",
        "scan.png",
    )

    with Image.open(output_path) as annotated:
        assert annotated.format == "PNG"
        assert annotated.width >= 80


# Describe a sample lane using its minicircle, enzyme, dilution, and time.
def test_make_sample_lane_label():
    assert make_lane_label(
        {
            "lane_role": "sample",
            "minicircle": "HA_5",
            "enzyme": "S1",
            "s1_dilution": "1:10",
            "time_min": 1,
        },
        1,
    ) == "HA_5 S1 1:10 1 min"


# Use the selected role instead of sample details for control lanes.
def test_make_control_lane_label():
    assert make_lane_label({"lane_role": "water control"}, 3) == "water control"


# Mark fluorescein-labeled samples after their minicircle name.
def test_make_fluorescein_lane_label():
    assert make_lane_label(
        {
            "lane_role": "sample",
            "minicircle": "HA_5",
            "minicircle_label": "fluorescein-labeled",
            "enzyme": "S1",
        },
        1,
    ) == "HA_5 (F) S1"


# Draw a band tick in the right margin without drawing across the gel.
def test_annotated_image_draws_band_tick_in_right_margin(tmp_path):
    cache_folder = tmp_path / ".gel-image-organizer-preview-cache"
    cache_folder.mkdir()
    source_path = cache_folder / "scan.preview.jpg"
    Image.new("RGB", (80, 60), "navy").save(source_path, format="JPEG")
    output_path = tmp_path / "gel.annotated.png"

    create_annotated_image(
        source_path,
        output_path,
        {
            "gel": {"first_lane_position": 8, "last_lane_position": 92},
            "lanes": [],
            "bands": [{"name": "stuck in well", "position": 50, "lanes": [1]}],
        },
        "Gel display name",
        "scan.jpg",
    )

    with Image.open(output_path) as annotated:
        strip_height = annotated.height - 60
        band_y = strip_height + 30
        assert annotated.width > 80
        assert annotated.getpixel((86, band_y)) == (0, 0, 0)
        gel_pixel = annotated.getpixel((40, band_y))
        assert gel_pixel[2] > 100 and gel_pixel[0] < 20
        assert annotated.getpixel((annotated.width - 1, band_y)) == (255, 255, 255)
