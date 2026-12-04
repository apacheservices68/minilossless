import os

import pytest
from PyQt6.QtWidgets import QApplication

from app.ui.components.audio.segment_manager_widget import SegmentManagerWidget


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def test_prev_next_without_segments_returns_empty_pair(app):
    widget = SegmentManagerWidget()
    assert widget.select_prev_segment() == (None, None)
    assert widget.select_next_segment() == (None, None)
