import pytest

from filename_parser import parse_filename


# Parse a filename with a channel and a standard JPEG ending.
def test_parse_filename_with_channel():
    assert parse_filename(
        "AFEK 2026-12-23 15h29m01s(Fluorescein).jpg"
    ) == {
        "account": "AFEK",
        "date": "2026-12-23",
        "time": "15h29m01s",
        "channel": "Fluorescein",
        "ending": ".jpg",
    }


# Accept underscores between the name parts and before the channel.
def test_parse_filename_with_underscores():
    assert parse_filename(
        "LAB_2026-12-23_15h29m01s_(Green).raw16.tif"
    ) == {
        "account": "LAB",
        "date": "2026-12-23",
        "time": "15h29m01s",
        "channel": "Green",
        "ending": ".raw16.tif",
    }


# Parse an SCN filename, which does not have a channel.
def test_parse_scn_filename_without_channel():
    assert parse_filename("LAB_2026-12-23_15h29m01s.scn") == {
        "account": "LAB",
        "date": "2026-12-23",
        "time": "15h29m01s",
        "channel": "",
        "ending": ".scn",
    }


# Return None for a filename that does not follow the export pattern.
def test_parse_unrecognized_filename():
    assert parse_filename("notes from the experiment.txt") is None


# Read one scanner channel name and normalize separators inside it.
@pytest.mark.parametrize(
    ("filename", "expected_channel"),
    [
        ("AFEK 2026-11-19 16h32m34s(Fluorescein).tif", "Fluorescein"),
        ("AFEK_2026-12-22_14h00m58sFluorescein.jpg", "Fluorescein"),
        ("AFEK_2026-11-23_16h21m57sEthidium_Bromide.jpg", "Ethidium Bromide"),
        ("AFEK_2026-11-24_16h36m35sSYBR___Gold.jpg", "SYBR Gold"),
        ("AFEK_2026-11-24_16h36m35sSYBR® Gold.jpg", "SYBR Gold"),
        ("AFEK_2026-11-24_16h36m35sSYBRÂ®_Gold.jpg", "SYBR Gold"),
        ("AFEK_2026-11-24_16h36m35sSYBR A\u0302® Gold.jpg", "SYBR Gold"),
    ],
)
def test_parse_scanner_channel_names(filename, expected_channel):
    parts = parse_filename(filename)

    assert parts is not None
    assert parts["channel"] == expected_channel


# Keep scanner raw TIFF and SCN exports recognized without a channel.
def test_parse_raw16_and_scn_scanner_files():
    assert parse_filename("AFEK_2026-11-19_16h32m34s.raw16.tif")["ending"] == (
        ".raw16.tif"
    )
    assert parse_filename("AFEK_2026-11-19_16h32m34s.scn")["channel"] == ""


# Recognize regular PNG previews separately from raw16 and annotated PNGs.
def test_parse_png_scanner_files():
    assert parse_filename("LAB_2026-11-19_16h32m34s.png")["ending"] == ".png"
    assert parse_filename("LAB_2026-11-19_16h32m34s.raw16.png")["ending"] == (
        ".raw16.png"
    )
    assert parse_filename(
        "LAB_2026-11-19_16h32m34s.annotated.png"
    )["ending"] == ".annotated.png"
