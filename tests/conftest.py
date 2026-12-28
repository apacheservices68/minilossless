# Author: Banh Vinh (@apacheservices68)
import ctypes
import faulthandler
import os
import sys

import pytest
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.safe_gc import MainThreadGC

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    # Qt offscreen on Windows does not find the system fonts by itself
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ["WINDIR"], "Fonts"))

# Tests build videos with bare "ffmpeg": add the bundled FFmpeg (if any) to PATH
get_ffmpeg_path()


# 12052026 Hard limit per test: a deadlocked Qt call cannot be interrupted, so the run is aborted
TEST_TIMEOUT_SECONDS = 60
_real_stderr = 2


def pytest_configure(config):
    # 12052026 pytest captures fd 2 during tests: keep a copy of the real one for the traceback
    global _real_stderr
    _real_stderr = os.dup(2)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    faulthandler.dump_traceback_later(TEST_TIMEOUT_SECONDS, exit=True, file=_real_stderr)
    try:
        yield
    finally:
        faulthandler.cancel_dump_traceback_later()


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    # 12232026 Never destroyed: PyQt sometimes crashes in that step, after the last test, on an object already gone
    ctypes.pythonapi.Py_IncRef(ctypes.py_object(application))
    application.collector = MainThreadGC(application)  # 12272026 as in main.py
    return application


@pytest.fixture(autouse=True)
def isolated_user_cache(tmp_path_factory, monkeypatch):
    """12052026 Tests must never read or delete the real remembered choice."""
    folder = str(tmp_path_factory.mktemp("user_cache"))
    monkeypatch.setattr("app.core.user_cache.cache_dir", lambda: folder)
    return folder


@pytest.fixture(autouse=True)
def no_model_download(monkeypatch):
    """12102026 Tests must never download the real speech model."""
    monkeypatch.setattr("app.services.model_download_service.BASE_URL", "http://127.0.0.1:9")


@pytest.fixture(autouse=True)
def no_update_check(monkeypatch):
    """12222026 Tests must never ask the real releases page."""
    monkeypatch.setattr("app.services.update_service.LATEST_URL", "http://127.0.0.1:9")


@pytest.fixture(autouse=True)
def default_export_options():
    """12222026 The options of the v2 window are one choice for the process: a test must not leave them changed."""
    yield
    from app.services import export_options
    export_options.use(export_options.DEFAULT)


@pytest.fixture(autouse=True)
def english_ui():
    """12052026 A test that switches language must not leak into the next one."""
    yield
    from app.core import i18n
    i18n.set_language(i18n.DEFAULT_LANGUAGE)
