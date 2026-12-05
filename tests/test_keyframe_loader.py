import os
import shutil
import subprocess
import time

import pytest
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.keyframes_helper import get_video_keyframes, parse_keyframes
from app.services.keyframe_worker import KeyframeLoader

needs_ffmpeg = pytest.mark.skipif(
    not (os.path.isfile(get_ffmpeg_path()) or shutil.which(get_ffmpeg_path())),
    reason="không có FFmpeg",
)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make_video(path):
    """3 giây, 10 fps, keyframe mỗi giây."""
    subprocess.run(
        [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=3",
         "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "10", "-sc_threshold", "0", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


def wait_until(condition, timeout=10):
    end = time.time() + timeout
    while not condition() and time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert condition()


def test_parse_keyframes_relative_to_file_start():
    output = ('{"packets": [{"pts_time": "3.4", "flags": "K__"}, {"pts_time": "2.4", "flags": "__"},'
              ' {"pts_time": "1.4", "flags": "K__"}], "format": {"start_time": "1.4"}}')
    assert parse_keyframes(output) == [1.4, 3.4]
    assert parse_keyframes(output, from_file_start=True) == pytest.approx([0.0, 2.0])


@needs_ffmpeg
@pytest.mark.parametrize("name", ["clip.mp4", "clip.ts"])  # .ts có start_time khác 0
def test_loader_returns_keyframes_from_file_start(app, tmp_path, name):
    path = make_video(tmp_path / name)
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

    loader.load(make_video(tmp_path / "clip.mp4"))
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

    window.set_active_video(make_video(tmp_path / "clip.mp4"))
    wait_until(lambda: len(timeline.keyframes) == 3 and timeline.duration_ms > 0)

    window.close_video()
    assert timeline.keyframes == []
    assert window.basic_tab.keyframe_loader.worker is None
    window.close()
