# Author: Banh Vinh (@apacheservices68)
import sys

import pytest

from app.core.constants import UI_LAYOUT
from app.ui.main_window import MainWindow, default_window_height

# 14122026 The tabs that got a new block: the log console under it must stay readable at the default height
TABS_WITH_NEW_BLOCKS = {"Basic Cut / Main": 0, "Audio Processing": 2, "Resize && Rotate": 4}


def test_default_height_follows_the_screen(qapp):
    assert default_window_height() == UI_LAYOUT.WINDOW_HEIGHT

    class Screen:
        def __init__(self, height):
            self._height = height

        def availableGeometry(self):
            return type("Rect", (), {"height": lambda _self: self._height})()

    class Widget:
        def __init__(self, height):
            self._screen = Screen(height)

        def screen(self):
            return self._screen

    assert default_window_height(Widget(2000)) == UI_LAYOUT.WINDOW_HEIGHT
    assert default_window_height(Widget(800)) == 760
    assert default_window_height(Widget(500)) == 600  # never smaller than the usable minimum


# 12282026 On a Mac the fonts of the classic interface leave 138 px; that interface is switched off
@pytest.mark.skipif(sys.platform == "darwin", reason="the classic interface, 12 px less on macOS")
@pytest.mark.parametrize("name,index", TABS_WITH_NEW_BLOCKS.items())
def test_log_console_keeps_its_height(qapp, name, index):
    window = MainWindow()
    window.resize(1200, UI_LAYOUT.WINDOW_HEIGHT)
    window.show()
    qapp.processEvents()
    window.tabs.setCurrentIndex(index)
    qapp.processEvents()
    qapp.processEvents()
    assert window.log_output.height() >= UI_LAYOUT.MIN_LOG_HEIGHT, name
    window.close()
