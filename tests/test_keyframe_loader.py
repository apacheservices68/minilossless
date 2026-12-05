# Author: Banh Vinh (@apacheservices68)
import pytest
from PyQt6.QtWidgets import QApplication

from app.core.keyframes_helper import get_video_keyframes, parse_keyframes
from app.services.keyframe_worker import KeyframeLoader
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until

def test_parse_keyframes_relative_to_file_start():
    output = ('{"packets": [{"pts_time": "3.4", "flags": "K__"}, {"pts_time": "2.4", "flags": "__"},'
              ' {"pts_time": "1.4", "flags": "K__"}], "format": {"start_time": "1.4"}}')
    assert parse_keyframes(output) == [1.4, 3.4]
    assert parse_keyframes(output, from_file_start=True) == pytest.approx([0.0, 2.0])


@needs_ffmpeg
@pytest.mark.parametrize("name", ["clip.mp4", "clip.ts"])  # .ts has a non-zero start_time
def test_loader_returns_keyframes_from_file_start(app, tmp_path, name):
    path = make_keyframe_video(tmp_path / name)
    results = []
    loader = KeyframeLoader()
    loader.loaded.connect(results.append)

    loader.load(path)
    wait_until(lambda: results)

    assert results[0] == pytest.approx([0.0, 1.0, 2.0], abs=0.11)
    assert len(get_video_keyframes(path)) == 3
    loader.stop()


@needs_ffmpeg
def test_stop_discards_running_load(app, tmp_path):
    results = []
    loader = KeyframeLoader()
    loader.loaded.connect(results.append)

    loader.load(make_keyframe_video(tmp_path / "clip.mp4"))
    loader.stop()
    for _ in range(20):
        QApplication.processEvents()

    assert results == []
    assert loader.worker is None


@needs_ffmpeg
def test_basic_tab_shows_keyframes_and_clears_them_on_close(app, tmp_path):
    from app.ui.main_window import MainWindow
    window = MainWindow()
    timeline = window.basic_tab.segment_timeline

    window.set_active_video(make_keyframe_video(tmp_path / "clip.mp4"))
    wait_until(lambda: len(timeline.keyframes) == 3 and timeline.duration_ms > 0)

    window.close_video()
    assert timeline.keyframes == []
    assert window.basic_tab.keyframe_loader.worker is None
    window.close()
