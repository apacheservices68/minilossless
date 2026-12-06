# Author: Banh Vinh (@apacheservices68)
"""The diagnostics log records a frozen main thread and unhandled exceptions."""
import os
import sys
import threading
import time

import pytest
from PyQt6.QtWidgets import QApplication

from app.core import diagnostics


@pytest.fixture
def diag(app):
    state = {}

    def start(**kwargs):
        state["heartbeat"] = diagnostics.install(fatal_handler=False, **kwargs)
        return state["heartbeat"]

    yield start
    diagnostics.uninstall(state.get("heartbeat"))


def spin(seconds):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)


def read_log():
    with open(diagnostics.log_path(), encoding="utf-8") as f:
        return f.read()


def test_responsive_app_leaves_no_stack(diag):
    diag(hang_seconds=0.6, beat_ms=100)
    spin(1.5)
    log = read_log()
    assert "session start" in log and "Timeout" not in log


def test_frozen_main_thread_is_dumped_with_all_threads(diag):
    diag(hang_seconds=0.5, beat_ms=100)
    helper = threading.Thread(target=time.sleep, args=(2,), name="helper")
    helper.start()
    time.sleep(1.2)  # the "freeze": the event loop does not run
    log = read_log()
    assert "Timeout" in log
    assert "test_frozen_main_thread_is_dumped_with_all_threads" in log  # where the main thread was stuck
    assert log.count("Thread 0x") >= 2  # the helper thread is listed too
    helper.join()


def test_recovers_and_arms_again_after_a_freeze(diag):
    diag(hang_seconds=0.5, beat_ms=100)
    time.sleep(0.9)
    spin(0.3)  # the beat re-arms the timer
    first = read_log().count("Timeout")
    time.sleep(0.9)
    assert read_log().count("Timeout") == first + 1


def test_unhandled_exceptions_are_logged(diag, monkeypatch):
    # pytest turns an unhandled thread exception into a failure, and the hook chains to the previous one
    monkeypatch.setattr(threading, "excepthook", lambda args: None)
    monkeypatch.setattr(sys, "excepthook", lambda *args: None)
    diag(hang_seconds=30, beat_ms=100)
    try:
        raise ValueError("boom from main")
    except ValueError:
        sys.excepthook(*sys.exc_info())

    def fail():
        raise RuntimeError("boom from thread")

    worker = threading.Thread(target=fail, name="worker-x")
    worker.start()
    worker.join()
    log = read_log()
    assert "boom from main" in log and "boom from thread" in log and "worker-x" in log


def test_big_log_is_rotated(diag, isolated_user_cache):
    path = os.path.join(isolated_user_cache, diagnostics.LOG_FILE_NAME)
    with open(path, "w") as f:
        f.write("x" * (diagnostics.MAX_LOG_BYTES + 10))
    diag(hang_seconds=30, beat_ms=100)
    assert os.path.exists(path + ".1") and os.path.getsize(path) < 2000


def test_uninstall_restores_the_exception_hooks(app):
    before = (sys.excepthook, threading.excepthook)
    heartbeat = diagnostics.install(fatal_handler=False, hang_seconds=30)
    assert sys.excepthook is not before[0]
    diagnostics.uninstall(heartbeat)
    assert (sys.excepthook, threading.excepthook) == before
