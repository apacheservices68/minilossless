# Author: Banh Vinh (@apacheservices68)
import os
import sys

import pytest
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    # Qt offscreen on Windows does not find the system fonts by itself
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ["WINDIR"], "Fonts"))

# Tests build videos with bare "ffmpeg": add the bundled FFmpeg (if any) to PATH
get_ffmpeg_path()


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])
