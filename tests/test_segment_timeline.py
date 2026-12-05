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


def test_basic_tab_keeps_timeline_and_table_in_sync(app):
    from app.ui.main_window import MainWindow
    window = MainWindow()
    tab = window.basic_tab
    tab.segments = [{"start": 1.0, "end": 2.0}, {"start": 3.0, "end": 4.0}]
    tab.update_segments_table_without_save()
    assert tab.segment_timeline.segments == [(1.0, 2.0), (3.0, 4.0)]

    tab.segment_timeline.segment_clicked.emit(1)
    assert tab.segments_widget.selected_segment_index == 1
    assert tab.segment_timeline.selected_index == 1

    tab.reset_tab()
    assert tab.segment_timeline.segments == []
    window.close()
