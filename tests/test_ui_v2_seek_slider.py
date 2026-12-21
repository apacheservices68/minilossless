# Author: Banh Vinh (@apacheservices68)
"""12212026 A click on a time slider of v2 jumps to the clicked point."""
import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QSlider

from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.seek_slider import click_to_seek


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1300, 800)
    window.show()
    yield window
    window.close_video()
    window.close()


def click_at(slider, fraction):
    QTest.mouseClick(slider, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(slider.width() * fraction), slider.height() // 2))


def test_a_plain_slider_does_not_jump_but_the_fixed_one_does(app):
    plain, fixed = QSlider(Qt.Orientation.Horizontal), QSlider(Qt.Orientation.Horizontal)
    moved = []
    for slider in (plain, fixed):
        slider.setRange(0, 60000)
        slider.setValue(12000)
        slider.resize(600, 24)
        slider.show()
    fixed.sliderMoved.connect(moved.append)
    click_to_seek(fixed)
    click_at(plain, 0.63)
    click_at(fixed, 0.63)
    assert plain.value() < 20000  # only a page step
    assert abs(fixed.value() - 38000) < 2500  # 63% of 60 s: the clicked point
    assert moved and abs(moved[0] - 38000) < 2500


@pytest.mark.parametrize("page", [3, 4, 5, 1])
def test_the_player_slider_of_each_page_seeks_where_it_is_clicked(window, page):
    window.tabs.setCurrentIndex(page)
    tab = window.tabs.currentWidget()
    controls = getattr(tab, "player_controls", None) or getattr(getattr(tab, "left_layout", None),
                                                                 "player_controls_widget", None) or tab.video_player_widget
    slider = controls.slider_timeline
    slider.setRange(0, 60000)
    slider.setValue(12000)
    seen = []
    slider.sliderMoved.connect(seen.append)
    click_at(slider, 0.63)
    assert seen and abs(seen[0] - 38000) < 3000
