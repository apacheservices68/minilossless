# Author: Banh Vinh (@apacheservices68)
"""Subtitle tab widgets: source table, edit block, style block, drag preview and the main window hook."""
import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QGraphicsScene, QGraphicsView

from app.services import subtitle_service as svc
from app.ui.components.subtitle.right_edit_block_widget import RightEditBlockWidget
from app.ui.components.subtitle.right_source_block_widget import RightSourceBlockWidget
from app.ui.components.subtitle.right_style_block_widget import RightStyleBlockWidget
from app.ui.components.subtitle.subtitle_preview_item import SubtitlePreviewItem
from app.ui.main_window import MainWindow


def line(start, end, text="x"):
    return svc.SubtitleLine(start, end, text)


# ---- source block ----
def test_add_line_keeps_time_order_and_selects(app):
    block = RightSourceBlockWidget()
    block.add_line(line(5, 6, "b"))
    row = block.add_line(line(1, 2, "a"))
    assert row == 0 and [l.text for l in block.lines()] == ["a", "b"]
    assert block.table.item(0, 0).text() == "00:01.00" and block.lbl_count.text() == "2 lines"


def test_delete_and_clear(app):
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 1, "a"), line(2, 3, "b")], 0)
    block.remove_selected()
    assert [l.text for l in block.lines()] == ["b"]
    block.clear()
    assert block.lines() == [] and not block.btn_clear.isEnabled()


def test_load_file_fills_the_table_and_bad_file_logs(app, tmp_path):
    block = RightSourceBlockWidget()
    messages = []
    block.log_message.connect(messages.append)
    good = tmp_path / "a.srt"
    good.write_text("1\n00:00:01,000 --> 00:00:02,000\nHi\n", encoding="utf-8")
    assert block.load_file(str(good)) and block.lines()[0].text == "Hi" and block.txt_file.text() == str(good)
    bad = tmp_path / "b.txt"
    bad.write_text("x")
    assert not block.load_file(str(bad)) and "Cannot load" in messages[-1]
    assert len(block.lines()) == 1  # a failed load keeps what was there


def test_file_row_only_shows_in_file_mode(app):
    block = RightSourceBlockWidget()
    block.show()
    assert not block.file_row.isVisible()
    block.radio_file.setChecked(True)
    assert block.file_row.isVisible()


def edit_cell(app, block, row, column, text):
    block.table.item(row, column).setText(text)
    app.processEvents()  # the change is applied after the signal returns


def test_double_click_edit_changes_time_and_text(app):
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 2, "a"), line(5, 7, "b")])
    assert block.table.editTriggers() & block.table.EditTrigger.DoubleClicked
    edit_cell(app, block, 1, 1, "00:09.50")
    edit_cell(app, block, 1, 2, "new text")
    assert [(l.start, l.end, l.text) for l in block.lines()][1] == (5, 9.5, "new text")
    assert block.table.item(1, 1).text() == "00:09.50"


def test_cell_edit_start_past_the_end_carries_the_line(app):
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 2, "a")])
    edit_cell(app, block, 0, 0, "00:10")
    assert (block.lines()[0].start, block.lines()[0].end) == (10, 12)


def test_bad_cell_edit_is_reverted_and_logged(app):
    block = RightSourceBlockWidget()
    messages = []
    block.log_message.connect(messages.append)
    block.set_lines([line(1, 2, "a")])
    edit_cell(app, block, 0, 0, "oops")
    edit_cell(app, block, 0, 2, "   ")
    assert block.lines()[0] == line(1, 2, "a") and len(messages) == 2
    assert block.table.item(0, 0).text() == "00:01.00" and block.table.item(0, 2).text() == "a"


def test_multi_row_text_survives_a_cell_round_trip(app):
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 2, "one\ntwo")])
    edit_cell(app, block, 0, 0, "00:01")
    assert block.lines()[0].text == "one\ntwo"


def test_dropping_a_row_moves_its_text_and_selects_it(app):
    from PyQt6.QtCore import QMimeData, QPointF
    from PyQt6.QtGui import QDropEvent
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 1, "a"), line(2, 3, "b"), line(4, 5, "c")], 2)
    block.show()
    target_y = block.table.rowViewportPosition(0) + 5
    event = QDropEvent(QPointF(20, target_y), Qt.DropAction.MoveAction, QMimeData(),
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    block.table.dropEvent(event)
    assert [(l.start, l.text) for l in block.lines()] == [(0, "c"), (2, "a"), (4, "b")]
    assert block.selected_row() == 0 and block.table.rowCount() == 3


# ---- edit block ----
def times(block):
    return block.time_start.time().msecsSinceStartOfDay() / 1000, block.time_end.time().msecsSinceStartOfDay() / 1000


def test_edit_end_is_sent_with_its_row(app):
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append((row, l)))
    block.set_line(line(1, 3, "hi"), 4)
    block.set_time("end", 5.0)
    assert got[-1][0] == 4 and (got[-1][1].start, got[-1][1].end) == (1, 5)


def test_moving_the_start_past_the_end_moves_the_whole_line(app):
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(1, 3, "hi"), 0)  # 2 s long
    block.set_time("start", 10.0)
    assert (got[-1].start, got[-1].end) == (10, 12) and times(block) == (10, 12)


def test_an_end_before_the_start_is_pushed_to_the_minimum(app):
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(5, 8, "hi"), 0)
    block.set_time("end", 2.0)
    assert got[-1].start == 5 and got[-1].end == pytest.approx(5 + svc.MIN_DURATION)


def test_edit_block_text_and_disabled_without_a_line(app):
    block = RightEditBlockWidget()
    assert not block.txt_text.isEnabled() and not block.time_start.isEnabled()
    got = []
    block.line_edited.connect(lambda row, l: got.append((row, l)))
    block.set_line(line(0, 1, "a"), 2)
    block.txt_text.setPlainText("two\nrows")
    assert got[-1][0] == 2 and got[-1][1].text == "two\nrows"


def test_update_button_takes_typed_text_in_the_time_box(app):
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(1, 9, "a"), 0)
    block.time_start.lineEdit().setText("00:00:04.000")
    block.btn_update.click()
    assert got and got[-1].start == 4.0


# ---- style block ----
def test_style_block_reads_back_what_was_set(app):
    block = RightStyleBlockWidget()
    changes = []
    block.style_changed.connect(lambda: changes.append(1))
    block.spin_size.setValue(8)
    block.btn_color.set_color("#ff0000", notify=True)
    block.chk_bold.setChecked(False)
    style = block.style()
    assert style.size_percent == 8 and style.color == "#ff0000" and not style.bold
    assert len(changes) == 3
    block.set_position(0.2, 0.3, notify=True)
    assert (block.style().pos_x, block.style().pos_y) == (0.2, 0.3) and "X 20%" in block.lbl_pos.text()
    block.reset_position()
    assert (block.style().pos_x, block.style().pos_y) == svc.DEFAULT_POS


# ---- drag preview ----
def test_preview_is_placed_at_the_style_position_and_reports_a_drag(app):
    moved = []
    item = SubtitlePreviewItem(lambda x, y: moved.append((x, y)))
    style = svc.SubtitleStyle(pos_x=0.5, pos_y=0.5)
    item.set_content("Hello", style, 1000, 500)
    centre = item.pos() + item.boundingRect().center()
    assert (round(centre.x()), round(centre.y())) == (500, 250)
    scene = QGraphicsScene(0, 0, 1000, 500)
    scene.addItem(item)
    view = QGraphicsView(scene)
    view.setFixedSize(1004, 504)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.show()
    start = view.mapFromScene(item.mapToScene(item.boundingRect().center()))
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(view.viewport(), start + QPoint(100, 50))
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=start + QPoint(100, 50))
    assert moved and moved[-1] == pytest.approx((0.6, 0.6), abs=0.02)


def test_preview_cannot_be_dragged_out_of_the_frame(app):
    item = SubtitlePreviewItem(lambda x, y: None)
    item.set_content("Hello", svc.SubtitleStyle(), 1000, 500)
    item.setPos(-5000, 9000)
    centre = item.pos() + item.boundingRect().center()
    assert centre.x() == 0 and centre.y() == 500


# ---- main window ----
@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(QMediaPlayer, "setSource", lambda player, url: None)
    window = MainWindow()
    yield window
    window.cancel_all_jobs()
    window.reset_workspace()


def test_tab_is_registered_and_gets_the_log_console(window):
    index = window.tabs.indexOf(window.subtitle_tab)
    assert index >= 0
    window.tabs.setCurrentIndex(index)
    assert window.log_group.parent() is not None
    assert window.subtitle_tab.log_slot.indexOf(window.log_group) >= 0


def test_apply_without_a_video_or_lines_only_logs(window):
    tab = window.subtitle_tab
    messages = []
    tab.log_message.connect(messages.append)
    tab.on_apply()
    assert "select a video" in messages[-1] and tab.worker is None
    tab.current_video_path = "x.mp4"
    tab.on_apply()
    assert "at least one" in messages[-1] and tab.worker is None


def test_new_video_resets_the_subtitle_tab(window):
    tab = window.subtitle_tab
    tab.right_layout.source_block.set_lines([line(0, 1, "a")])
    window.reset_workspace()
    assert tab.right_layout.source_block.lines() == []


def test_adding_a_line_does_not_overlap_the_others(window):
    tab = window.subtitle_tab
    block = tab.right_layout.source_block
    tab.current_video_path = "x.mp4"
    block.set_lines([line(0, 2, "a"), line(2, 4, "b"), line(4, 6, "c")])
    tab.on_add_line()  # the playhead is at 0, which is taken
    new = [l for l in block.lines() if l.text != "a" and l.text != "b" and l.text != "c"]
    assert len(new) == 1 and new[0].start == 6 and svc.find_overlaps(block.lines()) == []


def test_editing_after_the_selection_moved_still_changes_the_right_line(window):
    tab = window.subtitle_tab
    block = tab.right_layout.source_block
    block.set_lines([line(0, 2, "a"), line(5, 7, "b")], 0)
    edit = tab.right_layout.edit_block
    block.select_row(1)  # the edit block now belongs to row 1
    edit.set_line(block.lines()[0], 0)  # a late edit still carrying row 0
    edit.set_time("end", 3.0)
    assert [(l.start, l.end) for l in block.lines()] == [(0, 3), (5, 7)]
