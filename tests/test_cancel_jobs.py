# Author: Banh Vinh (@apacheservices68)
"""Closing the app or the video while FFmpeg is working must stop it cleanly."""
import os
import subprocess
import sys

import pytest
from app.ui.components.safe_media_player import SafeMediaPlayer
from PyQt6.QtWidgets import QApplication

from app.core import user_cache
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.process_control import Job, JobCancelled
from app.ui.main_window import MainWindow
from tests.helpers import needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg


def make_video(path, size, rate, seconds):
    subprocess.run(
        [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc=size={size}:rate={rate}:duration={seconds}",
         "-f", "lavfi", "-i", f"sine=duration={seconds}", "-pix_fmt", "yuv420p", "-c:v", "libx264",
         "-preset", "ultrafast", "-g", "100000", "-c:a", "aac", "-shortest", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


@pytest.fixture(scope="module")
def sources(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sources")
    return {
        # 12052026 Long enough that every re-encode is still running when it gets cancelled
        "video": make_video(folder / "big.mp4", "1920x1080", 25, 40),
        # 12052026 The audio export copies the picture, so it needs a long soundtrack instead
        "audio": make_video(folder / "long.mp4", "64x64", 1, 900),
    }


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(SafeMediaPlayer, "setSource", lambda player, url: None)
    window = MainWindow()
    yield window
    window.cancel_all_jobs()
    window.reset_workspace()


def open_copy(window, tmp_path, source):
    clip = tmp_path / "clip.mp4"
    os.link(source, clip)
    window.set_active_video(str(clip))
    return str(clip)


def start_smartcut(window, mode="merge"):
    tab = window.basic_tab
    tab.segments = [{"start": 0.5, "end": 20.0}, {"start": 20.5, "end": 39.0}]
    tab.segments_widget.smart_cut_checkbox.setChecked(True)
    tab.segments_widget.cb_export_mode.setCurrentIndex(tab.segments_widget.cb_export_mode.findData(mode))
    tab.export_segments_action()


def start_watermark(window):
    window.basic_tab.txt_watermark.setText("hello")
    window.basic_tab.watermark_video_action()


def start_audio(window):
    window.audio_tab.segment_manager.set_all_segments([{"start": 1.0, "end": 2.0}])
    window.audio_tab.start_export()


def start_subtitle(window):
    from app.services.subtitle_service import SubtitleLine
    window.subtitle_tab.right_layout.source_block.set_lines([SubtitleLine(0, 30, "hello")])
    window.subtitle_tab.on_apply()


def start_keyframe(window):
    from app.services import keyframe_service as kf
    layer = kf.new_text_layer(0, 10, 10, {"text": "hello"})
    kf.set_keyframe(layer, 20, {"x": 500})
    window.keyframe_tab.set_state({"layers": kf.to_data([layer])})
    window.keyframe_tab.on_apply()


JOBS = {
    "keyframe": start_keyframe,
    "subtitle": start_subtitle,
    "smartcut merge": start_smartcut,
    "smartcut separate": lambda w: start_smartcut(w, "separate"),
    "watermark": start_watermark,
    "crop": lambda w: w.crop_tab.start_crop_process(),
    "rotate": lambda w: w.resize_tab.on_apply_rotate("Rotate 90°"),
    "resize": lambda w: w.resize_tab.on_apply_resize(),
    "audio": start_audio,
    "speed": lambda w: w.resize_tab.on_apply_speed(),
    "periodic cut": lambda w: w.resize_tab.on_apply_cut(),
    "ai": lambda w: w.advance_tab.start_ai_processing(),
}


def start_and_wait_for_ffmpeg(window, name):
    JOBS[name](window)
    [worker] = window.running_jobs()
    wait_until(lambda: any(p.poll() is None and "-i" in p.args for p in worker.job._processes), timeout=30)
    return worker


# 12062026 rotate and resize share UtilWorker and Job with crop, and so do both smartcut modes
@pytest.mark.parametrize("name", [name for name in JOBS if name not in ("rotate", "resize", "smartcut separate")])
def test_closing_the_app_stops_the_job(window, sources, tmp_path, monkeypatch, name):
    clip = open_copy(window, tmp_path, sources["audio" if name == "audio" else "video"])
    monkeypatch.setattr(window, "confirm_quit", lambda: True)
    window.show()
    before = sorted(os.listdir(tmp_path))
    worker = start_and_wait_for_ffmpeg(window, name)

    assert window.close()

    assert not worker.isRunning()
    assert all(p.poll() is not None for p in worker.job._processes)
    QApplication.processEvents()
    # 12052026 No half-written output and no temp files; a project JSON may be auto-saved
    left = [f for f in sorted(os.listdir(tmp_path)) if not f.endswith(".json")]
    assert left == before
    assert window.selected_video_path == clip


@pytest.mark.parametrize("name", ["smartcut merge", "audio"])
def test_closing_the_video_stops_the_job(window, sources, tmp_path, name):
    open_copy(window, tmp_path, sources["audio" if name == "audio" else "video"])
    worker = start_and_wait_for_ffmpeg(window, name)

    window.close_video()
    QApplication.processEvents()

    assert not worker.isRunning()
    assert all(p.poll() is not None for p in worker.job._processes)
    assert [f for f in sorted(os.listdir(tmp_path)) if not f.endswith(".json")] == ["clip.mp4"]
    for button in (window.basic_tab.segments_widget.btn_export, window.basic_tab.btn_watermark,
                   window.audio_tab.mute_controls.export_button):
        assert button.isEnabled() and button.text() != "⏳"


@pytest.mark.parametrize("name,button", [
    ("smartcut merge", lambda w: w.basic_tab.segments_widget.btn_export),
    ("watermark", lambda w: w.basic_tab.btn_watermark),
    ("audio", lambda w: w.audio_tab.mute_controls.export_button),
])
def test_job_cannot_be_started_twice(window, sources, tmp_path, name, button):
    open_copy(window, tmp_path, sources["audio" if name == "audio" else "video"])
    worker = start_and_wait_for_ffmpeg(window, name)

    # 12272026 The audio button may show its percentage already
    assert not button(window).isEnabled() and button(window).text().startswith(("⏳", "60%"))
    JOBS[name](window)

    assert window.running_jobs() == [worker]


def test_declining_to_quit_keeps_working_and_keeps_the_result(window, sources, tmp_path, monkeypatch):
    user_cache.save_delete_choice(False, False)
    open_copy(window, tmp_path, sources["video"])
    window.show()
    window.crop_tab.start_crop_process()
    worker = window.crop_tab.crop_worker

    def decline():
        # 12052026 The job finishes while the question is still open
        worker.wait()
        for _ in range(5):
            QApplication.processEvents()
        assert window.selected_video_path.endswith("clip.mp4")
        return False

    monkeypatch.setattr(window, "confirm_quit", decline)
    assert not window.close()
    assert window.isVisible()
    assert window.selected_video_path.endswith("clip_cropped.mp4")


@pytest.mark.parametrize("keep_temp", [False, True])
def test_smartcut_merge_leaves_only_expected_files(window, tmp_path, keep_temp):
    user_cache.save_delete_choice(False, False)
    clip = make_video(tmp_path / "clip.mp4", "320x240", 10, 3)
    window.set_active_video(clip)
    tab = window.basic_tab
    tab.segments = [{"start": 0.0, "end": 1.0}, {"start": 1.5, "end": 2.5}]
    tab.segments_widget.smart_cut_checkbox.setChecked(True)
    tab.segments_widget.cb_export_mode.setCurrentIndex(tab.segments_widget.cb_export_mode.findData("merge"))
    tab.segments_widget.chk_cleanup.setChecked(not keep_temp)
    tab.export_segments_action()
    wait_until(lambda: window.selected_video_path.endswith("_smartcut_merged.mp4"), timeout=20)

    names = os.listdir(tmp_path)
    assert "clip_smartcut_merged.mp4" in names
    assert not [n for n in names if n.startswith(".smartcut_tmp_")]
    assert len([n for n in names if n.startswith("tmp_seg_")]) == (2 if keep_temp else 0)


def test_cancelled_job_keeps_files_it_did_not_touch(tmp_path):
    old, new = tmp_path / "old.mp4", tmp_path / "new.mp4"
    old.write_bytes(b"previous result")
    job = Job()
    with job.running(str(old), str(new)):
        new.write_bytes(b"half")
        job.cancel()
        with pytest.raises(JobCancelled):
            subprocess.run([get_ffmpeg_path(), "-version"], capture_output=True)
    assert old.read_bytes() == b"previous result"
    assert not new.exists()


def test_closing_during_smartcut_exits_without_abort(tmp_path, sources):
    """The reported crash: 'QThread: Destroyed while thread is still running'."""
    clip = tmp_path / "clip.mp4"
    os.link(sources["video"], clip)
    script = f"""
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
app = QApplication([])
from app.ui.main_window import MainWindow
from tests.test_cancel_jobs import start_smartcut
window = MainWindow()
window.confirm_quit = lambda: True
window.show()
window.set_active_video({str(clip)!r})
start_smartcut(window)
QTimer.singleShot(1500, window.close)
app.exec()
del window
print("CLOSED")
"""
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=os.getcwd(),
               XDG_CACHE_HOME=str(tmp_path / "cache"))
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", env=env, timeout=40)
    assert result.returncode == 0, result.stderr[-2000:]
    assert "CLOSED" in result.stdout
    assert "Destroyed while thread" not in result.stderr


def test_partial_output_is_removed_once_a_lock_is_released(tmp_path, monkeypatch):
    from app.core import process_control
    path = tmp_path / "partial.mp4"
    path.write_bytes(b"x")
    real_remove, calls = os.remove, []

    def remove(target):
        calls.append(target)
        if len(calls) < 3:
            raise PermissionError(32, "being used by another process")
        real_remove(target)

    monkeypatch.setattr(process_control.os, "remove", remove)
    monkeypatch.setattr(process_control.time, "sleep", lambda seconds: None)

    process_control._remove_with_retry(str(path))

    assert len(calls) == 3 and not path.exists()
