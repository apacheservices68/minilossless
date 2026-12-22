# Author: Banh Vinh (@apacheservices68)
"""12222026 Undo and redo on every page of v2."""
import json
import os

import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

from app.services import face_follow_service as follow
from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.page_undo import changed_paths
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg
CUT, WATERMARK, AUDIO, CROP, RESIZE, SUBTITLE, KEYFRAMES = range(7)


@pytest.fixture
def window(app, tmp_path):
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    window.set_active_video(make_keyframe_video(tmp_path / "clip.mp4"))
    wait_until(lambda: window.engine.player.duration() > 0)
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


@pytest.fixture
def clock(window):
    """Every step is far away in time from the one before, unless a test says otherwise."""
    now = [0.0]
    for undo in window.page_undo:
        undo.history._clock = lambda: now[0]
    return now


def do(app, clock, action):
    clock[0] += 10
    action()
    for _round in range(3):
        app.processEvents()


def walk(app, window, clock, index, actions, read):
    """Do the actions, undo them all, redo them all; the states must be the same on the way back and forth."""
    window.tabs.setCurrentIndex(index)
    undo = window.page_undo[index]
    states = [read()]
    for action in actions:
        do(app, clock, action)
        states.append(read())
        assert states[-1] != states[-2], f"step {len(states) - 1} changed nothing"
    for state in states[-2::-1]:
        do(app, clock, undo.undo)
        assert read() == state
    do(app, clock, undo.undo)
    assert read() == states[0] and "Nothing to undo." in window.log_output.toPlainText()
    for state in states[1:]:
        do(app, clock, undo.redo)
        assert read() == state
    do(app, clock, undo.redo)
    assert read() == states[-1]


def add_segment(panel, start, end, add):
    panel.txt_manual_start.setText(start)
    panel.txt_manual_end.setText(end)
    add()


def test_cut(app, window, clock):
    tab = window.basic_tab
    segments, tracks = tab.segments_widget, tab.track_control_widget

    def add(start, end):
        return lambda: add_segment(segments, start, end, tab.add_segment_action)

    def delete_first():
        segments.table_segments.selectRow(0)
        tab.delete_segment_action()

    walk(app, window, clock, CUT, [
        add("00:00:00.000", "00:00:01.000"), add("00:00:01.500", "00:00:02.000"),
        lambda: tab.resize_segment(0, 0.2, 1.0), delete_first,
        tracks.btn_toggle_audio.click, segments.smart_cut_checkbox.click, lambda: tab.txt_watermark.setText("Hi"),
        lambda: tab.spin_min_silence.setValue(2), lambda: tab.on_silence_found([{"start": 0.0, "end": 0.5}]),
    ], lambda: (json.dumps(tab.segments), segments.table_segments.rowCount(), len(tab.segment_timeline.segments),
                tracks.is_audio_discarded, segments.smart_cut_checkbox.isChecked(), tab.txt_watermark.text(),
                tab.spin_min_silence.value()))


def test_undo_is_saved_in_the_project_file(app, window, clock):
    tab = window.basic_tab
    do(app, clock, lambda: add_segment(tab.segments_widget, "0", "1", tab.add_segment_action))
    path = os.path.splitext(window.selected_video_path)[0] + ".json"
    assert len(json.load(open(path, encoding="utf-8"))["basic_cut"]["cuts"]) == 1
    do(app, clock, window.page_undo[CUT].undo)
    assert json.load(open(path, encoding="utf-8"))["basic_cut"]["cuts"] == []


def test_watermark(app, window, clock):
    tab = window.advance_tab
    editor, filters = tab.text_editor_widget, tab.ai_filters_widget

    def move():
        tab.overlay_items[0].setPos(5, 9)
        tab.on_overlay_item_changed(tab.overlay_items[0])

    def read():
        state = tab.get_state()
        return json.dumps([state["texts"], state["images"], state["ai_filters"]]), editor.count()

    walk(app, window, clock, WATERMARK, [
        tab.add_new_text_overlay, lambda: editor.spin_font_size.setValue(60), move, tab.add_new_text_overlay,
        filters.chk_face_blur.click, lambda: filters.spin_face_blur_strength.setValue(33), tab.delete_selected_text,
    ], read)


def test_audio(app, window, clock):
    tab = window.audio_tab
    manager, mute = tab.segment_manager, tab.mute_controls

    def delete():
        manager.table_segments.selectRow(0)
        manager.delete_selected_segment()

    walk(app, window, clock, AUDIO, [
        lambda: add_segment(manager, "00:00:00.000", "00:00:01.000", manager.add_segment), delete,
        mute.smart_mute_checkbox.click, lambda: mute.threshold_slider.setValue(400), mute.mute_all_checkbox.click,
        lambda: tab.volume.slider.setValue(50), lambda: tab.volume.cb_target.setCurrentIndex(2),
        tab.audio_fix.rb_replace.click,
    ], lambda: (json.dumps(tab.get_state()), tab.volume.spin.value(), tab.volume.slider.value(), tab.volume.target,
                tab.audio_fix.mode, tab.audio_fix.rb_prevent.isChecked(), mute.ai_controls_widget.isVisible()))


def test_crop(app, window, clock):
    tab = window.crop_tab
    right = tab.right_layout
    walk(app, window, clock, CROP, [
        right.ratio_buttons["9:16"].click, right.place_buttons["left"].click, right.ratio_buttons["1:1"].click,
        lambda: right.width_spinbox.setValue(40), right.ratio_buttons["free"].click, right.reset_button.click,
    ], lambda: (tab.overlay_widget.crop_rect.getRect(), tab.overlay_widget.ratio, right.pos_x_spinbox.value(),
                right.preview.lbl_size.text(), [b.isChecked() for b in right.ratio_buttons.values()]))


def test_a_drag_of_the_crop_box_is_one_step(app, window, clock):
    window.tabs.setCurrentIndex(CROP)
    app.processEvents()
    overlay, undo = window.crop_tab.overlay_widget, window.page_undo[CROP]
    before = overlay.crop_rect
    middle = QPoint(overlay.width() // 2, overlay.height() // 2)
    QTest.mousePress(overlay, Qt.MouseButton.LeftButton, pos=middle)
    for step in range(1, 8):
        QTest.mouseMove(overlay, middle + QPoint(6 * step, 0))
    QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=middle + QPoint(42, 0))
    app.processEvents()
    assert overlay.crop_rect != before
    undo.undo()
    assert overlay.crop_rect == before


def test_crop_that_follows_a_face(app, window, clock, monkeypatch):
    monkeypatch.setattr(follow, "scan_faces", lambda *_args, **_options: (
        (i / 10, [follow.Sample(i / 10, 30 + 2 * i, 36, 10, 10, 0)]) for i in range(30)))
    window.tabs.setCurrentIndex(CROP)
    tab, undo = window.crop_tab, window.page_undo[CROP]
    right = tab.right_layout
    do(app, clock, right.ratio_buttons["1:1"].click)
    do(app, clock, lambda: right.width_spinbox.setValue(40))
    still = tab.overlay_widget.crop_rect
    do(app, clock, right.follow_button.click)
    wait_until(lambda: tab.follow.active)
    do(app, clock, lambda: None)
    do(app, clock, lambda: right.width_spinbox.setValue(30))
    window.engine.player.setPosition(2000)  # the camera moves the box: no step
    wait_until(lambda: window.engine.player.position() >= 1900)
    do(app, clock, undo.undo)
    assert tab.follow.active and tab.follow.camera.size == (40, 40) and right.follow_button.isChecked()
    do(app, clock, undo.undo)
    assert not tab.follow.active and tab.overlay_widget.crop_rect == still and not right.follow_button.isChecked()
    do(app, clock, undo.redo)
    do(app, clock, undo.redo)
    assert tab.follow.active and tab.follow.camera.size == (30, 30)


def test_resize(app, window, clock):
    tab = window.resize_tab
    right = tab.right_layout
    resize, speed, rotate = right.resize_block, right.speed_block, right.rotate_block
    walk(app, window, clock, RESIZE, [
        lambda: resize.width_spinbox.setValue(100), resize.keep_aspect_ratio_checkbox.click,
        lambda: resize.height_spinbox.setValue(99), lambda: rotate.rotate_options_dropdown.setCurrentIndex(1),
        rotate.preview_button.click, lambda: speed.video_slider.setValue(speed.video_slider.maximum()),
        speed.rb_slow.click, speed.chk_audio.click, lambda: speed.audio_slider.setValue(speed.audio_slider.minimum()),
        speed.rb_fps_manual.click, lambda: right.cut_block.spin_keep.setValue(1.5),
        lambda: right.stabilize_block.cb_level.setCurrentIndex(0),
    ], lambda: (resize.get_values(), resize.keep_aspect_ratio_checkbox.isChecked(), rotate.get_values(),
                tab.previewed_rotation, speed.options(), speed.lbl_audio.text(), right.cut_block.keep(),
                right.stabilize_block.level))


def test_subtitle(app, window, clock):
    tab = window.subtitle_tab
    source, style, edit = tab.right_layout.source_block, tab.right_layout.style_block, tab.right_layout.edit_block
    walk(app, window, clock, SUBTITLE, [
        tab.on_add_line, lambda: edit._commit_text("Hello there"), lambda: style.spin_size.setValue(style.spin_size.value() + 1),
        lambda: tab.on_preview_moved(0, 0.3, 0.4) if tab._preview_rows else style.set_position(0.3, 0.4, notify=True),
        tab.on_add_line, source.remove_selected, source.clear,
    ], lambda: (json.dumps(tab.get_state()), source.table.rowCount()))


def test_typing_is_one_step_and_two_deletes_are_two(app, window, clock):
    tab, undo = window.subtitle_tab, window.page_undo[SUBTITLE]
    window.tabs.setCurrentIndex(SUBTITLE)
    source, edit = tab.right_layout.source_block, tab.right_layout.edit_block
    do(app, clock, tab.on_add_line)
    first = source.lines()[0].text
    clock[0] += 10
    edit.txt_text.selectAll()
    for letter in "many words":
        clock[0] += 0.2
        QTest.keyClicks(edit.txt_text, letter)
        app.processEvents()
    assert source.lines()[0].text == "many words"
    # Ctrl+Z while the text field has the focus: the page, not the letters
    window.activateWindow()
    edit.txt_text.setFocus()
    app.processEvents()
    QTest.keyClick(edit.txt_text, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    app.processEvents()
    assert source.lines()[0].text == first
    do(app, clock, tab.on_add_line)
    clock[0] += 10
    for _count in range(2):
        source.select_row(0)
        source.remove_selected()
        app.processEvents()
    assert not source.lines()
    undo.undo()
    assert len(source.lines()) == 1
    undo.undo()
    assert len(source.lines()) == 2


def test_the_keys_belong_to_the_open_page(app, window, clock):
    window.activateWindow()
    window.tabs.setCurrentIndex(RESIZE)
    spin = window.resize_tab.right_layout.cut_block.spin_keep
    old = spin.value()
    do(app, clock, lambda: spin.setValue(old + 1))
    window.tabs.setCurrentIndex(CROP)
    app.processEvents()
    QTest.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert spin.value() == old + 1
    window.tabs.setCurrentIndex(RESIZE)
    spin.setFocus()
    app.processEvents()
    QTest.keyClick(spin, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert spin.value() == old
    QTest.keyClick(spin, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert spin.value() == old + 1


def test_the_marks_keep_the_undo_of_their_own_typing(app, window, clock):
    """The Start and End fields are only a note until Add is pressed."""
    window.activateWindow()
    tab = window.basic_tab
    do(app, clock, lambda: add_segment(tab.segments_widget, "0", "1", tab.add_segment_action))
    field = tab.segments_widget.txt_manual_start
    field.clear()
    field.setFocus()
    app.processEvents()
    QTest.keyClicks(field, "00")
    QTest.keyClick(field, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert field.text() == "" and len(tab.segments) == 1


def test_another_video_starts_a_new_history(app, window, clock, tmp_path):
    do(app, clock, lambda: window.basic_tab.txt_watermark.setText("x"))
    do(app, clock, window.crop_tab.right_layout.ratio_buttons["1:1"].click)
    window.set_active_video(make_keyframe_video(tmp_path / "other.mp4"))
    for _round in range(5):
        app.processEvents()
    for undo in window.page_undo:
        state = undo.read()
        undo.undo()
        assert undo.read() == state
        assert not undo.history._earlier


def test_every_edit_menu_starts_with_undo_and_redo(window):
    for index in range(7):
        window.tabs.setCurrentIndex(index)
        texts = [action.text().split("\t")[0] for action in window.edit_menu.actions()]
        assert texts[:3] == ["Undo", "Redo", ""], index


def test_changed_paths():
    assert changed_paths({"a": 1, "b": [1, 2]}, {"a": 1, "b": [1, 3]}) == {("b", 1)}
    assert changed_paths({"b": [1]}, {"b": [1, 2]}) == {None}
    assert changed_paths({"b": [{"w": [1]}]}, {"b": [{"w": [1, 2]}]}) == {("b", 0, "w")}
    assert changed_paths({"b": [1]}, {"b": [1]}) == set()
