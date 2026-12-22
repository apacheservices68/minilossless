# Author: Banh Vinh (@apacheservices68)
"""12222026 Several pieces of the video are joined, and noise or a dark piece does not count as a bar."""
from app.services.black_bars_service import parse_box, picture_box


def test_the_last_line_counts_and_a_black_piece_is_no_box():
    text = "[x] crop=640:352:0:4\n[x] t:1.0 limit:0.094 crop=480:360:80:0\n"
    assert parse_box(text) == (80, 0, 480, 360)
    assert parse_box("crop=-624:-352:634:358") is None and parse_box("") is None


def test_the_box_holds_the_picture_of_every_piece():
    dark, bright = (200, 100, 100, 100), (80, 0, 480, 360)
    assert picture_box([dark, None, bright], 640, 360) == (80, 0, 480, 360)


def test_no_bars():
    assert picture_box([(0, 0, 640, 360)], 640, 360) is None
    assert picture_box([(2, 0, 636, 360)], 640, 360) is None
    assert picture_box([None, None], 640, 360) is None
