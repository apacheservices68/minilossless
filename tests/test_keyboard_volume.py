import os
import time
from types import SimpleNamespace

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QSpinBox, QVBoxLayout, QWidget

from app.ui.components.crop.crop_video_tab import CropVideoTab
from app.ui.components.video_player_widget import VideoPlayerWidget

VIDEO = os.path.join(os.path.dirname(__file__), "test_video.mp4")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def wait_for_media(player, timeout=10):
    end = time.time() + timeout
    while player.duration() <= 0 and time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert player.duration() > 0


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


def test_basic_player_up_down_changes_volume(app):
    widget = VideoPlayerWidget(compact=True)
    window, spinbox = show_with_spinbox(app, widget)
    widget.btn_play_pause.setFocus()

    # Chưa có video: không đổi gì
    press(window, Qt.Key.Key_Down)
    assert widget.slider_volume.value() == 100

    widget.load_video(VIDEO)
    wait_for_media(widget.player)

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

    # Ô số đang focus thì giữ nguyên phím Up/Down của nó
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
