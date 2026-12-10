# Author: Banh Vinh (@apacheservices68)
"""Subtitle tab widgets: source table, edit block, style block, drag preview and the main window hook."""
import pytest
from PyQt6.QtCore import QPoint, Qt
from app.ui.components.safe_media_player import SafeMediaPlayer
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
    # 12092026 Single-line input: simulate the user typing
    block.txt_text.setText("two rows")
    block.txt_text.textEdited.emit("two rows")
    assert got[-1][0] == 2 and got[-1][1].text == "two rows"


def test_edit_block_shows_a_multiline_text_on_one_line_without_rewriting_it(app):
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(0, 1, "a\nb"), 0)
    assert block.txt_text.text() == "a b" and not got


def test_fixing_a_typo_keeps_the_word_times(app):
    # 12092026 Same word count: every time stays, so the highlight survives the fix
    words = (svc.SubtitleWord(0.0, 0.4, "om"), svc.SubtitleWord(0.5, 0.9, "la"))
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(svc.SubtitleLine(0.0, 1.0, "om la", words), 0)
    block.txt_text.setText("ốp la")
    block.txt_text.textEdited.emit("ốp la")
    assert got[-1].text == "ốp la" and [(w.start, w.end) for w in got[-1].words] == [(0.0, 0.4), (0.5, 0.9)]
    block.time_start.setTime(block.time_start.time().addMSecs(100))
    block.time_start.editingFinished.emit()
    assert got[-1].words and got[-1].words[0].text == "ốp"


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
    monkeypatch.setattr(SafeMediaPlayer, "setSource", lambda player, url: None)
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


def test_adding_a_line_puts_it_at_the_playhead(window):
    tab = window.subtitle_tab
    block = tab.right_layout.source_block
    tab.current_video_path = "x.mp4"
    block.set_lines([line(0, 2, "a"), line(2, 4, "b"), line(4, 6, "c")])
    tab.on_add_line()  # the playhead is at 0, under "a"
    new = [l for l in block.lines() if l.text not in ("a", "b", "c")]
    assert len(new) == 1 and (new[0].start, new[0].end) == (0, 2) and block.selected_row() == 0


def test_editing_after_the_selection_moved_still_changes_the_right_line(window):
    tab = window.subtitle_tab
    block = tab.right_layout.source_block
    block.set_lines([line(0, 2, "a"), line(5, 7, "b")], 0)
    edit = tab.right_layout.edit_block
    block.select_row(1)  # the edit block now belongs to row 1
    edit.set_line(block.lines()[0], 0)  # a late edit still carrying row 0
    edit.set_time("end", 3.0)
    assert [(l.start, l.end) for l in block.lines()] == [(0, 3), (5, 7)]


# ---- project file ----
def test_state_round_trip_through_the_tab(window):
    tab = window.subtitle_tab
    tab.right_layout.source_block.set_lines([line(0, 2, "a"), line(3, 4, "b\nc")])
    tab.right_layout.source_block.select_row(0)
    tab.right_layout.style_block.spin_size.setValue(9)  # 12092026 The style belongs to the selected line
    tab.right_layout.style_block.set_position(0.25, 0.75, notify=True)
    state = tab.get_state()
    window.reset_workspace()
    assert tab.right_layout.source_block.lines() == []
    tab.set_state(state)
    lines = tab.right_layout.source_block.lines()
    assert [(l.start, l.end, l.text) for l in lines] == [(0, 2, "a"), (3, 4, "b\nc")]
    assert lines[0].style.size_percent == 9 and (lines[0].style.pos_x, lines[0].style.pos_y) == (0.25, 0.75)
    style = tab.right_layout.style_block.style()  # line 0 is selected again
    assert style.size_percent == 9 and (style.pos_x, style.pos_y) == (0.25, 0.75)


def test_edits_ask_for_a_save_after_a_pause_but_loading_and_reset_do_not(window, qtbot_free=None):
    tab = window.subtitle_tab
    tab.right_layout.source_block.add_line(line(0, 1, "a"))
    assert tab._save_timer.isActive()
    tab._save_timer.stop()
    tab.set_state({"lines": [{"start": 0, "end": 1, "text": "x"}], "style": {}})
    assert not tab._save_timer.isActive()
    tab.right_layout.source_block.add_line(line(5, 6, "b"))
    tab.reset_ui()
    assert not tab._save_timer.isActive() and tab.right_layout.source_block.lines() == []


def test_save_timer_fires_the_signal(window):
    tab = window.subtitle_tab
    fired = []
    tab.auto_save_needed.connect(lambda: fired.append(1))
    tab._save_timer.setInterval(1)
    tab.request_save()
    from tests.helpers import wait_until
    wait_until(lambda: fired, timeout=5)


def test_project_json_keeps_the_subtitles_and_loads_them_back(window, tmp_path):
    import json
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    window.selected_video_path = str(video)
    tab = window.subtitle_tab
    tab.right_layout.source_block.set_lines([line(1, 2, "Xin chào")], 0)
    tab.right_layout.style_block.btn_color.set_color("#ff0000", notify=True)
    window.save_project_state()
    saved = json.loads((tmp_path / "clip.json").read_text(encoding="utf-8"))
    saved_line = saved["subtitles"]["lines"][0]
    assert (saved_line["start"], saved_line["end"], saved_line["text"]) == (1.0, 2.0, "Xin chào")
    assert saved_line["style"]["color"] == "#ff0000"
    assert saved["subtitles"]["style"]["color"] == "#ff0000"  # the default for new lines

    tab.right_layout.source_block.set_lines([])
    tab.right_layout.style_block.btn_color.set_color("#00ff00", notify=True)
    tab._save_timer.stop()  # the edits above armed it; only loading must not
    window.load_project_state(str(video))
    assert [l.text for l in tab.right_layout.source_block.lines()] == ["Xin chào"]
    assert tab.right_layout.style_block.style().color == "#ff0000"
    assert not tab._save_timer.isActive()


def test_project_json_without_subtitles_has_no_key(window, tmp_path):
    import json
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    window.selected_video_path = str(video)
    window.save_project_state()
    assert "subtitles" not in json.loads((tmp_path / "clip.json").read_text(encoding="utf-8"))


def test_old_project_file_without_the_key_loads_fine(window, tmp_path):
    import json
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    (tmp_path / "clip.json").write_text(json.dumps({"video_path": str(video)}), encoding="utf-8")
    window.load_project_state(str(video))
    assert window.subtitle_tab.right_layout.source_block.lines() == []


# ---- sample preview ----
def preview_state(window):
    tab = window.subtitle_tab
    tab.current_video_path = "x.mp4"
    tab.left_layout.video_player_widget.video_item.setSize(__import__("PyQt6.QtCore", fromlist=["QSizeF"]).QSizeF(640, 360))
    return tab


def test_no_sample_text_after_loading_a_project(window):
    tab = preview_state(window)
    tab.set_state({"lines": [{"start": 5, "end": 6, "text": "x"}], "style": {}})  # selected row 0, playhead at 0
    tab.refresh_preview()
    assert not tab.preview.isVisible()
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.refresh_preview()
    assert not tab.preview.isVisible()


def test_new_line_shows_and_clicking_a_row_shows_but_loading_hides(window):
    tab = preview_state(window)
    tab.on_add_line()  # at 0 s, so it is active anyway; move the playhead out of it afterwards
    block = tab.right_layout.source_block
    block.update_line(0, line(5, 6, "new"))
    tab.refresh_preview()
    assert tab.preview.isVisible() and tab._show_selected
    tab.set_state({"lines": [{"start": 5, "end": 6, "text": "x"}], "style": {}})
    assert not tab._show_selected and not tab.preview.isVisible()
    tab.on_row_clicked(None)
    assert tab.preview.isVisible()


# ---- background box ----
def test_background_is_off_by_default_and_read_back_when_set(app):
    block = RightStyleBlockWidget()
    changes = []
    block.style_changed.connect(lambda: changes.append(1))
    assert block.style().bg_opacity == 0 and block.lbl_bg.text() == "Off"
    block.slider_bg.setValue(60)
    block.btn_bg.set_color("#112233", notify=True)
    style = block.style()
    assert style.bg_opacity == 60 and style.bg_color == "#112233" and len(changes) == 2
    assert block.lbl_bg.text() == "60%"


def test_set_style_shows_the_background_without_a_signal(app):
    block = RightStyleBlockWidget()
    changes = []
    block.style_changed.connect(lambda: changes.append(1))
    block.set_style(svc.SubtitleStyle(bg_color="#ff0000", bg_opacity=40))
    assert block.slider_bg.value() == 40 and block.btn_bg.color().name() == "#ff0000" and not changes


def test_auto_caption_hint_is_read_trimmed_and_cleared_on_reset(app):
    from app.ui.components.subtitle.right_auto_caption_widget import AutoCaptionWidget
    widget = AutoCaptionWidget()
    widget.txt_hint.setText("  Aeon Bình Tân ")
    assert widget.hint() == "Aeon Bình Tân"
    widget.reset_ui()
    assert widget.hint() == ""


def test_picking_a_background_color_turns_the_box_on_when_it_was_off(app):
    block = RightStyleBlockWidget()
    changes = []
    block.style_changed.connect(lambda: changes.append(1))
    block.btn_bg.set_color("#34c759", notify=True)
    assert block.slider_bg.value() == 70 and block.style().bg_opacity == 70 and changes
    block.slider_bg.setValue(30)
    block.btn_bg.set_color("#ff0000", notify=True)
    assert block.slider_bg.value() == 30  # an opacity the user chose is kept


# ---- a style for each line ----
def _two_lines_tab(window):
    tab = window.subtitle_tab
    tab.right_layout.source_block.set_lines([line(0, 5, "một"), line(0, 5, "hai")], 0)
    return tab


def test_changing_the_style_only_changes_the_selected_line(window):
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.btn_color.set_color("#00ff00", notify=True)
    block.select_row(1)
    assert style_block.style().color != "#00ff00"  # the second line has its own look
    style_block.btn_color.set_color("#ff0000", notify=True)
    first, second = block.lines()
    assert first.style.color == "#00ff00" and second.style.color == "#ff0000"
    block.select_row(0)
    assert style_block.btn_color.color().name() == "#00ff00"


def test_a_new_line_starts_with_the_look_on_screen_and_does_not_change_the_others(window):
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.btn_color.set_color("#00ff00", notify=True)
    tab.current_video_path = "x.mp4"
    tab.on_add_line()
    colors = {l.text: l.style.color for l in block.lines()}
    assert colors["một"] == "#00ff00" and colors["hai"] == "#FFFFFF"  # the others are untouched
    new_line = [l for l in block.lines() if l.text not in ("một", "hai")]
    assert len(new_line) == 1 and new_line[0].style.color == "#00ff00"


def test_apply_to_all_copies_the_look_but_keeps_every_position(window):
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.set_position(0.2, 0.1, notify=True)
    block.select_row(1)
    style_block.set_position(0.7, 0.9, notify=True)
    style_block.btn_color.set_color("#ff0000", notify=True)
    style_block.apply_all_requested.emit()
    first, second = block.lines()
    assert first.style.color == second.style.color == "#ff0000"
    assert (first.style.pos_x, first.style.pos_y) == (0.2, 0.1) and (second.style.pos_x, second.style.pos_y) == (0.7, 0.9)


def test_text_and_time_edits_keep_the_line_style(window):
    tab = _two_lines_tab(window)
    block, edit = tab.right_layout.source_block, tab.right_layout.edit_block
    tab.right_layout.style_block.btn_color.set_color("#00ff00", notify=True)
    edit.txt_text.setText("mới")
    edit.txt_text.textEdited.emit("mới")
    assert block.lines()[0].text == "mới" and block.lines()[0].style.color == "#00ff00"


def test_old_project_lines_without_a_style_all_get_the_saved_default(window):
    tab = window.subtitle_tab
    tab.set_state({"lines": [{"start": 0, "end": 1, "text": "a"}, {"start": 1, "end": 2, "text": "b"}],
                   "style": {"color": "#123456"}})
    assert [l.style.color for l in tab.right_layout.source_block.lines()] == ["#123456", "#123456"]


def test_dragging_a_shown_line_selects_it_and_moves_only_that_line(window):
    tab = _two_lines_tab(window)
    block = tab.right_layout.source_block
    tab._preview_rows = [0, 1]
    tab.on_preview_moved(1, 0.3, 0.4)
    assert block.selected_row() == 1
    first, second = block.lines()
    assert (second.style.pos_x, second.style.pos_y) == (0.3, 0.4) and first.style.pos_y != 0.4


def test_word_by_word_and_its_color_apply_to_every_line(window):
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.chk_highlight.setChecked(True)  # with line 1 selected
    assert [l.style.highlight for l in block.lines()] == [True, True]
    style_block.btn_highlight.set_color("#ff00ff", notify=True)
    assert [l.style.highlight_color for l in block.lines()] == ["#ff00ff", "#ff00ff"]
    style_block.chk_highlight.setChecked(False)
    assert [l.style.highlight for l in block.lines()] == [False, False]


def test_word_by_word_does_not_touch_the_other_looks_of_the_lines(window):
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.btn_color.set_color("#00ff00", notify=True)  # line 1 green
    block.select_row(1)
    style_block.chk_highlight.setChecked(True)
    first, second = block.lines()
    assert first.style.color == "#00ff00" and second.style.color != "#00ff00"
    assert first.style.highlight and second.style.highlight


def test_new_lines_follow_the_highlight_choice(window):
    tab = _two_lines_tab(window)
    tab.right_layout.style_block.chk_highlight.setChecked(True)
    tab.current_video_path = "x.mp4"
    tab.on_add_line()
    assert all(l.style.highlight for l in tab.right_layout.source_block.lines())


# 12102026 The reported case: adding twice with captions in the table and the first one selected
def test_new_lines_appear_above_the_selected_one_and_change_nothing_else(window):
    tab = window.subtitle_tab
    tab.current_video_path = "x.mp4"
    block = tab.right_layout.source_block
    block.set_lines([line(1.76, 5.58, "xin chao"), line(5.58, 7.36, "quay"), line(9.04, 12.28, "hello")], 0)
    before = [(l.start, l.end, l.text) for l in block.lines()]
    tab.on_add_line()
    tab.on_add_line()
    assert block.selected_row() == 0 and [l.start for l in block.lines()[:2]] == [0, 0]
    assert [(l.start, l.end, l.text) for l in block.lines()[2:]] == before
    first, second = block.lines()[:2]
    assert first.style.pos_y != second.style.pos_y  # both readable
    block.select_row(3)
    tab.on_add_line()
    assert block.selected_row() == 3 and block.lines()[4].text == "quay"


def test_dragging_a_row_moves_the_whole_line(app):
    block = RightSourceBlockWidget()
    words = (svc.SubtitleWord(4.0, 5.0, "c"),)
    block.set_lines([line(0, 1, "a"), line(2, 3, "b"), svc.SubtitleLine(4, 5, "c", words)], 2)
    block.table.row_moved.emit(2, 0)
    assert [(l.start, l.end, l.text) for l in block.lines()] == [(4, 5, "c"), (0, 1, "a"), (2, 3, "b")]
    assert block.lines()[0].words == words and block.selected_row() == 0


def test_changing_a_start_time_keeps_the_row_where_it_is(app):
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 1, "a"), line(2, 3, "b")], 0)
    block.update_line(0, svc.retime(block.lines()[0], "start", 8.0))
    assert [l.text for l in block.lines()] == ["a", "b"] and block.selected_row() == 0
