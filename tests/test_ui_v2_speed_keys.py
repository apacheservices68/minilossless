# Author: Banh Vinh (@apacheservices68)
"""12222026 ] and [ change the playback speed on every v2 page; I and O set the start and the end of a segment."""
import subprocess

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import needs_ffmpeg, wait_until

FASTER, SLOWER = Qt.Key.Key_BracketRight, Qt.Key.Key_BracketLeft


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    window.activateWindow()
    app.processEvents()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def press(window, key, times=1):
    target = window.page_buttons[window.tabs.currentIndex()]
    target.setFocus()
    for _count in range(times):
        QTest.keyClick(target, key)


def test_the_speed_moves_by_a_tenth_between_its_limits(window):
    engine = window.engine
    press(window, FASTER, 3)
    assert engine.speed == 1.3
    press(window, SLOWER, 20)
    assert engine.speed == 0.2
    press(window, FASTER, 120)
    assert engine.speed == 10.0


def test_the_speed_is_shown_on_every_page_and_a_click_resets_it(window):
    from app.ui_v2.viewer_tools import SpeedButton
    press(window, FASTER, 5)
    for index in range(window.tabs.count()):
        window.tabs.setCurrentIndex(index)
        shown = [b for b in window.tabs.currentWidget().findChildren(SpeedButton) if b.isVisible()]
        assert [b.text() for b in shown] == ["1.5x"], index
    shown[0].click()
    assert window.engine.speed == 1.0 and shown[0].text() == "1.0x"


def test_i_and_o_set_the_marks_and_the_brackets_no_longer_do(window):
    for page, fields in ((0, window.basic_tab.segments_widget), (2, window.audio_tab.segment_manager)):
        window.tabs.setCurrentIndex(page)
        fields.txt_manual_start.clear()
        fields.txt_manual_end.clear()
        press(window, SLOWER)
        press(window, FASTER)
        assert fields.txt_manual_start.text() == fields.txt_manual_end.text() == ""
        press(window, Qt.Key.Key_I)
        press(window, Qt.Key.Key_O)
        assert fields.txt_manual_start.text() == fields.txt_manual_end.text() == "00:00:00.000"
    window.tabs.setCurrentIndex(3)
    press(window, Qt.Key.Key_I)  # a page without segments: nothing happens


def test_a_text_field_gets_the_characters(window):
    field = window.basic_tab.snapshot_widget.txt_snapshot_pattern
    field.clear()
    field.setFocus()
    QTest.keyClicks(field, "[io]")
    assert field.text() == "[io]" and window.engine.speed == 1.0


def test_v1_keeps_its_brackets(app):
    from app.ui.main_window import MainWindow
    window = MainWindow()
    window.basic_tab.segments_widget.txt_manual_start.clear()
    QTest.keyClick(window, SLOWER)
    assert window.basic_tab.segments_widget.txt_manual_start.text() == "00:00:00.000"
    window.close()


@needs_ffmpeg
def test_the_player_gets_the_rate_and_keeps_it_for_the_next_video(window, tmp_path):
    paths = [str(tmp_path / name) for name in ("a.mp4", "b.mp4")]
    for path in paths:
        subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=8",
                        "-pix_fmt", "yuv420p", "-c:v", "libx264", path], capture_output=True, check=True)
    player = window.engine.player
    window.set_active_video(paths[0])
    wait_until(lambda: player.duration() > 0)
    press(window, FASTER, 10)
    wait_until(lambda: abs(player.playbackRate() - 2.0) < 0.01)
    window.set_active_video(paths[1])
    wait_until(lambda: player.duration() > 0)
    assert abs(player.playbackRate() - 2.0) < 0.01 and window.engine.speed == 2.0
