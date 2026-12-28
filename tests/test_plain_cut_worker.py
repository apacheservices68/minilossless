# Author: Banh Vinh (@apacheservices68)
"""12272026 Cutting without Smart Cut runs in the background, can be cancelled and leaves no temporary files."""
import os
import threading

import pytest

from app.services import ffmpeg_service, plain_cut_worker
from app.services.plain_cut_worker import PlainCutWorker
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg
SEGMENTS = [{"start": 0.0, "end": 1.0}, {"start": 2.0, "end": 3.0}]


@pytest.fixture
def clip(tmp_path):
    return make_keyframe_video(tmp_path / "clip.mp4")


def run(clip, tmp_path, **options):
    worker = PlainCutWorker(clip, SEGMENTS, options, str(tmp_path / "joined.mp4"))
    finished, errors = [], []
    worker.finished_signal.connect(finished.append)
    worker.error_signal.connect(errors.append)
    worker.run()
    return worker, finished, errors


def test_separate_files(app, clip, tmp_path):
    _worker, finished, errors = run(clip, tmp_path, export_mode="separate")
    assert finished and not errors
    assert sorted(os.listdir(tmp_path)) == [
        "clip.mp4", "clip_1_00-00-00.000_00-00-01.000.mp4", "clip_2_00-00-02.000_00-00-03.000.mp4"]


@pytest.mark.parametrize("cleanup", [True, False])
def test_joined_file(app, clip, tmp_path, cleanup):
    worker, finished, errors = run(clip, tmp_path, export_mode="merge", do_cleanup=cleanup)
    assert finished and not errors
    kept = [] if cleanup else ["temp_clip_0.mp4", "temp_clip_1.mp4"]
    assert sorted(os.listdir(tmp_path)) == ["clip.mp4", "joined.mp4", *kept]
    assert worker.output_files == [str(tmp_path / "joined.mp4")]
    length = float(ffmpeg_service.get_video_info(worker.output_files[0])["format"]["duration"])
    assert 2.0 <= length <= 2.25  # a copied cut ends up to two frames (0.1 s each) late, as it always did


def test_an_error_leaves_nothing_behind(app, clip, tmp_path, monkeypatch):
    def fail(*_args, **_kwargs):
        raise RuntimeError("full disk")

    monkeypatch.setattr(plain_cut_worker.ffmpeg_service, "merge_videos", fail)
    _worker, finished, errors = run(clip, tmp_path, export_mode="merge")
    assert "full disk" in errors[0] and not finished
    assert os.listdir(tmp_path) == ["clip.mp4"]


def test_cancel_leaves_nothing_and_shows_no_error(app, clip, tmp_path, monkeypatch):
    real, workers = ffmpeg_service.cut_video, []

    def cut(*args, **kwargs):
        real(*args, **kwargs)
        workers[0].cancel()

    monkeypatch.setattr(plain_cut_worker.ffmpeg_service, "cut_video", cut)
    worker = PlainCutWorker(clip, SEGMENTS, {"export_mode": "separate"}, "")
    workers.append(worker)
    said = []
    worker.finished_signal.connect(said.append)
    worker.error_signal.connect(said.append)
    worker.run()
    assert not said and os.listdir(tmp_path) == ["clip.mp4"]


@pytest.mark.parametrize("mode", ["separate", "merge"])
def test_the_window_is_free_while_the_page_cuts(app, clip, tmp_path, monkeypatch, mode):
    from app.ui_v2.main_window_v2 import MainWindowV2

    threads, go_on, real = [], threading.Event(), ffmpeg_service.cut_video

    def cut(*args, **kwargs):
        threads.append(threading.current_thread())
        go_on.wait(10)
        return real(*args, **kwargs)

    window = MainWindowV2()
    window.set_active_video(clip)
    page = window.basic_tab
    monkeypatch.setattr(plain_cut_worker.ffmpeg_service, "cut_video", cut)
    page.segments = [dict(segment) for segment in SEGMENTS]
    combo = page.segments_widget.cb_export_mode
    combo.setCurrentIndex(combo.findData(mode))
    page.segments_widget.smart_cut_checkbox.setChecked(False)
    try:
        page.export_segments_action()
        wait_until(lambda: threads)
        assert threads[0] is not threading.main_thread()
        assert window.running_jobs() == [page.smart_worker]  # so closing the app asks first
        assert not page.segments_widget.btn_export.isEnabled()
        page.export_segments_action()
        assert window.running_jobs() == [page.smart_worker]
        page.smart_worker.cancel()
        go_on.set()
        wait_until(lambda: page.segments_widget.btn_export.isEnabled())
        assert not [f for f in os.listdir(tmp_path) if f != "clip.mp4" and not f.endswith(".json")]
    finally:
        go_on.set()
        window.cancel_all_jobs()
        window.close_video()
        window.close()
