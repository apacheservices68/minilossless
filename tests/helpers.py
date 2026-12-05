"""Phần dùng chung giữa các file test."""
import os
import shutil
import subprocess
import time

import pytest
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path

needs_ffmpeg = pytest.mark.skipif(
    not (os.path.isfile(get_ffmpeg_path()) or shutil.which(get_ffmpeg_path())),
    reason="không có FFmpeg",
)


def make_keyframe_video(path):
    """Video 3 giây, 10 fps, keyframe mỗi giây."""
    subprocess.run(
        [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=3",
         "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "10", "-sc_threshold", "0", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


def wait_until(condition, timeout=10):
    """Chạy event loop của Qt đến khi condition() đúng."""
    end = time.time() + timeout
    while not condition() and time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert condition()
