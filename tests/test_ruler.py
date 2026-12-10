# Author: Banh Vinh (@apacheservices68)
"""Crop rulers: round steps, no overlapping labels, and the full video size always shown at the end."""
import pytest
from PyQt6.QtCore import Qt

from app.ui.components.crop import ruler_widget as rw


def measure(text):
    return 7 * len(text)


def test_steps_and_minor_ticks():
    # a wide video, a narrow preview of a portrait video, and two more
    for max_value, length, expected in ((1920, 1400, 100), (1080, 430, 200), (640, 650, 100), (4000, 1000, 500)):
        assert rw.nice_step(max_value, length, 70) == expected
        assert expected * length / max_value >= 70
    assert rw.minor_step(100, 1400, 1920) == 20
    assert rw.minor_step(200, 1400, 1920) == 50
    assert rw.minor_step(1, 100, 1920) == 0  # nothing to subdivide


def test_labels_end_with_the_video_size_and_never_overlap():
    for max_value, length in ((1920, 1400), (1080, 430), (1280, 300), (7, 500), (50, 40)):
        labels = rw.layout_labels(max_value, length, measure, length, 70)
        assert labels[-1][0] == max_value and labels[-1][2]  # the size, flagged as the end label
        assert sum(1 for _, _, is_end in labels if is_end) == 1
        previous_end = -rw.LABEL_GAP
        for value, start, _ in labels:
            assert start >= 0 and start + measure(str(value)) <= length + 0.01  # inside the ruler
            assert start >= previous_end + rw.LABEL_GAP - 0.01
            previous_end = start + measure(str(value))
    # 1900 would touch 1920, so only the size stays at the end
    values = [value for value, _, _ in rw.layout_labels(1920, 1400, measure, 1400, 20)]
    assert values[-1] == 1920 and 1900 not in values


def test_ruler_paints_and_highlights_the_crop_range(app):
    for orientation in (Qt.Orientation.Horizontal, Qt.Orientation.Vertical):
        _check_ruler(orientation)


def _check_ruler(orientation):
    ruler = rw.RulerWidget(orientation)
    ruler.resize(600, 600)
    ruler.set_max_value(1080)
    plain = ruler.grab().toImage()
    ruler.set_range(100, 500)
    assert ruler.range == (100, 500)
    assert ruler.grab().toImage() != plain  # the band is drawn
    ruler.set_range(300, 300)
    assert ruler.range is None  # an empty box highlights nothing
