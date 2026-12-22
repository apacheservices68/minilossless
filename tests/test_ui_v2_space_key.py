# Author: Banh Vinh (@apacheservices68)
"""12222026 Space is the play / pause key of every v2 page and nothing else, except in a text field."""
import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app.ui_v2.main_window_v2 import MainWindowV2


@pytest.fixture
def window(app, monkeypatch):
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    window.activateWindow()
    app.processEvents()
    presses = []
    for index in range(window.tabs.count()):
        window.tabs.setCurrentIndex(index)
        button = window.play_button()
        button.clicked.disconnect()  # no video here: only count the presses
        button.clicked.connect(lambda _checked=False, i=index: presses.append(i))
    window.tabs.setCurrentIndex(0)
    window.presses = presses
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def press_space(widget):
    widget.setFocus()
    assert QApplication.focusWidget() is widget
    QTest.keyClick(widget, Qt.Key.Key_Space)


def test_space_plays_on_every_page_and_never_presses_the_focused_button(window):
    for index in range(window.tabs.count()):
        window.page_buttons[index].click()
        window.presses.clear()
        press_space(window.page_buttons[index])
        assert window.presses == [index]


def test_space_does_not_run_an_export_or_flip_a_checkbox(window):
    started = []
    window.basic_tab.segments_widget.btn_export.clicked.connect(lambda: started.append(1))
    press_space(window.basic_tab.segments_widget.btn_export)
    box = window.basic_tab.segments_widget.smart_cut_checkbox
    press_space(box)
    assert not started and not box.isChecked() and window.presses == [0, 0]


def test_space_in_a_number_box_plays(window):
    window.tabs.setCurrentIndex(3)
    field = window.crop_tab.right_layout.width_spinbox
    press_space(field)
    assert window.presses == [3]


def test_space_in_a_text_field_is_typed(window):
    field = window.basic_tab.snapshot_widget.txt_snapshot_pattern
    field.setText("a")
    field.setFocus()
    QTest.keyClicks(field, " b")
    assert field.text() == "a b" and window.presses == []


def test_space_in_the_subtitle_text_is_typed(window):
    window.tabs.setCurrentIndex(5)
    field = window.subtitle_tab.right_layout.edit_block.txt_text
    field.setEnabled(True)
    field.clear()
    field.setFocus()
    QTest.keyClicks(field, "two words")
    assert field.text() == "two words" and window.presses == []


def test_space_in_the_log_and_in_the_segment_table_plays(window):
    window.log_header.click()
    press_space(window.log_output)
    press_space(window.basic_tab.segments_widget.table_segments)
    assert window.presses == [0, 0]
