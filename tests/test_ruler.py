# Author: Banh Vinh (@apacheservices68)
"""Crop rulers: round steps, no overlapping labels, and the full video size always shown at the end."""
import pytest
from PyQt6.QtCore import Qt

from app.ui.components.crop import ruler_widget as rw


def measure(text):
    return 7 * len(text)


@pytest.mark.parametrize("max_value,length,expected", [
    (1920, 1400, 100),   # wide video: a label every ~70 px
    (1080, 430, 200),    # narrow preview of a portrait video
    (640, 650, 100),
    (4000, 1000, 500),
])
def test_nice_step_is_round_and_not_too_dense(max_value, length, expected):
    assert rw.nice_step(max_value, length, 70) == expected
    assert rw.nice_step(max_value, length, 70) * length / max_value >= 70


@pytest.mark.parametrize("max_value,length", [(1920, 1400), (1080, 430), (1280, 300), (3840, 900), (7, 500), (50, 40)])
def test_labels_end_with_the_video_size_and_never_overlap(max_value, length):
    labels = rw.layout_labels(max_value, length, measure, length, 70)
    assert labels[-1][0] == max_value and labels[-1][2]  # the size, flagged as the end label
    assert sum(1 for _, _, is_end in labels if is_end) == 1
    previous_end = -rw.LABEL_GAP
    for value, start, _ in labels:
        assert start >= 0 and start + measure(str(value)) <= length + 0.01  # inside the ruler
        assert start >= previous_end + rw.LABEL_GAP - 0.01
        previous_end = start + measure(str(value))


def test_label_close_to_the_end_is_dropped_for_the_size():
    # 1900 would touch 1920, so only the size stays at the end
    values = [value for value, _, _ in rw.layout_labels(1920, 1400, measure, 1400, 20)]
    assert values[-1] == 1920 and 1900 not in values


def test_minor_ticks_are_skipped_when_too_close():
    assert rw.minor_step(100, 1400, 1920) == 20
    assert rw.minor_step(200, 1400, 1920) == 50
    assert rw.minor_step(1, 100, 1920) == 0  # nothing to subdivide


@pytest.mark.parametrize("orientation", [Qt.Orientation.Horizontal, Qt.Orientation.Vertical])
def test_ruler_paints_and_highlights_the_crop_range(app, orientation):
    ruler = rw.RulerWidget(orientation)
    ruler.resize(600, 600)
    ruler.set_max_value(1080)
    plain = ruler.grab().toImage()
    ruler.set_range(100, 500)
    assert ruler.range == (100, 500)
    assert ruler.grab().toImage() != plain  # the band is drawn
    ruler.set_range(300, 300)
    assert ruler.range is None  # an empty box highlights nothing
