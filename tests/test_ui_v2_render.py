# Author: Banh Vinh (@apacheservices68)
"""12262026 Project > Render: the edits of all pages, the options and the queue, up to the finished file."""
import os

import pytest
from PyQt6.QtCore import QEvent, Qt

from app.services import ffmpeg_service, render_worker
from app.services.export_options import H265, ExportOptions
from app.services.subtitle_service import SubtitleLine
from app.ui_v2 import render_edits, render_window
from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.render_queue import CANCELLED, DONE, FAILED, WAITING
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setattr(render_worker, "check_cuda_support", lambda: False)
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    window.set_active_video(make_keyframe_video(tmp_path / "clip.mp4"))
    wait_until(lambda: window.engine.player.duration() > 0 and window.crop_tab.picture_size() == (128, 72))
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def edit_everything(window):
    right = window.resize_tab.right_layout
    right.rotate_block.rotate_options_dropdown.setCurrentIndex(right.rotate_block.rotate_options_dropdown.findData("Rotate 90°"))
    right.resize_block.keep_aspect_ratio_checkbox.setChecked(False)
    right.resize_block.width_spinbox.setValue(256)
    right.resize_block.height_spinbox.setValue(144)
    right.speed_block.rb_up.setChecked(True)
    right.speed_block.video_slider.setValue(right.speed_block.video_slider.maximum())
    window.crop_tab.show_box(8, 4, 100, 60)
    page = window.advance_tab
    page.text_editor_widget.txt_overlay_text.setText("Mark")
    page.add_new_text_overlay()
    window.keyframe_tab.add_text_layer()
    window.subtitle_tab.right_layout.source_block.set_lines([SubtitleLine(0, 2, "Hello")])
    window.audio_tab.volume.spin.setValue(3)
    window.basic_tab.segments = [{"start": 0.0, "end": 1.0}, {"start": 2.0, "end": 3.0}]


def opened(window):
    window.act_render.trigger()
    return window.render_window


def rows(dialog):
    items = [dialog.lst_edits.item(i) for i in range(dialog.lst_edits.count())]
    return {item.data(Qt.ItemDataRole.UserRole): item for item in items}


def video(path):
    return next(s for s in ffmpeg_service.get_video_info(path)["streams"] if s["codec_type"] == "video")


def test_macos_does_not_paint_its_grey_bar_behind_the_tabs(window):
    assert not window.tabs.tabBar().drawBase()


def test_an_untouched_video_has_nothing_to_render(window):
    dialog = opened(window)
    assert dialog.isVisible() and not dialog.isModal()
    assert dialog.ticked() == set()
    speed = rows(dialog)["speed"]  # the tool stands at x1.5 from the start
    assert speed.flags() & Qt.ItemFlag.ItemIsEnabled and speed.checkState() == Qt.CheckState.Unchecked
    dialog.render_to_file()
    assert not window.render_queue.jobs and dialog.lbl_message.text()
    # another format alone is a job
    dialog.cb_codec.setCurrentIndex(dialog.cb_codec.findData(H265))
    dialog.render_to_file()
    wait_until(lambda: window.render_queue.jobs[0].is_over)
    assert window.render_queue.jobs[0].state == DONE, window.render_queue.jobs[0].message
    assert video(window.render_queue.jobs[0].plan.output)["codec_name"] == "hevc"


def test_all_edits_end_in_one_file(window, tmp_path):
    edit_everything(window)
    source = window.selected_video_path
    dialog = opened(window)
    assert dialog.ticked() == {"rotate", "resize", "crop", "watermark", "keyframes", "subtitle", "sound", "speed"}
    dialog.rb_segments.setChecked(True)
    speed = window.resize_tab.right_layout.speed_block.video_speed()
    dialog.refresh_summary()
    assert "120 x 200" in dialog.lbl_summary.text() and not dialog.lbl_message.text()
    dialog.render_to_file()
    job = window.render_queue.jobs[0]
    # Editing goes on while it renders: the job has its own copy
    window.advance_tab.overlay_items.clear()
    window.keyframe_tab.layers.clear()
    wait_until(lambda: job.is_over, 30)
    assert job.state == DONE, job.message
    result = video(job.plan.output)
    assert (result["width"], result["height"]) == (120, 200)
    assert abs(float(result["duration"]) - 2 / speed) < 0.12
    assert window.selected_video_path == source  # the project stays open
    assert dialog.tree.topLevelItemCount() == 1 and dialog.btn_play.isEnabled()
    dialog.refresh()
    assert dialog.output_path() != job.plan.output  # the next render does not replace this one


def test_an_edit_can_be_left_out_and_stays_out(window):
    edit_everything(window)
    dialog = opened(window)
    for key in ("rotate", "resize", "speed", "subtitle"):
        rows(dialog)[key].setCheckState(Qt.CheckState.Unchecked)
    window.crop_tab.show_box(8, 4, 60, 40)
    dialog.event(QEvent(QEvent.Type.WindowActivate))  # back from the main window
    assert dialog.ticked() == {"crop", "watermark", "keyframes", "sound"}
    plan = dialog.make_plan()
    assert plan.geometry.output == (60, 40) and plan.subtitles is None and plan.speed is None and not plan.segments


def test_the_presets(window):
    dialog = opened(window)
    for row in range(4):
        dialog.lst_format.setCurrentRow(row)
        assert dialog.lst_format.currentRow() == row
    dialog.cb_height.setCurrentIndex(dialog.cb_height.count() - 1)
    dialog.cb_quality.setCurrentIndex(dialog.cb_quality.findData("high"))
    assert dialog.lst_format.currentRow() == 4
    assert dialog.options() == ExportOptions("high", dialog.cb_codec.currentData(), dialog.cb_height.currentData())


def test_what_cannot_start_says_why(window, tmp_path, monkeypatch):
    edit_everything(window)
    dialog = opened(window)
    for text in (window.selected_video_path, str(tmp_path / "none" / "out.mp4"), str(tmp_path), ""):
        dialog.txt_output.setText(text)
        dialog.lbl_message.clear()
        if text == str(tmp_path):
            os.mkdir(tmp_path / "x.mp4")
            dialog.txt_output.setText(str(tmp_path / "x.mp4"))
        dialog.render_to_file()
        assert dialog.lbl_message.text() and not window.render_queue.jobs
    # an existing file: asked first
    kept = tmp_path / "kept.mp4"
    kept.write_bytes(b"kept")
    questions = []
    monkeypatch.setattr(window, "ask_yes_no", lambda *args: questions.append(args) or False)
    dialog.txt_output.setText(str(kept))
    dialog.render_to_file()
    assert questions and not window.render_queue.jobs and kept.read_bytes() == b"kept"


def test_the_queue_runs_one_at_a_time_and_can_be_stopped(window, monkeypatch, tmp_path):
    monkeypatch.setattr(window, "ask_yes_no", lambda *_args: True)
    edit_everything(window)
    dialog = opened(window)
    queue = window.render_queue
    names = [str(tmp_path / f"{i}.mp4") for i in range(4)]
    for name in names:
        dialog.txt_output.setText(name)
        dialog.render_to_file()
    dialog.txt_output.setText(names[3])
    dialog.render_to_file()
    assert len(queue.jobs) == 4  # two jobs never write one file
    assert [job.state for job in queue.jobs[1:]] == [WAITING] * 3
    dialog.tree.setCurrentItem(dialog.tree.topLevelItem(2))
    dialog.abort_job()
    assert queue.jobs[2].state == CANCELLED
    dialog.tree.setCurrentItem(dialog.tree.topLevelItem(0))
    dialog.abort_job()  # the one that runs
    queue.jobs[3].plan.source = str(tmp_path / "gone.mp4")
    wait_until(lambda: all(job.is_over for job in queue.jobs), 30)
    assert [job.state for job in queue.jobs] == [CANCELLED, DONE, CANCELLED, FAILED]
    assert [os.path.exists(name) for name in names] == [False, True, False, False]
    assert queue.jobs[3].message
    dialog.btn_clean.click()
    assert not queue.jobs and dialog.tree.topLevelItemCount() == 0
    assert not [name for name in os.listdir(tmp_path) if "rendering" in name]


def test_a_watermark_outside_the_crop_is_told(window):
    window.crop_tab.show_box(0, 0, 40, 30)
    page = window.advance_tab
    page.text_editor_widget.txt_overlay_text.setText("Mark")
    page.add_new_text_overlay()
    dialog = opened(window)
    dialog.refresh_summary()
    assert not dialog.lbl_message.text()
    page.overlay_items[0].setPos(5000, 5000)
    assert render_edits.left_outside(window, dialog.make_plan()) == 1
    dialog.refresh_summary()
    assert dialog.lbl_message.text()


def test_the_parameters_and_the_actions_after(window, monkeypatch):
    window.crop_tab.show_box(0, 0, 40, 30)
    dialog = opened(window)
    dialog.chk_more.setChecked(True)
    dialog.refresh_summary()
    assert "crop=w=40:h=30" in dialog.txt_command.toPlainText()
    paths = []
    monkeypatch.setattr(render_window, "open_path", paths.append)
    dialog.chk_play.setChecked(True)
    dialog.chk_folder.setChecked(True)
    dialog.render_to_file()
    job = window.render_queue.jobs[0]
    wait_until(lambda: job.is_over)
    assert paths == [job.plan.output, os.path.dirname(job.plan.output)]
    window.close_video()
    dialog.refresh()
    assert not dialog.btn_render.isEnabled() and dialog.lst_edits.count() == 0


def test_closing_the_window_stops_the_queue(window, monkeypatch, tmp_path):
    monkeypatch.setattr(window, "confirm_quit", lambda: True)
    edit_everything(window)
    dialog = opened(window)
    for name in "ab":
        dialog.txt_output.setText(str(tmp_path / f"{name}.mp4"))
        dialog.render_to_file()
    window.close()
    wait_until(lambda: window.render_queue.worker is None)
    assert [job.state for job in window.render_queue.jobs] == [CANCELLED, WAITING]
    assert not os.path.exists(tmp_path / "a.mp4") and not os.path.exists(tmp_path / "b.mp4")
