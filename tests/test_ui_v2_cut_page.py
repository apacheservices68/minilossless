# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 Cut page runs the v1 BasicCutTab logic on new widgets and the shared player."""
import subprocess

import pytest

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.segments_widget import SegmentsWidget
from app.ui.components.snapshot_widget import SnapshotWidget
from app.ui.components.track_control_widget import TrackControlWidget
from app.ui.components.video_source_widget import VideoSourceWidget
from app.ui_v2.cut_page import CutPageV2
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import needs_ffmpeg, wait_until


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.show()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


@pytest.fixture
def video(tmp_path):
    path = str(tmp_path / "a.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=3",
                    "-f", "lavfi", "-i", "sine=duration=3", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac",
                    "-shortest", path], capture_output=True, check=True)
    return path


def test_the_v1_class_is_put_back_after_the_v2_window_is_built(window):
    assert main_window_module.BasicCutTab is not CutPageV2
    assert type(window.basic_tab) is CutPageV2
    from app.ui.main_window import MainWindow, BasicCutTab
    assert BasicCutTab.__module__ == "app.ui.main_window"


def test_the_cut_page_uses_the_shared_player(window):
    assert window.basic_tab.video_player_widget.engine is window.engine
    assert window.basic_tab.player_view is window.basic_tab.video_player_widget


@pytest.mark.parametrize("v1_class, panel_name", [
    (VideoSourceWidget, "video_source_widget"), (TrackControlWidget, "track_control_widget"),
    (SnapshotWidget, "snapshot_widget"), (SegmentsWidget, "segments_widget")])
def test_each_panel_keeps_the_attributes_of_the_v1_widget(app, window, v1_class, panel_name):
    panel = getattr(window.basic_tab, panel_name)
    assert isinstance(panel, v1_class)
    v1 = v1_class(window.basic_tab) if v1_class is not VideoSourceWidget else VideoSourceWidget(None, compact=True)
    for name, value in vars(v1).items():
        if name.startswith("btn_") or name.startswith("txt_") or name.startswith("cb_") or name.startswith("chk_") \
                or name in ("table_segments", "smart_cut_checkbox", "lbl_video_path"):
            assert hasattr(panel, name), name


def test_advanced_tools_are_collapsed_until_clicked(window):
    from app.ui_v2.widgets import CollapsibleSection
    sections = window.basic_tab.findChildren(CollapsibleSection)
    assert len(sections) == 3 and not any(s.is_expanded() for s in sections)
    assert not window.basic_tab.txt_watermark.isVisible() and not window.basic_tab.btn_merge.isVisible()
    sections[0].header.click()
    assert window.basic_tab.txt_watermark.isVisible()


def test_set_start_and_end_buttons_fill_the_fields(window):
    tab = window.basic_tab
    tab.video_player_widget.btn_set_start.click()
    tab.video_player_widget.btn_set_end.click()
    assert tab.segments_widget.txt_manual_start.text() == "00:00:00.000"
    assert tab.segments_widget.txt_manual_end.text() == "00:00:00.000"


def test_export_mode_merge_enables_cleanup(window):
    widget = window.basic_tab.segments_widget
    assert not widget.chk_cleanup.isEnabled()
    widget.cb_export_mode.setCurrentIndex(1)
    assert widget.chk_cleanup.isEnabled()


def test_busy_button_shows_text_and_comes_back(window):
    tab = window.basic_tab
    tab.set_busy(tab.btn_merge, True, "🔗")
    assert not tab.btn_merge.isEnabled() and tab.btn_merge.text() == "Working..."
    tab.restore_job_buttons()
    assert tab.btn_merge.isEnabled() and tab.btn_merge.text().startswith("Merge Videos")


@needs_ffmpeg
def test_opening_a_video_loads_the_shared_player_and_tracks(window, video):
    window.set_active_video(video)
    player = window.engine.player
    wait_until(lambda: player.duration() > 0)
    assert window.basic_tab.video_source_widget.lbl_video_path.text().startswith("a.mp4")
    assert window.basic_tab.track_control_widget.btn_tracks_status.text() == "Tracks 2/2"
    assert window.lazy_players.loaded[window.basic_tab] == video


@needs_ffmpeg
def test_add_update_delete_segment_through_the_v2_widgets(window, video):
    window.set_active_video(video)
    widget = window.basic_tab.segments_widget
    widget.txt_manual_start.setText("00:00:01")
    widget.txt_manual_end.setText("00:00:02")
    widget.btn_add_seg.click()
    assert widget.table_segments.rowCount() == 1
    assert window.basic_tab.segments[0]["start"] == 1.0
    widget.table_segments.selectRow(0)
    widget.txt_manual_end.setText("00:00:02.500")
    widget.btn_update_seg.click()
    assert window.basic_tab.segments[0]["end"] == 2.5
    widget.table_segments.selectRow(0)  # the table is rebuilt after an update, so pick the row again
    widget.btn_delete_seg.click()
    assert widget.table_segments.rowCount() == 0


@needs_ffmpeg
def test_keep_audio_toggle_updates_the_tracks(window, video):
    window.set_active_video(video)
    panel = window.basic_tab.track_control_widget
    panel.btn_toggle_audio.click()
    assert panel.is_audio_discarded and panel.btn_toggle_audio.text() == "Discard audio"
    assert panel.btn_tracks_status.text() == "Tracks 1/2"


def test_close_button_resets_the_workspace(window, video, monkeypatch):
    seen = []
    monkeypatch.setattr(window, "reset_workspace", lambda: seen.append(1))  # close_video calls it
    window.basic_tab.video_source_widget.close_requested.emit()
    assert seen == [1]


def test_expanded_tools_do_not_need_a_sideways_scroll_bar(window):
    from app.ui_v2.widgets import CollapsibleSection
    tab = window.basic_tab
    for section in tab.findChildren(CollapsibleSection):
        section.set_expanded(True)
    wait_until(lambda: tab.tools_scroll.widget().isVisible())
    assert tab.tools_scroll.horizontalScrollBar().maximum() == 0
    # the content is no wider than the visible part of the scroll area
    assert tab.tools_scroll.widget().width() <= tab.tools_scroll.viewport().width()


def test_the_file_name_pattern_is_readable(app, window):
    """12222026 It was cut off next to the format box: it has a row of its own (text widths differ between systems)."""
    app.processEvents()
    panel = window.basic_tab.snapshot_widget
    field = panel.txt_snapshot_pattern
    assert field.width() == panel.width() and field.y() >= panel.cb_snapshot_format.geometry().bottom()


@needs_ffmpeg
@pytest.mark.parametrize("choice", ["black", "blurred"])
def test_merging_with_a_frame_from_the_cut_page(app, window, video, tmp_path, monkeypatch, choice):
    """12232026 The choice in the merge list starts the worker that adds the frame."""
    import app.ui_v2.cut_page as cut_page
    from PyQt6.QtWidgets import QDialog
    out = str(tmp_path / "joined.mp4")

    class Chosen:
        framing, output_path = choice, out

        def __init__(self, parent):
            pass

        def exec(self):
            return QDialog.DialogCode.Accepted

        def paths(self):
            return [video, video]
    monkeypatch.setattr(cut_page, "MergeListDialogV2", Chosen)
    page, merged = window.basic_tab, []
    page.videos_merged.disconnect()
    page.videos_merged.connect(lambda sources, path: merged.append((sources, path)))
    page.merge_videos_action()
    assert not page.btn_merge.isEnabled()
    wait_until(lambda: merged and page.btn_merge.isEnabled(), 20)
    assert merged == [([video, video], out)] and isinstance(page.merge_worker, cut_page.FramedMergeWorker)
    assert page.merge_worker.blurred == (choice == "blurred")


@needs_ffmpeg
def test_split_into_equal_parts(window, video, monkeypatch):
    """12232026 One number and one click fill the table; a list made by hand is replaced only after a question."""
    from PyQt6.QtWidgets import QMessageBox
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *args: asked.append(args) or QMessageBox.StandardButton.No)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: asked.append(args))
    page, panel = window.basic_tab, window.basic_tab.segments_widget
    panel.btn_split.click()
    assert len(asked) == 1 and page.segments == []  # no video yet

    window.set_active_video(video)
    wait_until(lambda: window.engine.player.duration() > 0 and page.keyframes)
    panel.spin_split.setValue(5)
    panel.btn_split.click()  # one keyframe only in this clip: exactly equal
    assert panel.table_segments.rowCount() == 5 and len(asked) == 1
    assert page.segments[0]["start"] == 0 and page.segments[1]["start"] == pytest.approx(0.6, abs=0.02)
    assert page.segments[-1]["end"] == pytest.approx(window.engine.player.duration() / 1000)
    panel.spin_split.setValue(3)
    panel.btn_split.click()
    assert len(page.segments) == 3 and len(asked) == 1

    panel.spin_split.setValue(7)  # being typed while the keyframes arrive
    page.on_keyframes_loaded([0.0, 1.2, 1.9])  # read after the split
    assert panel.spin_split.value() == 7
    panel.spin_split.setValue(3)
    assert [s["start"] for s in page.segments] == [0.0, 1.2, 1.9]
    panel.smart_cut_checkbox.setChecked(True)
    panel.btn_split.click()
    assert page.segments[1]["start"] == pytest.approx(1.0, abs=0.02)

    page.segments = [{"start": 0.5, "end": 1.0}]
    page.update_segments_table()
    page.on_keyframes_loaded([0.0, 1.2])
    panel.btn_split.click()
    assert len(asked) == 2 and page.segments == [{"start": 0.5, "end": 1.0}]
