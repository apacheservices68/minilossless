# Author: Banh Vinh (@apacheservices68)
"""Helpers shared between test files."""
import os
import shutil
import subprocess
import time

import pytest
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import stabilize_service

needs_ffmpeg = pytest.mark.skipif(
    not (os.path.isfile(get_ffmpeg_path()) or shutil.which(get_ffmpeg_path())),
    reason="không có FFmpeg",
)

needs_vidstab = pytest.mark.skipif(not stabilize_service.available(), reason="the FFmpeg for macOS has no vidstab")


def make_keyframe_video(path):
    """3-second video, 10 fps, one keyframe per second."""
    subprocess.run(
        [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=3",
         "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "10", "-sc_threshold", "0", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


def wait_until(condition, timeout=10):
    """Run the Qt event loop until condition() is true."""
    end = time.time() + timeout
    while not condition() and time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert condition()
