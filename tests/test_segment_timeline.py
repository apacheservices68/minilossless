# Author: Banh Vinh (@apacheservices68)
import pytest
from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QMouseEvent, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app.ui.components.segment_timeline_widget import SegmentTimelineWidget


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


def test_click_segment_selects_and_jumps_to_its_start(timeline):
    assert click(timeline, 550) == ([1], [5000])


def test_click_inside_selected_segment_seeks_to_that_point(timeline):
    timeline.set_selected(1)
    assert click(timeline, 550) == ([1], [5500])
    # Another, unselected block still jumps to its start
    assert click(timeline, 200) == ([0], [1000])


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

    # Real click: the first goes to the block start, later ones inside the selected block go to the clicked point
    timeline = tab.segment_timeline
    timeline.resize(1000, timeline.height())
    timeline.set_duration(10_000)
    assert click(timeline, 150) == ([0], [1000])
    assert click(timeline, 150) == ([0], [1500])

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


def drag(widget, from_x, to_x):
    resized, clicked = [], []
    widget.segment_resized.connect(lambda *args: resized.append(args))
    widget.segment_clicked.connect(clicked.append)
    left = Qt.MouseButton.LeftButton
    none = Qt.KeyboardModifier.NoModifier
    for kind, x, button, buttons in (
        (QEvent.Type.MouseButtonPress, from_x, left, left),
        (QEvent.Type.MouseMove, to_x, Qt.MouseButton.NoButton, left),
        (QEvent.Type.MouseButtonRelease, to_x, left, Qt.MouseButton.NoButton),
    ):
        point = QPointF(x, 10)
        QApplication.sendEvent(widget, QMouseEvent(kind, point, widget.mapToGlobal(point), button, buttons, none))
    widget.segment_resized.disconnect()
    widget.segment_clicked.disconnect()
    return resized, clicked


@pytest.mark.parametrize("from_x, to_x, expected", [
    (100, 50, (0, 0.5, 3.0)),    # drag start
    (302, 420, (0, 1.0, 4.2)),   # drag end, pressing a few pixels off the edge
    (100, 900, (0, 2.9, 3.0)),   # start cannot pass end
    (600, 5000, (1, 5.0, 10.0)), # end cannot exceed the video duration
])
def test_drag_edge_resizes_segment(timeline, from_x, to_x, expected):
    resized, _ = drag(timeline, from_x, to_x)
    assert resized == [pytest.approx(expected)]


def test_press_on_edge_without_moving_is_a_click(timeline):
    assert drag(timeline, 300, 301) == ([], [0])
    assert timeline.segments[0] == (1, 3)


@pytest.mark.parametrize("to_x, expected", [
    (551, [5000]),        # hand jitter: still at the block start
    (580, [5000, 5800]),  # dragging away seeks with the mouse
])
def test_moving_after_pressing_a_block(timeline, to_x, expected):
    seeks = []
    timeline.seek_requested.connect(seeks.append)
    drag(timeline, 550, to_x)
    assert seeks == expected


def test_selected_segment_wins_on_shared_edge(timeline):
    timeline.set_segments([{"start": 1, "end": 3}, {"start": 3, "end": 5}])
    assert timeline.edge_at(300) == (0, "end")
    timeline.set_selected(1)
    assert timeline.edge_at(300) == (1, "start")


def test_basic_tab_applies_resize_and_keeps_segment_selected(basic_window):
    tab = basic_window.basic_tab
    tab.segments = [{"start": 1.0, "end": 2.0}, {"start": 3.0, "end": 4.0}]
    tab.update_segments_table_without_save()

    # Drag the start of a later segment before the first one: the list is re-sorted
    tab.segment_timeline.segment_resized.emit(1, 0.5, 4.0)

    assert tab.segments == [{"start": 0.5, "end": 4.0}, {"start": 1.0, "end": 2.0}]
    assert tab.segments_widget.selected_segment_index == 0
    assert tab.segments_widget.txt_manual_start.text() == "00:00:00.500"
    assert tab.segment_timeline.pending_marks() == (None, None)


def wheel(widget, x, notches, modifiers=Qt.KeyboardModifier.NoModifier):
    point = QPointF(x, 10)
    QApplication.sendEvent(widget, QWheelEvent(
        point, widget.mapToGlobal(point), QPoint(), QPoint(0, int(notches * 120)),
        Qt.MouseButton.NoButton, modifiers, Qt.ScrollPhase.NoScrollPhase, False
    ))


def test_wheel_zooms_around_mouse_and_stays_in_limits(timeline):
    wheel(timeline, 300, 4)
    assert timeline.zoom == pytest.approx(1.25 ** 4)
    assert timeline.x_to_ms(300) == pytest.approx(3000, abs=2)

    wheel(timeline, 300, 100)
    assert timeline.view_span_ms() == pytest.approx(1000)

    wheel(timeline, 300, -100)
    assert (timeline.zoom, timeline.view_start_ms) == (1.0, 0.0)


def test_shift_wheel_scrolls_within_video(timeline):
    timeline.zoom_at(5, 0)
    wheel(timeline, 500, -1, Qt.KeyboardModifier.ShiftModifier)
    assert timeline.view_start_ms == pytest.approx(200)
    wheel(timeline, 500, -100, Qt.KeyboardModifier.ShiftModifier)
    assert timeline.view_start_ms == pytest.approx(8000)


def test_click_and_drag_use_zoomed_coordinates(timeline):
    timeline.zoom_at(5, 0)
    timeline.pan_by(5)  # visible range 1.0s - 3.0s
    assert click(timeline, 500) == ([0], [1000])
    timeline.set_segments([{"start": 1.5, "end": 2.5}])
    resized, _ = drag(timeline, 750, 900)
    assert resized == [pytest.approx((0, 1.5, 2.8))]


def test_view_follows_playback_and_resets_for_new_video(timeline):
    timeline.zoom_at(5, 0)
    timeline.set_position(1500)
    assert timeline.view_start_ms == 0
    timeline.set_position(7000)
    assert timeline.view_start_ms == pytest.approx(6800)
    timeline.set_duration(20_000)
    assert (timeline.zoom, timeline.view_start_ms) == (1.0, 0.0)


def test_dense_keyframes_appear_only_after_zoom(timeline):
    timeline.set_keyframes([i / 50 for i in range(500)])  # 500 marks on 1000px
    assert timeline.visible_keyframes() == []
    timeline.zoom_at(5, 0)
    assert len(timeline.visible_keyframes()) == 101
