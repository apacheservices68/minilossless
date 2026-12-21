# Author: Banh Vinh (@apacheservices68)
"""12212026 The shared player offers what the v1 tab logic expects from a VideoPlayerWidget."""
import pytest

from app.ui.components.video_player_widget import VideoPlayerWidget
from app.ui_v2.shared_player import SharedPlayerWidget

ATTRIBUTES = ("player", "audio_output", "video_widget", "slider_timeline", "lbl_time", "btn_play_pause", "btn_set_start",
              "btn_set_end", "btn_prev_seg", "btn_next_seg", "btn_help_close", "btn_mute", "slider_volume",
              "timeline_layout", "seek_controller", "volume_controller")


@pytest.fixture
def widget(app):
    widget = SharedPlayerWidget(None)
    yield widget
    widget.reset_player()


def test_has_every_attribute_of_the_v1_player(widget, app):
    v1 = VideoPlayerWidget(None, compact=True)
    for name in ATTRIBUTES:
        assert hasattr(widget, name), name
        assert hasattr(v1, name), name
    v1.reset_player()


def test_mute_and_volume_reach_the_audio_output(widget):
    widget.btn_mute.setChecked(True)
    assert widget.audio_output.isMuted() and widget.btn_mute.text() == "🔇"
    widget.slider_volume.setValue(40)
    assert widget.audio_output.volume() == pytest.approx(0.4)


def test_timeline_replaces_the_slider(widget):
    from app.ui.components.segment_timeline_widget import SegmentTimelineWidget
    timeline = SegmentTimelineWidget()
    widget.use_timeline(timeline)
    assert timeline.parent() is not None and widget.slider_timeline.isHidden()


def test_reset_player_clears_time_label(widget):
    widget.lbl_time.setText("00:00:05.000 / 00:00:10.000")
    widget.reset_player()
    assert widget.lbl_time.text() == "00:00:00.000 / 00:00:00.000"
