import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app.ui.components.segment_timeline_widget import SegmentTimelineWidget


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def timeline(app):
    widget = SegmentTimelineWidget()
    widget.resize(1000, widget.height())
    widget.set_duration(10_000)
    widget.set_segments([{"start": 1, "end": 3}, {"start": 5, "end": 6}])
    widget.show()
    yield widget
    widget.close()


@pytest.fixture
def basic_window(app):
    from app.ui.main_window import MainWindow
    window = MainWindow()
    yield window
    window.close()


def click(widget, x):
    clicked, seeks = [], []
    widget.segment_clicked.connect(clicked.append)
    widget.seek_requested.connect(seeks.append)
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(x, 10))
    widget.segment_clicked.disconnect()
    widget.seek_requested.disconnect()
    return clicked, seeks


def test_click_segment_selects_and_seeks(timeline):
    assert click(timeline, 550) == ([1], [5500])


def test_click_gap_only_seeks(timeline):
    assert click(timeline, 400) == ([], [4000])


def test_without_media_ignores_clicks(timeline):
    timeline.set_duration(0)
    assert click(timeline, 200) == ([], [])


def test_basic_tab_keeps_timeline_and_table_in_sync(basic_window):
    tab = basic_window.basic_tab
    tab.segments = [{"start": 1.0, "end": 2.0}, {"start": 3.0, "end": 4.0}]
    tab.update_segments_table_without_save()
    assert tab.segment_timeline.segments == [(1.0, 2.0), (3.0, 4.0)]

    tab.segment_timeline.segment_clicked.emit(1)
    assert tab.segments_widget.selected_segment_index == 1
    assert tab.segment_timeline.selected_index == 1

    tab.reset_tab()
    assert tab.segment_timeline.segments == []


def test_pending_marks_ignore_stale_end_and_existing_segment(timeline):
    timeline.set_pending(7.0, None)
    assert timeline.pending_marks() == (7.0, None)
    timeline.set_pending(7.0, 3.0)
    assert timeline.pending_marks() == (7.0, None)
    timeline.set_pending(7.0, 8.0)
    assert timeline.pending_marks() == (7.0, 8.0)
    timeline.set_pending(1.0, 3.0)
    assert timeline.pending_marks() == (None, None)


def test_pending_range_is_painted(timeline):
    timeline.set_segments([])
    before = timeline.grab().toImage().pixelColor(800, 5)
    timeline.set_pending(7.0, 9.0)
    assert timeline.grab().toImage().pixelColor(800, 5) != before


def test_basic_tab_marks_pending_range_until_added_and_after_delete(basic_window):
    tab = basic_window.basic_tab
    fields = tab.segments_widget

    fields.txt_manual_start.setText("00:00:01.500")
    assert tab.segment_timeline.pending_marks() == (1.5, None)
    fields.txt_manual_end.setText("00:00:02.500")
    assert tab.segment_timeline.pending_marks() == (1.5, 2.5)

    tab.add_segment_action()
    assert tab.segment_timeline.pending_marks() == (None, None)

    fields.table_segments.selectRow(0)
    tab.delete_segment_action()
    assert tab.segment_timeline.pending_marks() == (None, None)
