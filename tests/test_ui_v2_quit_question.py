# Author: Banh Vinh (@apacheservices68)
"""12272026 Closing the app asks first, whatever job is running, and then stops it."""
import threading

import pytest
from PyQt6.QtCore import QThread

from app.ui.main_window import MainWindow
from app.ui_v2.main_window_v2 import MainWindowV2


class Job(QThread):
    def __init__(self):
        super().__init__()
        self.stop = threading.Event()

    def cancel(self):
        self.stop.set()

    def run(self):
        self.stop.wait(20)


@pytest.mark.parametrize("page,name", [
    ("basic_tab", "smart_worker"), ("basic_tab", "silence_worker"), ("resize_tab", "stabilize_worker"),
    ("subtitle_tab", "transcriber")])
def test_closing_asks_and_then_stops_the_job(app, monkeypatch, page, name):
    window, answers, asked = MainWindowV2(), [False, True], []
    monkeypatch.setattr(window, "confirm_quit", lambda: asked.append(1) or answers.pop(0))
    window.show()
    job = Job()
    setattr(getattr(window, page), name, job)
    job.start()
    try:
        assert not window.close() and job.isRunning()  # "No" keeps the job
        assert window.close() and not job.isRunning()
        assert len(asked) == 2
    finally:
        job.cancel()
        job.wait()
        window.cancel_all_jobs()


@pytest.mark.parametrize("page,name", [
    ("basic_tab", "smart_worker"), ("resize_tab", "stabilize_worker"), ("subtitle_tab", "transcriber")])
def test_closing_the_video_asks_only_while_a_job_runs(app, tmp_path, monkeypatch, page, name):
    window, answers, asked = MainWindowV2(), [False, True], []
    monkeypatch.setattr(window, "confirm_close_video", lambda: asked.append(1) or answers.pop(0))
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"")
    window.selected_video_path = str(video)
    job = Job()
    setattr(getattr(window, page), name, job)
    job.start()
    try:
        window.act_close.trigger()  # Ctrl+W
        assert job.isRunning() and window.selected_video_path
        window.act_close.trigger()
        assert not job.isRunning() and not window.selected_video_path
        window.selected_video_path = str(video)
        window.act_close.trigger()  # nothing runs any more: no question
        assert len(asked) == 2 and not window.selected_video_path
    finally:
        job.cancel()
        job.wait()
        window.close()


def test_a_render_goes_on_when_the_video_is_closed(app, monkeypatch):
    window, asked, job = MainWindowV2(), [], Job()
    monkeypatch.setattr(window, "confirm_close_video", lambda: asked.append(1))
    monkeypatch.setattr(window.render_queue, "worker", job, raising=False)
    job.start()
    try:
        window.close_video()
        assert job.isRunning() and not asked
    finally:
        job.cancel()
        job.wait()
        monkeypatch.undo()
        window.close()


def test_opening_another_video_asks_while_a_job_runs(app, tmp_path, monkeypatch):
    window, answers, asked, loaded = MainWindowV2(), [False, True], [], []
    monkeypatch.setattr(window, "confirm_open_other", lambda: asked.append(1) or answers.pop(0))
    monkeypatch.setattr(window, "_load_video", lambda path, **_options: loaded.append(path))
    window.selected_video_path = "first.mp4"
    job = window.basic_tab.smart_worker = Job()
    job.start()
    try:
        window.set_active_video("second.mp4")
        assert job.isRunning() and not loaded and window.selected_video_path == "first.mp4"
        window.set_active_video("second.mp4")
        assert not job.isRunning() and loaded == ["second.mp4"]
        window.set_active_video("third.mp4")  # nothing runs: no question
        assert len(asked) == 2 and loaded[-1] == "third.mp4"
    finally:
        job.cancel()
        job.wait()
        window.close()


@pytest.mark.parametrize("how", ["quit", "close video", "open another"])
@pytest.mark.parametrize("stay", [True, False])
def test_a_join_that_ends_during_the_question_is_opened_if_the_user_stays(app, monkeypatch, how, stay):
    window, opened, job = MainWindowV2(), [], Job()
    monkeypatch.setattr(MainWindow, "handle_merged_videos", lambda self, sources, output: opened.append(output))

    def answer():
        window.handle_merged_videos(["a.mp4", "b.mp4"], "joined.mp4")
        assert not opened
        return not stay

    for name in ("confirm_quit", "confirm_close_video", "confirm_open_other"):
        monkeypatch.setattr(window, name, answer)
    monkeypatch.setattr(window, "_load_video", lambda path, **_options: None)
    window.basic_tab.merge_worker = job
    window.show()
    job.start()
    try:
        {"quit": window.close, "close video": window.close_video, "open another": lambda: window.set_active_video("c.mp4")}[how]()
        assert opened == (["joined.mp4"] if stay else [])
    finally:
        job.cancel()
        job.wait()
        window.close()
