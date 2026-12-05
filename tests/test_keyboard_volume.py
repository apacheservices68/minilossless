# Author: Banh Vinh (@apacheservices68)
from types import SimpleNamespace

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QSpinBox, QVBoxLayout, QWidget

from app.ui.components.crop.crop_video_tab import CropVideoTab
from app.ui.components.video_player_widget import VideoPlayerWidget
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until


def show_with_spinbox(app, player_widget):
    window = QWidget()
    layout = QVBoxLayout(window)
    spinbox = QSpinBox()
    spinbox.setValue(10)
    layout.addWidget(player_widget)
    layout.addWidget(spinbox)
    window.show()
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window)
    return window, spinbox


def press(window, key):
    QTest.keyClick(window.windowHandle(), key)
    QApplication.processEvents()


@needs_ffmpeg
def test_basic_player_up_down_changes_volume(app, tmp_path):
    video = make_keyframe_video(tmp_path / "video.mp4")
    widget = VideoPlayerWidget(compact=True)
    window, spinbox = show_with_spinbox(app, widget)
    widget.btn_play_pause.setFocus()

    # No video yet: nothing changes
    press(window, Qt.Key.Key_Down)
    assert widget.slider_volume.value() == 100

    widget.load_video(video)
    wait_until(lambda: widget.player.duration() > 0)

    press(window, Qt.Key.Key_Down)
    press(window, Qt.Key.Key_Down)
    assert widget.slider_volume.value() == 90
    assert widget.audio_output.volume() == pytest.approx(0.90)

    for _ in range(3):
        press(window, Qt.Key.Key_Up)
    assert widget.slider_volume.value() == 100

    widget.slider_volume.setValue(3)
    press(window, Qt.Key.Key_Down)
    assert widget.audio_output.volume() == pytest.approx(0.0)

    # While the spin box is focused it keeps its own Up/Down keys
    spinbox.setFocus()
    press(window, Qt.Key.Key_Up)
    assert spinbox.value() == 11
    assert widget.slider_volume.value() == 0

    widget.btn_play_pause.setFocus()
    press(window, Qt.Key.Key_Up)
    assert widget.slider_volume.value() == 5
    window.close()


def test_crop_reset_restores_real_volume(app):
    tab = CropVideoTab(main_window=SimpleNamespace(set_active_video=lambda path: None))
    tab.player_controls.slider_volume.setValue(40)

    tab.reset_ui()

    assert tab.player_controls.slider_volume.value() == 100
    assert tab.video_player_widget.audio_output.volume() == pytest.approx(1.0)
