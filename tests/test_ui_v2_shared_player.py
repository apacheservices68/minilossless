# Author: Banh Vinh (@apacheservices68)
"""12212026 One engine for the window; each page's view offers what the v1 tab logic expects from a VideoPlayerWidget."""
import pytest
from PyQt6.QtWidgets import QWidget

from app.ui.components.video_player_widget import VideoPlayerWidget
from app.ui_v2.shared_player import PlayerEngine, PlayerViewV2

ATTRIBUTES = ("player", "audio_output", "video_widget", "slider_timeline", "lbl_time", "btn_play_pause", "btn_set_start",
              "btn_set_end", "btn_prev_seg", "btn_next_seg", "btn_help_close", "btn_mute", "slider_volume",
              "timeline_layout", "seek_controller", "volume_controller")


@pytest.fixture
def engine(app):
    host = QWidget()
    engine = PlayerEngine(host)
    engine.host = host
    yield engine
    engine.player.setSource(engine.player.source().__class__())


@pytest.fixture
def view(engine):
    return PlayerViewV2(engine)


def test_has_every_attribute_of_the_v1_player(view, app):
    v1 = VideoPlayerWidget(None, compact=True)
    for name in ATTRIBUTES:
        assert hasattr(view, name), name
        assert hasattr(v1, name), name
    v1.reset_player()


def test_two_views_share_one_player(engine):
    a, b = PlayerViewV2(engine), PlayerViewV2(engine)
    assert a.player is b.player is engine.player
    assert a.audio_output is b.audio_output
    assert a.btn_play_pause is not b.btn_play_pause  # each page has its own controls


def test_the_video_widget_moves_to_the_page_that_claims_it(engine):
    a, b = PlayerViewV2(engine), PlayerViewV2(engine)
    a.claim()
    assert engine.video_widget.parentWidget() is a
    b.claim()
    assert engine.video_widget.parentWidget() is b
    assert a.viewer_layout.indexOf(engine.video_widget) < 0


def test_claim_brings_volume_and_mute_up_to_date(engine):
    a, b = PlayerViewV2(engine), PlayerViewV2(engine)
    a.claim()
    a.slider_volume.setValue(40)
    a.btn_mute.setChecked(True)
    b.claim()
    assert b.slider_volume.value() == 40 and b.btn_mute.isChecked() and b.btn_mute.text() == "🔇"
    assert engine.audio_output.volume() == pytest.approx(0.4)  # claiming did not change it


def test_engine_load_skips_the_same_video(engine, monkeypatch):
    calls = []
    monkeypatch.setattr("app.ui_v2.shared_player.show_first_frame", lambda player: None)
    monkeypatch.setattr(type(engine.player), "setSource", lambda self, url: calls.append(url.toLocalFile()))
    assert engine.load("/tmp/a.mp4") is True
    assert engine.load("/tmp/a.mp4") is False
    assert calls == ["/tmp/a.mp4"]
    engine.forget()
    assert engine.load("/tmp/a.mp4") is True and len(calls) == 2


def test_timeline_replaces_the_slider(view):
    from app.ui.components.segment_timeline_widget import SegmentTimelineWidget
    timeline = SegmentTimelineWidget()
    view.use_timeline(timeline)
    assert timeline.parent() is not None and view.slider_timeline.isHidden()


def test_reset_player_clears_time_label_and_forgets_the_video(view, engine):
    engine.loaded_path = "/tmp/a.mp4"
    view.lbl_time.setText("00:00:05.000 / 00:00:10.000")
    view.reset_player()
    assert view.lbl_time.text() == "00:00:00.000 / 00:00:00.000" and engine.loaded_path == ""
