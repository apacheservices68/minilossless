# Author: Banh Vinh (@apacheservices68)
"""12222026 Every v2 page has one main button, at the same place, always in sight."""
import pytest
from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QPushButton, QScrollArea

from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.widgets import ActionBar


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def test_one_blue_button_per_page_at_the_same_place(app, window):
    bottoms = set()
    for index in range(window.tabs.count()):
        window.tabs.setCurrentIndex(index)
        page = window.tabs.currentWidget()
        for _round in range(3):  # the log console moves to the page through the event queue
            app.processEvents()
        window.grab()
        blue = [b for b in page.findChildren(QPushButton) if b.property("accent") and b.isVisible()]
        assert len(blue) == 1, (index, [b.text() for b in blue])
        button = blue[0]
        assert isinstance(button.parentWidget(), ActionBar) and button.text()
        assert button.height() >= 36 and button.width() >= 120  # the width follows the system font
        assert not any(area.isAncestorOf(button) for area in page.findChildren(QScrollArea))
        corner = button.mapTo(window, QPoint(button.width(), button.height()))
        bottoms.add((corner.x(), corner.y()))
    assert len(bottoms) == 1, bottoms


def test_the_main_buttons_still_run_the_v1_actions(window, monkeypatch):
    monkeypatch.setattr("app.ui.advance_watermark_tab.QMessageBox.warning", lambda *_args: None)  # it would block
    messages = []
    window.keyframe_tab.log_message.connect(messages.append)
    window.keyframe_tab.right_layout.apply_button.click()
    assert messages  # "Please select a video file first."
    started = []
    window.advance_tab.export_widget.start_export.connect(lambda: started.append(1))
    window.advance_tab.export_widget.btn_start_process.click()
    assert started == [1]
