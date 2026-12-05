import os
import shutil
import subprocess
import time

import pytest
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.audio.audio_processing_tab import AudioProcessingTab


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def tab(app):
    widget = AudioProcessingTab()
    widget.reset_ui()
    yield widget
    widget.close()


def add(tab, start, end):
    tab.segment_manager.txt_manual_start.setText(start)
    tab.segment_manager.txt_manual_end.setText(end)
    tab.segment_manager.add_segment()


def test_default_fields_show_no_pending_mark(tab):
    assert tab.segment_timeline.pending_marks() == (None, None)


def test_marking_add_update_delete_keep_timeline_in_sync(tab):
    manager, timeline = tab.segment_manager, tab.segment_timeline

    manager.set_start_time(1500)
    assert timeline.pending_marks() == (1.5, None)
    manager.set_end_time(2500)
    assert timeline.pending_marks() == (1.5, 2.5)

    manager.add_segment()
    assert timeline.segments == [(1.5, 2.5)]
    assert timeline.selected_index == 0
    assert timeline.pending_marks() == (None, None)

    manager.txt_manual_start.setText("00:00:01.000")
    manager.txt_manual_end.setText("00:00:03.000")
    manager.update_selected_segment()
    assert timeline.segments == [(1.0, 3.0)]
    assert timeline.pending_marks() == (None, None)

    manager.table_segments.selectRow(0)
    manager.delete_selected_segment()
    assert timeline.segments == []
    assert timeline.pending_marks() == (None, None)


def test_timeline_click_and_resize_update_table(tab):
    manager, timeline = tab.segment_manager, tab.segment_timeline
    add(tab, "00:00:01.000", "00:00:02.000")
    add(tab, "00:00:03.000", "00:00:04.000")
    saves = []
    tab.auto_save_needed.connect(lambda: saves.append(True))

    timeline.segment_clicked.emit(0)
    assert manager.selected_segment_index == 0
    assert timeline.selected_index == 0

    timeline.segment_resized.emit(1, 2.5, 4.0)
    assert manager.get_all_segments() == [{"start": 1.0, "end": 2.0}, {"start": 2.5, "end": 4.0}]
    assert manager.table_segments.item(1, 3).text() == "00:00:01.500"
    assert manager.txt_manual_start.text() == "00:00:02.500"
    assert timeline.segments[1] == (2.5, 4.0)
    assert (manager.selected_segment_index, timeline.selected_index) == (1, 1)
    assert timeline.pending_marks() == (None, None)
    assert saves


def test_loaded_state_and_reset_refresh_timeline(tab):
    tab.set_state({"segments": [{"start": 1.0, "end": 2.0}]})
    assert tab.segment_timeline.segments == [(1.0, 2.0)]
    tab.reset_ui()
    assert tab.segment_timeline.segments == []
    assert tab.segment_timeline.pending_marks() == (None, None)


@pytest.mark.skipif(
    not (os.path.isfile(get_ffmpeg_path()) or shutil.which(get_ffmpeg_path())),
    reason="không có FFmpeg",
)
def test_audio_timeline_shares_keyframes_and_clears_on_close(app, tmp_path):
    from app.ui.main_window import MainWindow
    path = tmp_path / "clip.mp4"
    subprocess.run(
        [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=3",
         "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "10", "-sc_threshold", "0", str(path)],
        capture_output=True, check=True,
    )
    window = MainWindow()
    timeline = window.audio_tab.segment_timeline
    window.set_active_video(str(path))
    end = time.time() + 10
    while not (len(timeline.keyframes) == 3 and timeline.duration_ms > 0) and time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert len(timeline.keyframes) == 3 and timeline.duration_ms > 0

    window.close_video()
    assert timeline.keyframes == []
    assert (timeline.duration_ms, window.basic_tab.segment_timeline.duration_ms) == (0, 0)

    # Mở lại đúng video đó (cùng độ dài) thì timeline phải có lại
    for _ in range(2):
        window.set_active_video(str(path))
        end = time.time() + 10
        while timeline.duration_ms <= 0 and time.time() < end:
            QApplication.processEvents()
            time.sleep(0.01)
        assert timeline.duration_ms == window.basic_tab.segment_timeline.duration_ms == 3000
    window.close()
