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
def test_source_block_add_delete_and_file_load(app, tmp_path):
    # add line keeps time order and selects
    block = RightSourceBlockWidget()
    block.add_line(line(5, 6, "b"))
    row = block.add_line(line(1, 2, "a"))
    assert row == 0 and [l.text for l in block.lines()] == ["a", "b"]
    assert block.table.item(0, 0).text() == "00:01.00" and block.lbl_count.text() == "2 lines"
    # delete and clear
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 1, "a"), line(2, 3, "b")], 0)
    block.remove_selected()
    assert [l.text for l in block.lines()] == ["b"]
    block.clear()
    assert block.lines() == [] and not block.btn_clear.isEnabled()
    # load file fills the table and bad file logs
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
    # file row only shows in file mode
    block = RightSourceBlockWidget()
    block.show()
    assert not block.file_row.isVisible()
    block.radio_file.setChecked(True)
    assert block.file_row.isVisible()


def edit_cell(app, block, row, column, text):
    block.table.item(row, column).setText(text)
    app.processEvents()  # the change is applied after the signal returns


def test_source_block_cell_editing(app):
    # double click edit changes time and text
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 2, "a"), line(5, 7, "b")])
    assert block.table.editTriggers() & block.table.EditTrigger.DoubleClicked
    edit_cell(app, block, 1, 1, "00:09.50")
    edit_cell(app, block, 1, 2, "new text")
    assert [(l.start, l.end, l.text) for l in block.lines()][1] == (5, 9.5, "new text")
    assert block.table.item(1, 1).text() == "00:09.50"
    # cell edit start past the end carries the line
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 2, "a")])
    edit_cell(app, block, 0, 0, "00:10")
    assert (block.lines()[0].start, block.lines()[0].end) == (10, 12)
    # bad cell edit is reverted and logged
    block = RightSourceBlockWidget()
    messages = []
    block.log_message.connect(messages.append)
    block.set_lines([line(1, 2, "a")])
    edit_cell(app, block, 0, 0, "oops")
    edit_cell(app, block, 0, 2, "   ")
    assert block.lines()[0] == line(1, 2, "a") and len(messages) == 2
    assert block.table.item(0, 0).text() == "00:01.00" and block.table.item(0, 2).text() == "a"
    # multi row text survives a cell round trip
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 2, "one\ntwo")])
    edit_cell(app, block, 0, 0, "00:01")
    assert block.lines()[0].text == "one\ntwo"


# ---- edit block ----
def times(block):
    return block.time_start.time().msecsSinceStartOfDay() / 1000, block.time_end.time().msecsSinceStartOfDay() / 1000


def test_edit_block_times(app):
    # edit end is sent with its row
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append((row, l)))
    block.set_line(line(1, 3, "hi"), 4)
    block.set_time("end", 5.0)
    assert got[-1][0] == 4 and (got[-1][1].start, got[-1][1].end) == (1, 5)
    # moving the start past the end moves the whole line
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(1, 3, "hi"), 0)  # 2 s long
    block.set_time("start", 10.0)
    assert (got[-1].start, got[-1].end) == (10, 12) and times(block) == (10, 12)
    # an end before the start is pushed to the minimum
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(5, 8, "hi"), 0)
    block.set_time("end", 2.0)
    assert got[-1].start == 5 and got[-1].end == pytest.approx(5 + svc.MIN_DURATION)
    # update button takes typed text in the time box
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(1, 9, "a"), 0)
    block.time_start.lineEdit().setText("00:00:04.000")
    block.btn_update.click()
    assert got and got[-1].start == 4.0


def test_edit_block_text(app):
    # edit block text and disabled without a line
    block = RightEditBlockWidget()
    assert not block.txt_text.isEnabled() and not block.time_start.isEnabled()
    got = []
    block.line_edited.connect(lambda row, l: got.append((row, l)))
    block.set_line(line(0, 1, "a"), 2)
    # 12092026 Single-line input: simulate the user typing
    block.txt_text.setText("two rows")
    block.txt_text.textEdited.emit("two rows")
    assert got[-1][0] == 2 and got[-1][1].text == "two rows"
    # edit block shows a multiline text on one line without rewriting it
    block = RightEditBlockWidget()
    got = []
    block.line_edited.connect(lambda row, l: got.append(l))
    block.set_line(line(0, 1, "a\nb"), 0)
    assert block.txt_text.text() == "a b" and not got
    # fixing a typo keeps the word times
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


# ---- style block ----
def test_style_block_and_hint(app):
    # style block reads back what was set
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
    # background is off by default and read back when set
    block = RightStyleBlockWidget()
    changes = []
    block.style_changed.connect(lambda: changes.append(1))
    assert block.style().bg_opacity == 0 and block.lbl_bg.text() == "Off"
    block.slider_bg.setValue(60)
    block.btn_bg.set_color("#112233", notify=True)
    style = block.style()
    assert style.bg_opacity == 60 and style.bg_color == "#112233" and len(changes) == 2
    assert block.lbl_bg.text() == "60%"
    # set style shows the background without a signal
    block = RightStyleBlockWidget()
    changes = []
    block.style_changed.connect(lambda: changes.append(1))
    block.set_style(svc.SubtitleStyle(bg_color="#ff0000", bg_opacity=40))
    assert block.slider_bg.value() == 40 and block.btn_bg.color().name() == "#ff0000" and not changes
    # picking a background color turns the box on when it was off
    block = RightStyleBlockWidget()
    changes = []
    block.style_changed.connect(lambda: changes.append(1))
    block.btn_bg.set_color("#34c759", notify=True)
    assert block.slider_bg.value() == 70 and block.style().bg_opacity == 70 and changes
    block.slider_bg.setValue(30)
    block.btn_bg.set_color("#ff0000", notify=True)
    assert block.slider_bg.value() == 30  # an opacity the user chose is kept
    # auto caption hint is read trimmed and cleared on reset
    from app.ui.components.subtitle.right_auto_caption_widget import AutoCaptionWidget
    widget = AutoCaptionWidget()
    widget.txt_hint.setText("  Aeon Bình Tân ")
    assert widget.hint() == "Aeon Bình Tân"
    widget.reset_ui()
    assert widget.hint() == ""


# ---- drag preview ----
def test_preview_item_position_and_drag(app):
    # preview is placed at the style position and reports a drag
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
    # preview cannot be dragged out of the frame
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


def test_tab_registration_guards_and_reset(window):
    # tab is registered and gets the log console
    index = window.tabs.indexOf(window.subtitle_tab)
    assert index >= 0
    window.tabs.setCurrentIndex(index)
    assert window.log_group.parent() is not None
    assert window.subtitle_tab.log_slot.indexOf(window.log_group) >= 0
    # apply without a video or lines only logs
    tab = window.subtitle_tab
    messages = []
    tab.log_message.connect(messages.append)
    tab.on_apply()
    assert "select a video" in messages[-1] and tab.worker is None
    tab.current_video_path = "x.mp4"
    tab.on_apply()
    assert "at least one" in messages[-1] and tab.worker is None
    # new video resets the subtitle tab
    tab = window.subtitle_tab
    tab.right_layout.source_block.set_lines([line(0, 1, "a")])
    window.reset_workspace()
    assert tab.right_layout.source_block.lines() == []


def test_adding_and_editing_lines_in_the_tab(window):
    # adding a line puts it at the playhead
    tab = window.subtitle_tab
    block = tab.right_layout.source_block
    tab.current_video_path = "x.mp4"
    block.set_lines([line(0, 2, "a"), line(2, 4, "b"), line(4, 6, "c")])
    tab.on_add_line()  # the playhead is at 0, under "a"
    new = [l for l in block.lines() if l.text not in ("a", "b", "c")]
    assert len(new) == 1 and (new[0].start, new[0].end) == (0, 2) and block.selected_row() == 0
    window.reset_workspace()
    # new lines appear above the selected one and change nothing else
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
    window.reset_workspace()
    # editing after the selection moved still changes the right line
    tab = window.subtitle_tab
    block = tab.right_layout.source_block
    block.set_lines([line(0, 2, "a"), line(5, 7, "b")], 0)
    edit = tab.right_layout.edit_block
    block.select_row(1)  # the edit block now belongs to row 1
    edit.set_line(block.lines()[0], 0)  # a late edit still carrying row 0
    edit.set_time("end", 3.0)
    assert [(l.start, l.end) for l in block.lines()] == [(0, 3), (5, 7)]


# ---- project file ----
def test_project_file(window, tmp_path):
    # state round trip through the tab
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
    window.reset_workspace()
    # project json keeps the subtitles and loads them back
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
    window.reset_workspace()
    # project json without subtitles has no key
    import json
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    window.selected_video_path = str(video)
    window.save_project_state()
    assert "subtitles" not in json.loads((tmp_path / "clip.json").read_text(encoding="utf-8"))
    window.reset_workspace()
    # old project file without the key loads fine
    import json
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    (tmp_path / "clip.json").write_text(json.dumps({"video_path": str(video)}), encoding="utf-8")
    window.load_project_state(str(video))
    assert window.subtitle_tab.right_layout.source_block.lines() == []
    window.reset_workspace()
    # old project lines without a style all get the saved default
    tab = window.subtitle_tab
    tab.set_state({"lines": [{"start": 0, "end": 1, "text": "a"}, {"start": 1, "end": 2, "text": "b"}],
                   "style": {"color": "#123456"}})
    assert [l.style.color for l in tab.right_layout.source_block.lines()] == ["#123456", "#123456"]


def test_auto_save_timer(window):
    # edits ask for a save after a pause but loading and reset do not
    tab = window.subtitle_tab
    tab.right_layout.source_block.add_line(line(0, 1, "a"))
    assert tab._save_timer.isActive()
    tab._save_timer.stop()
    tab.set_state({"lines": [{"start": 0, "end": 1, "text": "x"}], "style": {}})
    assert not tab._save_timer.isActive()
    tab.right_layout.source_block.add_line(line(5, 6, "b"))
    tab.reset_ui()
    assert not tab._save_timer.isActive() and tab.right_layout.source_block.lines() == []
    window.reset_workspace()
    # save timer fires the signal
    tab = window.subtitle_tab
    fired = []
    tab.auto_save_needed.connect(lambda: fired.append(1))
    tab._save_timer.setInterval(1)
    tab.request_save()
    from tests.helpers import wait_until
    wait_until(lambda: fired, timeout=5)


# ---- sample preview ----
def preview_state(window):
    tab = window.subtitle_tab
    tab.current_video_path = "x.mp4"
    tab.left_layout.video_player_widget.video_item.setSize(__import__("PyQt6.QtCore", fromlist=["QSizeF"]).QSizeF(640, 360))
    return tab


def test_sample_preview_visibility(window):
    # no sample text after loading a project
    tab = preview_state(window)
    tab.set_state({"lines": [{"start": 5, "end": 6, "text": "x"}], "style": {}})  # selected row 0, playhead at 0
    tab.refresh_preview()
    assert not tab.preview.isVisible()
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.refresh_preview()
    assert not tab.preview.isVisible()
    window.reset_workspace()
    # new line shows and clicking a row shows but loading hides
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


# ---- a style for each line ----
def _two_lines_tab(window):
    tab = window.subtitle_tab
    tab.right_layout.source_block.set_lines([line(0, 5, "một"), line(0, 5, "hai")], 0)
    return tab


def test_each_line_has_its_own_style(window):
    # changing the style only changes the selected line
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
    window.reset_workspace()
    # a new line starts with the look on screen and does not change the others
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.btn_color.set_color("#00ff00", notify=True)
    tab.current_video_path = "x.mp4"
    tab.on_add_line()
    colors = {l.text: l.style.color for l in block.lines()}
    assert colors["một"] == "#00ff00" and colors["hai"] == "#FFFFFF"  # the others are untouched
    new_line = [l for l in block.lines() if l.text not in ("một", "hai")]
    assert len(new_line) == 1 and new_line[0].style.color == "#00ff00"
    window.reset_workspace()
    # apply to all copies the look but keeps every position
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
    window.reset_workspace()
    # text and time edits keep the line style
    tab = _two_lines_tab(window)
    block, edit = tab.right_layout.source_block, tab.right_layout.edit_block
    tab.right_layout.style_block.btn_color.set_color("#00ff00", notify=True)
    edit.txt_text.setText("mới")
    edit.txt_text.textEdited.emit("mới")
    assert block.lines()[0].text == "mới" and block.lines()[0].style.color == "#00ff00"
    window.reset_workspace()
    # dragging a shown line selects it and moves only that line
    tab = _two_lines_tab(window)
    block = tab.right_layout.source_block
    tab._preview_rows = [0, 1]
    tab.on_preview_moved(1, 0.3, 0.4)
    assert block.selected_row() == 1
    first, second = block.lines()
    assert (second.style.pos_x, second.style.pos_y) == (0.3, 0.4) and first.style.pos_y != 0.4


def test_word_by_word_applies_to_every_line(window):
    # word by word and its color apply to every line
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.chk_highlight.setChecked(True)  # with line 1 selected
    assert [l.style.highlight for l in block.lines()] == [True, True]
    style_block.btn_highlight.set_color("#ff00ff", notify=True)
    assert [l.style.highlight_color for l in block.lines()] == ["#ff00ff", "#ff00ff"]
    style_block.chk_highlight.setChecked(False)
    assert [l.style.highlight for l in block.lines()] == [False, False]
    window.reset_workspace()
    # word by word does not touch the other looks of the lines
    tab = _two_lines_tab(window)
    block, style_block = tab.right_layout.source_block, tab.right_layout.style_block
    style_block.btn_color.set_color("#00ff00", notify=True)  # line 1 green
    block.select_row(1)
    style_block.chk_highlight.setChecked(True)
    first, second = block.lines()
    assert first.style.color == "#00ff00" and second.style.color != "#00ff00"
    assert first.style.highlight and second.style.highlight
    window.reset_workspace()
    # new lines follow the highlight choice
    tab = _two_lines_tab(window)
    tab.right_layout.style_block.chk_highlight.setChecked(True)
    tab.current_video_path = "x.mp4"
    tab.on_add_line()
    assert all(l.style.highlight for l in tab.right_layout.source_block.lines())


def test_rows_stay_in_the_users_order(app):
    # dragging a row moves the whole line
    block = RightSourceBlockWidget()
    words = (svc.SubtitleWord(4.0, 5.0, "c"),)
    block.set_lines([line(0, 1, "a"), line(2, 3, "b"), svc.SubtitleLine(4, 5, "c", words)], 2)
    block.table.row_moved.emit(2, 0)
    assert [(l.start, l.end, l.text) for l in block.lines()] == [(4, 5, "c"), (0, 1, "a"), (2, 3, "b")]
    assert block.lines()[0].words == words and block.selected_row() == 0
    # changing a start time keeps the row where it is
    block = RightSourceBlockWidget()
    block.set_lines([line(0, 1, "a"), line(2, 3, "b")], 0)
    block.update_line(0, svc.retime(block.lines()[0], "start", 8.0))
    assert [l.text for l in block.lines()] == ["a", "b"] and block.selected_row() == 0
