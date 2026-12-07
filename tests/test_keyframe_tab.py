# Author: Banh Vinh (@apacheservices68)
"""Keyframe tab: the bar, the blocks and the controller that turns edits into keyframes."""
import json

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QColor, QImage
from app.ui.components.safe_media_player import SafeMediaPlayer
from PyQt6.QtTest import QTest

from app.services import keyframe_service as kf
from app.ui.components.keyframe.keyframe_bar_widget import MARGIN, KeyframeBar
from app.ui.components.keyframe.right_keyframes_block_widget import RightKeyframesBlockWidget
from app.ui.components.keyframe.right_layers_block_widget import RightLayersBlockWidget
from app.ui.main_window import MainWindow


# ---- bar ----
def test_bar_maps_pixels_and_milliseconds_both_ways(app):
    bar = KeyframeBar()
    bar.resize(212, 40)
    bar.set_data(10000, [0, 5, 10], 0)
    assert bar.x_of(0) == MARGIN and bar.x_of(10) == 212 - MARGIN and bar.x_of(5) == pytest.approx(106)
    assert bar.ms_at(106) == pytest.approx(5000, abs=60) and bar.ms_at(-50) == 0 and bar.ms_at(9999) == 10000


def test_bar_click_seeks_and_snaps_to_a_diamond(app):
    bar = KeyframeBar()
    bar.resize(412, 40)
    bar.set_data(10000, [2.5], 0)
    got = []
    bar.seek_requested.connect(got.append)
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(int(bar.x_of(2.5)) + 3, 20))
    assert got[-1] == 2500  # close enough to the diamond: its exact time
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(int(bar.x_of(8)), 20))
    assert got[-1] == pytest.approx(8000, abs=60)


def test_bar_paints_without_error_with_and_without_a_layer(app):
    bar = KeyframeBar()
    bar.resize(300, 40)
    bar.set_data(5000, [1, 2], 1000, 0.5, 3.0)
    bar.grab()
    bar.set_data(0, [], 0, has_layer=False)
    bar.grab()


# ---- layers block ----
def test_layers_block_buttons_follow_the_selection(app):
    block = RightLayersBlockWidget()
    assert not block.btn_delete.isEnabled()
    block.set_labels(["a", "b", "c"], 0)
    assert block.btn_delete.isEnabled() and not block.btn_up.isEnabled() and block.btn_down.isEnabled()
    block.select_row(2)
    assert block.btn_up.isEnabled() and not block.btn_down.isEnabled()
    got = []
    block.move_requested.connect(got.append)
    block.btn_up.click()
    assert got == [-1]


# ---- keyframes block ----
def test_keyframes_block_toggle_button_reflects_the_playhead(app):
    block = RightKeyframesBlockWidget()
    layer = kf.new_text_layer(0, 5, 6)
    kf.set_keyframe(layer, 4, {"x": 9})
    block.set_layer_view(layer, kf.values_at(layer, 2), False, 0, 4, 10000, 2000)
    assert block.btn_toggle.text() == "◆" and block.btn_next.isEnabled() and block.btn_previous.isEnabled()
    block.set_layer_view(layer, kf.values_at(layer, 4), True, 0, None, 10000, 4000)
    assert block.btn_toggle.text() == "◇" and block.btn_toggle.isEnabled() and not block.btn_next.isEnabled()
    single = kf.new_text_layer(0, 1, 1)
    block.set_layer_view(single, kf.values_at(single, 0), True, None, None, 10000, 0)
    assert not block.btn_toggle.isEnabled()  # the last keyframe cannot be deleted


def test_keyframes_block_shows_only_opacity_for_a_picture_and_sends_edits(app):
    block = RightKeyframesBlockWidget()
    block.show()
    picture = kf.new_image_layer(0, "a.png", [0, 0, 10, 0, 10, 10, 0, 10], 0.5)
    block.set_layer_view(picture, kf.values_at(picture, 0), True, None, None, 5000, 0)
    assert block.spins["opacity"].isVisible() and not block.spins["x"].isVisible()
    assert block.spins["opacity"].value() == 50
    got = []
    block.value_edited.connect(lambda name, value: got.append((name, value)))
    block.spins["opacity"].setValue(80)
    assert got == [("opacity", pytest.approx(0.8))]
    got.clear()
    block.set_layer_view(picture, kf.values_at(picture, 0), True, None, None, 5000, 0)  # showing sends nothing
    assert got == []


def test_visibility_range_edits_are_sent(app):
    block = RightKeyframesBlockWidget()
    layer = kf.new_text_layer(1, 0, 0)
    block.set_layer_view(layer, kf.values_at(layer, 1), True, None, None, 10000, 1000)
    got = []
    block.range_changed.connect(lambda start, end: got.append((start, end)))
    block.chk_until_end.setChecked(False)
    assert got[-1][1] is not None and got[-1][0] == pytest.approx(1.0)
    block.chk_until_end.setChecked(True)
    assert got[-1][1] is None


# ---- the tab ----
@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(SafeMediaPlayer, "setSource", lambda player, url: None)
    window = MainWindow()
    yield window
    window.cancel_all_jobs()
    window.reset_workspace()


@pytest.fixture
def tab(window, monkeypatch):
    tab = window.keyframe_tab
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    monkeypatch.setattr(tab, "playhead_seconds", lambda: tab.clock)
    return tab


def at(tab, seconds):
    tab.clock = seconds
    tab.on_playhead_moved()


def drag(tab, layer, **changes):
    """What the user does with the mouse: change the item, then release."""
    item = tab.items[layer.id]
    if "pos" in changes:
        item.setPos(*changes["pos"])
    item.notify_changed()


def test_tab_is_registered_with_the_log_console(window):
    index = window.tabs.indexOf(window.keyframe_tab)
    assert index >= 0
    window.tabs.setCurrentIndex(index)
    assert window.keyframe_tab.log_slot.indexOf(window.log_group) >= 0


def test_adding_text_makes_a_selected_layer_with_one_keyframe(tab):
    at(tab, 1.5)
    tab.add_text_layer()
    layer = tab.layers[0]
    assert layer.kind == kf.KIND_TEXT and layer.start == 1.5 and len(layer.keyframes) == 1
    assert tab.right_layout.layers_block.current_row() == 0 and tab.items[layer.id].scene() is tab.scene
    assert tab.right_layout.keyframes_block.btn_toggle.text() == "◇"  # standing on its first keyframe


def test_moving_a_layer_away_from_its_keyframe_adds_one(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 4)
    drag(tab, layer, pos=(300, 120))
    assert [key.time for key in layer.keyframes] == [0, 4]
    assert layer.keyframes[1].values["x"] == 300 and layer.keyframes[1].values["y"] == 120
    at(tab, 2)  # halfway: the layer is between the two places
    assert tab.items[layer.id].pos().x() == pytest.approx((layer.keyframes[0].values["x"] + 300) / 2)
    assert tab.right_layout.keyframes_block.btn_toggle.text() == "◆"


def test_scrubbing_back_and_forth_moves_the_layer(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 10)
    drag(tab, layer, pos=(500, 400))
    at(tab, 0)
    assert tab.items[layer.id].pos().x() == pytest.approx(layer.keyframes[0].values["x"])
    at(tab, 10)
    assert tab.items[layer.id].pos().x() == pytest.approx(500)
    at(tab, 99)  # held after the last keyframe
    assert tab.items[layer.id].pos().x() == pytest.approx(500)


def test_typing_a_value_makes_a_keyframe_too(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 3)
    tab.right_layout.keyframes_block.spins["opacity"].setValue(25)
    assert kf.keyframe_at(layer, 3) is not None and kf.values_at(layer, 3)["opacity"] == pytest.approx(0.25)
    assert tab.items[layer.id].opacity() == pytest.approx(0.25)


def test_toggle_adds_then_deletes_but_never_the_last(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 5)
    tab.toggle_keyframe()
    assert [key.time for key in layer.keyframes] == [0, 5]
    tab.toggle_keyframe()  # the playhead is on it now
    assert [key.time for key in layer.keyframes] == [0]
    at(tab, 0)
    tab.toggle_keyframe()
    assert len(layer.keyframes) == 1 and len(tab.layers) == 1  # the layer stays


def test_deleting_a_keyframe_keeps_the_layer_and_deleting_the_layer_removes_it(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    item = tab.items[layer.id]
    at(tab, 5)
    tab.toggle_keyframe()
    tab.toggle_keyframe()
    assert layer in tab.layers
    tab.remove_layer()
    assert tab.layers == [] and tab.items == {} and item.scene() is None
    assert tab.right_layout.layers_block.list.count() == 0


def test_visible_window_hides_the_item_outside_it(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    tab.on_range_changed(2.0, 6.0)
    at(tab, 1)
    assert not tab.items[layer.id].isVisible()
    at(tab, 3)
    assert tab.items[layer.id].isVisible()
    at(tab, 6)
    assert not tab.items[layer.id].isVisible()


def test_next_and_previous_keyframe_buttons_seek(tab, monkeypatch):
    tab.add_text_layer()
    layer = tab.layers[0]
    kf.set_keyframe(layer, 4, {"x": 1})
    kf.set_keyframe(layer, 8, {"x": 2})
    seen = []
    monkeypatch.setattr(tab.player, "setPosition", seen.append)
    at(tab, 5)
    tab.go_to_neighbour(1)
    tab.go_to_neighbour(0)
    assert seen == [8000, 4000]


def test_layer_order_and_stacking(tab):
    tab.add_text_layer()
    tab.add_text_layer()
    first, second = tab.layers
    assert tab.items[first.id].zValue() < tab.items[second.id].zValue()
    tab.right_layout.layers_block.select_row(0)
    tab.move_layer(1)
    assert tab.layers == [second, first] and tab.items[second.id].zValue() < tab.items[first.id].zValue()
    assert tab.right_layout.layers_block.current_row() == 1


def test_selecting_in_the_list_selects_the_item_and_shows_its_values(tab):
    tab.add_text_layer()
    tab.add_text_layer()
    tab.right_layout.layers_block.select_row(0, notify=True)
    assert tab.items[tab.layers[0].id].isSelected() and not tab.items[tab.layers[1].id].isSelected()
    assert tab.right_layout.keyframes_block.spins["x"].value() == pytest.approx(
        tab.layers[0].keyframes[0].values["x"])


def test_text_properties_change_the_layer_and_its_label(tab):
    tab.add_text_layer()
    props = tab.right_layout.props_block
    props.txt_text.setText("Hello")
    props.txt_text.textEdited.emit("Hello")
    layer = tab.layers[0]
    assert layer.static["text"] == "Hello" and tab.items[layer.id].toPlainText() == "Hello"
    assert "Hello" in tab.right_layout.layers_block.list.item(0).text()


def test_adding_a_picture_uses_its_corners(tab, tmp_path):
    image = QImage(60, 30, QImage.Format.Format_ARGB32)
    image.fill(QColor("#00ff00"))
    path = tmp_path / "logo.png"
    image.save(str(path))
    assert tab.add_image_from_path(str(path))
    layer = tab.layers[0]
    assert layer.kind == kf.KIND_IMAGE and len(layer.keyframes[0].values) == 9
    at(tab, 2)
    drag(tab, layer)  # released without changing anything: no keyframe
    assert len(layer.keyframes) == 1 and not kf.is_animated(layer)
    tab.items[layer.id].set_quad([QPointF(p.x() + 30, p.y()) for p in tab.items[layer.id].quad()])
    drag(tab, layer)  # reshaped: now it is one
    assert len(layer.keyframes) == 2 and kf.is_animated(layer)


def test_apply_needs_a_video_and_a_layer(tab):
    messages = []
    tab.log_message.connect(messages.append)
    tab.on_apply()
    assert "at least one" in messages[-1] and tab.worker is None
    tab.current_video_path = None
    tab.on_apply()
    assert "select a video" in messages[-1]


# ---- project file ----
def test_state_round_trip_keeps_layers_and_keyframes(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 5)
    drag(tab, layer, pos=(222, 111))
    state = tab.get_state()
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    assert tab.layers == []
    tab.set_state(json.loads(json.dumps(state)))
    assert len(tab.layers) == 1 and [key.time for key in tab.layers[0].keyframes] == [0, 5]
    assert tab.layers[0].id in tab.items and tab.right_layout.layers_block.list.count() == 1


def test_loading_skips_a_layer_whose_picture_is_gone(tab):
    gone = kf.new_image_layer(0, "/no/such.png", [0, 0, 10, 0, 10, 10, 0, 10])
    good = kf.new_text_layer(0, 5, 5)
    messages = []
    tab.log_message.connect(messages.append)
    tab.set_state({"layers": kf.to_data([gone, good])})
    assert [layer.id for layer in tab.layers] == [good.id] and any("/no/such.png" in m for m in messages)


def test_edits_arm_the_save_timer_but_loading_and_reset_do_not(tab):
    tab.add_text_layer()
    assert tab._save_timer.isActive()
    tab._save_timer.stop()
    tab.set_state({"layers": kf.to_data([kf.new_text_layer(0, 1, 1)])})
    assert not tab._save_timer.isActive()
    tab.request_save()
    tab.reset_ui()
    assert not tab._save_timer.isActive() and tab.layers == []


def test_project_json_keeps_the_keyframes_in_their_own_key(window, tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    window.selected_video_path = str(video)
    tab = window.keyframe_tab
    tab.current_video_path = str(video)
    tab.set_state({"layers": kf.to_data([kf.new_text_layer(2, 10, 20, {"text": "Xin chào"})])})
    window.save_project_state()
    saved = json.loads((tmp_path / "clip.json").read_text(encoding="utf-8"))
    assert saved["keyframe_watermarks"]["layers"][0]["static"]["text"] == "Xin chào"
    assert "watermarks" in saved and "advance_overlays" in saved["watermarks"]  # the old keys are untouched
    tab._clear_layers()
    window.load_project_state(str(video))
    assert [layer.static["text"] for layer in tab.layers] == ["Xin chào"]


def test_project_without_keyframes_has_no_key_and_an_old_file_loads(window, tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    window.selected_video_path = str(video)
    window.save_project_state()
    assert "keyframe_watermarks" not in json.loads((tmp_path / "clip.json").read_text(encoding="utf-8"))
    (tmp_path / "old.json").write_text(json.dumps({"video_path": "x"}), encoding="utf-8")
    old = tmp_path / "old.mp4"
    old.write_bytes(b"x")
    window.load_project_state(str(old))
    assert window.keyframe_tab.layers == []


def test_opening_another_video_clears_the_layers(window):
    tab = window.keyframe_tab
    tab.set_state({"layers": kf.to_data([kf.new_text_layer(0, 1, 1)])})
    window.reset_workspace()
    assert tab.layers == [] and tab.items == {}


# ---- delete from the playhead on ----
def test_delete_in_the_middle_cuts_the_layer_at_the_playhead(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 5)
    tab.toggle_keyframe()  # a keyframe at 5 s, as the user does before deleting
    tab.delete_layer()
    assert layer in tab.layers and layer.end == 5 and len(layer.keyframes) == 2
    item = tab.items[layer.id]
    at(tab, 3)
    assert item.isVisible()  # from the first keyframe up to the cut it still shows
    at(tab, 4.9)
    assert item.isVisible()
    at(tab, 5)
    assert not item.isVisible()  # and it is gone from the cut on
    at(tab, 8)
    assert not item.isVisible()
    assert tab.right_layout.keyframes_block.chk_until_end.isChecked() is False


def test_delete_before_the_start_or_after_the_cut_removes_the_whole_layer(tab):
    at(tab, 2)
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 1)  # before the layer starts: nothing of it to keep
    tab.delete_layer()
    assert tab.layers == []
    at(tab, 2)
    tab.add_text_layer()
    at(tab, 6)
    tab.delete_layer()  # cut at 6
    assert len(tab.layers) == 1
    at(tab, 9)
    tab.delete_layer()  # already gone here: the layer is removed
    assert tab.layers == []


def test_the_cut_layer_comes_back_when_the_end_is_changed_and_is_saved(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 4)
    tab.delete_layer()
    state = tab.get_state()
    assert state["layers"][0]["end"] == 4
    tab.on_range_changed(0.0, None)  # "until the end" again
    at(tab, 7)
    assert tab.items[layer.id].isVisible()


def test_the_remove_button_always_removes_the_whole_layer(tab):
    tab.add_text_layer()
    at(tab, 6)
    tab.right_layout.layers_block.btn_remove.click()
    assert tab.layers == []


# ---- clicks, jitter and selection ----
def test_a_click_that_moves_nothing_adds_no_keyframe_but_a_move_does(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 4)
    drag(tab, layer)
    assert len(layer.keyframes) == 1
    drag(tab, layer, pos=(400, 300))
    assert [round(key.time, 2) for key in layer.keyframes] == [0, 4]
    drag(tab, layer)  # standing on a keyframe: it is updated, never duplicated
    assert len(layer.keyframes) == 2


def test_next_and_previous_do_not_get_stuck_when_the_player_lands_off_the_keyframe(tab, monkeypatch):
    tab.add_text_layer()
    layer = tab.layers[0]
    kf.set_keyframe(layer, 3.088, {"x": 1})
    kf.set_keyframe(layer, 6.0, {"x": 2})
    seen = []
    monkeypatch.setattr(tab.player, "setPosition", seen.append)
    at(tab, 3.046)  # a frame earlier than the keyframe: the player stopped there after "next"
    tab.go_to_neighbour(1)
    assert seen == [6000]
    seen.clear()
    at(tab, 3.13)  # a frame later
    tab.go_to_neighbour(0)
    assert seen == [0]
    assert kf.keyframe_at(layer, 3.046) is layer.keyframes[1]


def test_loading_selects_the_first_layer_so_its_keyframes_are_on_the_bar(tab):
    a = kf.new_text_layer(0, 5, 5, {"text": "a"})
    kf.set_keyframe(a, 4, {"x": 50})
    kf.set_keyframe(a, 8, {"x": 90})
    b = kf.new_text_layer(1, 9, 9, {"text": "b"})
    tab.set_state({"layers": kf.to_data([a, b])})
    assert tab.right_layout.layers_block.current_row() == 0
    assert tab.right_layout.keyframes_block.bar._times == [0, 4, 8]


def test_the_bar_keeps_its_diamonds_wherever_the_playhead_goes(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 3)
    tab.toggle_keyframe()
    at(tab, 6)
    tab.toggle_keyframe()
    for seconds in (0, 1, 4.5, 7, 99):
        at(tab, seconds)
        assert tab.right_layout.keyframes_block.bar._times == [0, 3, 6]


def test_no_re_encode_note_in_the_keyframe_or_subtitle_tab(window):
    for tab in (window.keyframe_tab, window.subtitle_tab):
        assert not hasattr(tab.right_layout, "lbl_note")


# ---- interpolation select and the export button ----
def test_the_interpolation_select_applies_at_once_and_is_saved(tab):
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 4)
    tab.right_layout.keyframes_block.btn_toggle.click()
    kf.set_keyframe(layer, 8, {"x": 100})
    combo = tab.right_layout.keyframes_block.cb_interpolation
    assert [combo.itemData(i) for i in range(combo.count())] == ["linear", "discrete", "smooth"]
    combo.setCurrentIndex(1)
    combo.activated.emit(1)
    assert layer.interp == "discrete"
    at(tab, 7)
    assert tab.items[layer.id].pos().x() == pytest.approx(kf.values_at(layer, 4)["x"])
    assert tab.get_state()["layers"][0]["interp"] == "discrete"
    tab.set_state(tab.get_state())
    assert combo.currentData() == "discrete"


def test_the_export_button_is_on_the_keyframe_row_and_there_is_no_export_block(tab):
    right = tab.right_layout
    assert right.apply_button is right.keyframes_block.btn_apply
    assert not hasattr(right, "apply_group")


# ---- pixelate ----
def test_adding_a_pixelate_area_keeps_block_size_and_interpolation_and_hides_nothing_else(tab):
    layer = tab.add_pixelate(70, 100, "smooth")
    assert tab.layers == [layer] and layer.static["block_x"] == 70 and layer.interp == "smooth"
    assert tab.right_layout.layers_block.list.item(0).text().startswith("▦")
    block = tab.right_layout.keyframes_block
    assert not block.cb_interpolation.isEnabled() and block.cb_interpolation.currentData() == "smooth"
    props = tab.right_layout.props_block
    assert all(not widget.isHidden() for widget in props.pixelate_widgets)
    assert (props.spin_block_x.value(), props.spin_block_y.value()) == (70, 100)
    assert not props.spin_block_x.isEnabled() and not props.spin_block_y.isEnabled()
    assert props.txt_text.isHidden() and props.lbl_picture.isHidden()
    assert block.spins["w"].isVisible() is not None and not block.spins["w"].isHidden()
    assert block.spins["opacity"].isHidden() and block.spins["font_size"].isHidden()


def test_block_options_are_hidden_for_text_and_the_interpolation_select_is_open(tab):
    tab.add_pixelate(8, 8, "linear")
    tab.add_text_layer()
    props = tab.right_layout.props_block
    assert all(widget.isHidden() for widget in props.pixelate_widgets)
    assert tab.right_layout.keyframes_block.cb_interpolation.isEnabled()


def test_dragging_and_resizing_the_pixelate_area_makes_keyframes(tab):
    layer = tab.add_pixelate(16, 16, "linear")
    item = tab.items[layer.id]
    at(tab, 3)
    start = item.rect_values()
    item.set_rect(start["x"] + 40, start["y"], start["w"] + 60, start["h"])
    tab.on_item_changed(item)
    assert [round(key.time) for key in layer.keyframes] == [0, 3]
    assert layer.keyframes[1].values["w"] == pytest.approx(start["w"] + 60)
    at(tab, 1.5)
    assert item.rect_values()["w"] == pytest.approx(start["w"] + 30)
    tab.on_item_changed(item)  # released without a change here: still nothing new
    assert len(layer.keyframes) == 2


def test_the_pixelate_frame_resizes_from_a_corner_and_shows_its_size(tab):
    from PyQt6.QtCore import QPointF
    layer = tab.add_pixelate(16, 16, "linear")
    item = tab.items[layer.id]
    item.set_rect(100, 100, 200, 100)
    item._corner = 2  # the bottom right corner is being pulled
    item._anchor = QPointF(100, 100)

    class Event:
        def scenePos(self):
            return QPointF(400, 250)

    item.mouseMoveEvent(Event())
    assert item.rect_values() == {"x": 100, "y": 100, "w": 300, "h": 150}
    item.set_rect(0, 0, 1, 1)  # never smaller than a handle
    assert item.rect_values()["w"] >= 8


def test_pixelate_area_typed_values_and_saved_state(tab):
    layer = tab.add_pixelate(30, 40, "discrete")
    at(tab, 2)
    tab.on_value_edited("w", 500)
    assert layer.keyframes[-1].values["w"] == 500
    state = tab.get_state()
    tab.set_state(state)
    back = tab.layers[0]
    assert back.kind == "pixelate" and back.static["block_x"] == 30 and back.interp == "discrete"
    assert tab.items[back.id].rect_values()["w"] == pytest.approx(500)  # the playhead is still at 2 s


def test_the_add_pixelate_button_asks_for_the_options_and_cancel_adds_nothing(tab, monkeypatch):
    from app.ui.components.keyframe import keyframe_tab as module

    class Dialog:
        accept = True

        def __init__(self, parent):
            pass

        def exec(self):
            return Dialog.accept

        def values(self):
            return 5, 6, "discrete"

    monkeypatch.setattr(module, "PixelateDialog", Dialog)
    tab.right_layout.layers_block.btn_add_pixelate.click()
    assert tab.layers[0].static["block_x"] == 5 and tab.layers[0].interp == "discrete"
    Dialog.accept = False
    tab.right_layout.layers_block.btn_add_pixelate.click()
    assert len(tab.layers) == 1


def test_the_real_dialog_gives_its_values(app):
    from app.ui.components.keyframe.pixelate_dialog import PixelateDialog
    dialog = PixelateDialog()
    dialog.spin_x.setValue(70)
    dialog.spin_y.setValue(100)
    dialog.cb_interpolation.setCurrentIndex(2)
    assert dialog.values() == (70, 100, "smooth")
