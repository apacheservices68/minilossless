# Author: Banh Vinh (@apacheservices68)
"""After a tab finishes processing, the output replaces the current video."""
import os
import subprocess

import pytest
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtWidgets import QApplication, QDialog

from app.core import user_cache
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import original_file_service
from app.ui.components.delete_original_dialog import DeleteOriginalDialog
from app.ui.main_window import MainWindow
from tests.helpers import needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg


@pytest.fixture
def trashed(monkeypatch):
    paths = []

    def move(path):
        os.remove(path)
        paths.append(path)
        return True

    monkeypatch.setattr(original_file_service, "move_to_trash", move)
    return paths


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "clip.mp4"
    subprocess.run(
        [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10:duration=2",
         "-f", "lavfi", "-i", "sine=duration=2", "-pix_fmt", "yuv420p", "-c:v", "libx264",
         "-g", "10", "-c:a", "aac", "-shortest", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


@pytest.fixture
def window(app, monkeypatch):
    # 12052026 Playback is not under test, and Qt can deadlock when real players are reset quickly
    monkeypatch.setattr(QMediaPlayer, "setSource", lambda player, url: None)
    window = MainWindow()
    yield window
    window.reset_workspace()
    window.close()


def answer_with(monkeypatch, button, delete_data=False, remember=False):
    """Answer the popup instead of blocking on it; return the list of popups shown."""
    shown = []

    def fake_exec(dialog):
        shown.append(dialog)
        dialog.chk_delete_data.setChecked(delete_data)
        dialog.chk_remember.setChecked(remember)
        if button:
            getattr(dialog, button).click()
        else:
            dialog.reject()
        return dialog.result()

    monkeypatch.setattr(DeleteOriginalDialog, "exec", fake_exec)
    return shown


def sibling(clip, suffix):
    return os.path.splitext(clip)[0] + suffix


def start_crop(window):
    window.crop_tab.start_crop_process()


def start_rotate(window):
    window.resize_tab.on_apply_rotate("Rotate 90°")


def start_resize(window):
    window.resize_tab.on_apply_resize()


def start_audio(window):
    window.audio_tab.segment_manager.set_all_segments([{"start": 0.2, "end": 0.8}])
    window.audio_tab.start_export()


def start_ai(window):
    window.advance_tab.start_ai_processing()


def start_watermark(window):
    window.basic_tab.txt_watermark.setText("hello")
    window.basic_tab.watermark_video_action()


def start_export(window, smart, mode="merge", segments=((0.0, 1.0),)):
    window.basic_tab.segments = [{"start": start, "end": end} for start, end in segments]
    window.basic_tab.segments_widget.smart_cut_checkbox.setChecked(smart)
    combo = window.basic_tab.segments_widget.cb_export_mode
    combo.setCurrentIndex(combo.findData(mode))
    window.basic_tab.export_segments_action()


JOBS = {
    "crop": (start_crop, "_cropped.mp4"),
    "rotate": (start_rotate, "_rotated.mp4"),
    "resize": (start_resize, "_resized.mp4"),
    "audio": (start_audio, "_smart_mute.mp4"),
    "ai": (start_ai, "_watermark_output.mp4"),
    "watermark": (start_watermark, "_watermark_output.mp4"),
    "export": (lambda w: start_export(w, False), "_merged.mp4"),
    "smartcut": (lambda w: start_export(w, True), "_smartcut_merged.mp4"),
}


@pytest.mark.parametrize("job", list(JOBS))
def test_output_replaces_video(window, clip, trashed, monkeypatch, job):
    start, suffix = JOBS[job]
    shown = answer_with(monkeypatch, "btn_delete")
    window.set_active_video(clip)
    expected = sibling(clip, suffix)

    start(window)
    wait_until(lambda: window.selected_video_path == expected, timeout=60)

    assert len(shown) == 1
    assert trashed == [clip]
    for tab_widget in (window.basic_tab, window.advance_tab, window.audio_tab, window.crop_tab):
        assert tab_widget.video_source_widget.get_video_path() == expected
    assert window.resize_tab.current_video_path == expected
    assert window.basic_tab.segments == []
    assert window.audio_tab.segment_manager.get_all_segments() == []


@pytest.mark.parametrize("smart", [False, True])
@pytest.mark.parametrize("segments", [((0.0, 1.0),), ((0.0, 1.0), (1.0, 2.0))])
def test_separate_cuts_keep_current_video(window, clip, trashed, monkeypatch, smart, segments):
    user_cache.save_delete_choice(True, True)
    shown = answer_with(monkeypatch, "btn_delete")
    handled = []
    monkeypatch.setattr(window, "handle_processed_video", lambda *args: handled.append(args))
    window.set_active_video(clip)

    start_export(window, smart, mode="separate", segments=segments)
    if smart:
        wait_until(lambda: "SmartCut segments" in window.log_output.toPlainText(), timeout=30)
    QApplication.processEvents()

    assert window.selected_video_path == clip
    assert os.path.exists(clip) and trashed == [] and shown == [] and handled == []


@pytest.mark.parametrize("button", ["btn_keep", None])
def test_original_is_kept(window, clip, trashed, monkeypatch, button):
    answer_with(monkeypatch, button, delete_data=True, remember=button is None)
    window.set_active_video(clip)
    output = sibling(clip, "_copy.mp4")
    with open(clip, "rb") as src, open(output, "wb") as dst:
        dst.write(src.read())

    window.handle_processed_video(clip, [output])

    assert window.selected_video_path == output
    assert os.path.exists(clip) and trashed == []
    assert user_cache.load_delete_choice() is None


def test_remembered_choice_skips_popup_until_cache_is_cleared(window, clip, trashed, monkeypatch):
    shown = answer_with(monkeypatch, "btn_delete", delete_data=True, remember=True)
    data_path = original_file_service.project_data_path(clip)
    window.set_active_video(clip)
    window.save_project_state()
    first, second = sibling(clip, "_a.mp4"), sibling(clip, "_b.mp4")
    for path in (first, second):
        with open(clip, "rb") as src, open(path, "wb") as dst:
            dst.write(src.read())

    window.handle_processed_video(clip, [first])
    assert trashed == [clip, data_path]
    assert user_cache.load_delete_choice() == (True, True)

    window.handle_processed_video(first, [second])
    assert len(shown) == 1
    assert not os.path.exists(first)

    window.btn_clear_cache.click()
    assert user_cache.load_delete_choice() is None


@pytest.mark.parametrize("case", ["several outputs", "missing output", "other video open", "job running"])
def test_current_video_stays(window, clip, trashed, monkeypatch, case):
    user_cache.save_delete_choice(True, True)
    window.set_active_video(clip)
    outputs = [sibling(clip, "_a.mp4"), sibling(clip, "_b.mp4")]
    for path in outputs:
        with open(path, "wb") as f:
            f.write(b"x")
    source = clip
    if case == "missing output":
        outputs = [sibling(clip, "_none.mp4")]
    elif case != "several outputs":
        outputs = outputs[:1]
    if case == "other video open":
        source = outputs[0] + ".old"
    if case == "job running":
        monkeypatch.setattr(window, "has_running_jobs", lambda: True)

    window.handle_processed_video(source, outputs)

    assert window.selected_video_path == clip
    assert os.path.exists(clip) and trashed == []


def test_merge_result_is_loaded_without_popup(window, clip, trashed, monkeypatch):
    shown = answer_with(monkeypatch, "btn_delete")
    output = sibling(clip, "_merged.mp4")
    with open(clip, "rb") as src, open(output, "wb") as dst:
        dst.write(src.read())

    window.handle_processed_video("", [output])

    assert window.selected_video_path == output
    assert shown == [] and trashed == []


def test_dialog_defaults_to_keeping(app):
    dialog = DeleteOriginalDialog("/a/in.mp4", "/a/out.mp4")
    assert dialog.btn_keep.isDefault() and not dialog.btn_delete.autoDefault()
    dialog.chk_delete_data.setChecked(True)
    dialog.btn_keep.click()
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert not dialog.delete_original and not dialog.delete_data
