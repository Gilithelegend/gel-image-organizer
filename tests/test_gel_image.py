from gel_image import make_lane_label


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
