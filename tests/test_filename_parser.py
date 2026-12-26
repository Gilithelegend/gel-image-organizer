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
