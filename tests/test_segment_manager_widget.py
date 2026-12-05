# Author: Banh Vinh (@apacheservices68)
from app.ui.components.audio.segment_manager_widget import SegmentManagerWidget


def test_prev_next_without_segments_returns_empty_pair(app):
    widget = SegmentManagerWidget()
    assert widget.select_prev_segment() == (None, None)
    assert widget.select_next_segment() == (None, None)
