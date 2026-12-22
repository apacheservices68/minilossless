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
def test_bar(app):
    # bar maps pixels and milliseconds both ways
    bar = KeyframeBar()
    bar.resize(212, 40)
    bar.set_data(10000, [0, 5, 10], 0)
    assert bar.x_of(0) == MARGIN and bar.x_of(10) == 212 - MARGIN and bar.x_of(5) == pytest.approx(106)
    assert bar.ms_at(106) == pytest.approx(5000, abs=60) and bar.ms_at(-50) == 0 and bar.ms_at(9999) == 10000
    # bar click seeks and snaps to a diamond
    bar = KeyframeBar()
    bar.resize(412, 40)
    bar.set_data(10000, [2.5], 0)
    got = []
    bar.seek_requested.connect(got.append)
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(int(bar.x_of(2.5)) + 3, 20))
    assert got[-1] == 2500  # close enough to the diamond: its exact time
    QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(int(bar.x_of(8)), 20))
    assert got[-1] == pytest.approx(8000, abs=60)
    # bar paints without error with and without a layer
    bar = KeyframeBar()
    bar.resize(300, 40)
    bar.set_data(5000, [1, 2], 1000, 0.5, 3.0)
    bar.grab()
    bar.set_data(0, [], 0, has_layer=False)
    bar.grab()


# ---- layers block ----
def test_side_blocks(app):
    # layers block buttons follow the selection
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
    # keyframes block toggle button reflects the playhead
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
    # keyframes block shows only opacity for a picture and sends edits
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
    # visibility range edits are sent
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


def test_tab_registration_and_guards(window, tab):
    # tab is registered with the log console
    index = window.tabs.indexOf(window.keyframe_tab)
    assert index >= 0
    window.tabs.setCurrentIndex(index)
    assert window.keyframe_tab.log_slot.indexOf(window.log_group) >= 0
    # apply needs a video and a layer
    messages = []
    tab.log_message.connect(messages.append)
    tab.on_apply()
    assert "at least one" in messages[-1] and tab.worker is None
    tab.current_video_path = None
    tab.on_apply()
    assert "select a video" in messages[-1]
    # opening another video clears the layers
    tab = window.keyframe_tab
    tab.set_state({"layers": kf.to_data([kf.new_text_layer(0, 1, 1)])})
    window.reset_workspace()
    assert tab.layers == [] and tab.items == {}


def test_adding_layers(tab, tmp_path):
    # adding text makes a selected layer with one keyframe
    at(tab, 1.5)
    tab.add_text_layer()
    layer = tab.layers[0]
    assert layer.kind == kf.KIND_TEXT and layer.start == 1.5 and len(layer.keyframes) == 1
    assert tab.right_layout.layers_block.current_row() == 0 and tab.items[layer.id].scene() is tab.scene
    assert tab.right_layout.keyframes_block.btn_toggle.text() == "◇"  # standing on its first keyframe
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # adding a picture uses its corners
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


def test_editing_makes_keyframes_and_animates(tab):
    # moving a layer away from its keyframe adds one
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 4)
    drag(tab, layer, pos=(300, 120))
    assert [key.time for key in layer.keyframes] == [0, 4]
    assert layer.keyframes[1].values["x"] == 300 and layer.keyframes[1].values["y"] == 120
    at(tab, 2)  # halfway: the layer is between the two places
    assert tab.items[layer.id].pos().x() == pytest.approx((layer.keyframes[0].values["x"] + 300) / 2)
    assert tab.right_layout.keyframes_block.btn_toggle.text() == "◆"
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # scrubbing back and forth moves the layer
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # typing a value makes a keyframe too
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 3)
    tab.right_layout.keyframes_block.spins["opacity"].setValue(25)
    assert kf.keyframe_at(layer, 3) is not None and kf.values_at(layer, 3)["opacity"] == pytest.approx(0.25)
    assert tab.items[layer.id].opacity() == pytest.approx(0.25)
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # a click that moves nothing adds no keyframe but a move does
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 4)
    drag(tab, layer)
    assert len(layer.keyframes) == 1
    drag(tab, layer, pos=(400, 300))
    assert [round(key.time, 2) for key in layer.keyframes] == [0, 4]
    drag(tab, layer)  # standing on a keyframe: it is updated, never duplicated
    assert len(layer.keyframes) == 2


def test_removing_keyframes_and_layers(tab):
    # toggle adds then deletes but never the last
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # deleting a keyframe keeps the layer and deleting the layer removes it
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # the remove button always removes the whole layer
    tab.add_text_layer()
    at(tab, 6)
    tab.right_layout.layers_block.btn_remove.click()
    assert tab.layers == []


def test_jumping_between_keyframes(tab, monkeypatch):
    # next and previous keyframe buttons seek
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # next and previous do not get stuck when the player lands off the keyframe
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # the bar keeps its diamonds wherever the playhead goes
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 3)
    tab.toggle_keyframe()
    at(tab, 6)
    tab.toggle_keyframe()
    for seconds in (0, 1, 4.5, 7, 99):
        at(tab, seconds)
        assert tab.right_layout.keyframes_block.bar._times == [0, 3, 6]


def test_layer_list_order_selection_and_text(tab):
    # layer order and stacking
    tab.add_text_layer()
    tab.add_text_layer()
    first, second = tab.layers
    assert tab.items[first.id].zValue() < tab.items[second.id].zValue()
    tab.right_layout.layers_block.select_row(0)
    tab.move_layer(1)
    assert tab.layers == [second, first] and tab.items[second.id].zValue() < tab.items[first.id].zValue()
    assert tab.right_layout.layers_block.current_row() == 1
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # selecting in the list selects the item and shows its values
    tab.add_text_layer()
    tab.add_text_layer()
    tab.right_layout.layers_block.select_row(0, notify=True)
    assert tab.items[tab.layers[0].id].isSelected() and not tab.items[tab.layers[1].id].isSelected()
    assert tab.right_layout.keyframes_block.spins["x"].value() == pytest.approx(
        tab.layers[0].keyframes[0].values["x"])
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # text properties change the layer and its label
    tab.add_text_layer()
    props = tab.right_layout.props_block
    props.txt_text.setText("Hello")
    props.txt_text.textEdited.emit("Hello")
    layer = tab.layers[0]
    assert layer.static["text"] == "Hello" and tab.items[layer.id].toPlainText() == "Hello"
    assert "Hello" in tab.right_layout.layers_block.list.item(0).text()
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # loading selects the first layer so its keyframes are on the bar
    a = kf.new_text_layer(0, 5, 5, {"text": "a"})
    kf.set_keyframe(a, 4, {"x": 50})
    kf.set_keyframe(a, 8, {"x": 90})
    b = kf.new_text_layer(1, 9, 9, {"text": "b"})
    tab.set_state({"layers": kf.to_data([a, b])})
    assert tab.right_layout.layers_block.current_row() == 0
    assert tab.right_layout.keyframes_block.bar._times == [0, 4, 8]


# ---- project file ----
def test_saved_state(tab):
    # state round trip keeps layers and keyframes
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # loading skips a layer whose picture is gone
    gone = kf.new_image_layer(0, "/no/such.png", [0, 0, 10, 0, 10, 10, 0, 10])
    good = kf.new_text_layer(0, 5, 5)
    messages = []
    tab.log_message.connect(messages.append)
    tab.set_state({"layers": kf.to_data([gone, good])})
    assert [layer.id for layer in tab.layers] == [good.id] and any("/no/such.png" in m for m in messages)
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # edits arm the save timer but loading and reset do not
    tab.add_text_layer()
    assert tab._save_timer.isActive()
    tab._save_timer.stop()
    tab.set_state({"layers": kf.to_data([kf.new_text_layer(0, 1, 1)])})
    assert not tab._save_timer.isActive()
    tab.request_save()
    tab.reset_ui()
    assert not tab._save_timer.isActive() and tab.layers == []


def test_project_file(window, tmp_path):
    # project json keeps the keyframes in their own key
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
    window.reset_workspace()
    # project without keyframes has no key and an old file loads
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


# ---- delete from the playhead on ----
def test_delete_from_the_playhead(tab):
    # delete in the middle cuts the layer at the playhead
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # delete before the start or after the cut removes the whole layer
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # the cut layer comes back when the end is changed and is saved
    tab.add_text_layer()
    layer = tab.layers[0]
    at(tab, 4)
    tab.delete_layer()
    state = tab.get_state()
    assert state["layers"][0]["end"] == 4
    tab.on_range_changed(0.0, None)  # "until the end" again
    at(tab, 7)
    assert tab.items[layer.id].isVisible()
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # visible window hides the item outside it
    tab.add_text_layer()
    layer = tab.layers[0]
    tab.on_range_changed(2.0, 6.0)
    at(tab, 1)
    assert not tab.items[layer.id].isVisible()
    at(tab, 3)
    assert tab.items[layer.id].isVisible()
    at(tab, 6)
    assert not tab.items[layer.id].isVisible()


# ---- interpolation select and the export button ----
def test_interpolation_select(tab):
    # the interpolation select applies at once and is saved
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # block options are hidden for text and the interpolation select is open
    tab.add_pixelate(8, 8, "linear")
    tab.add_text_layer()
    props = tab.right_layout.props_block
    assert all(widget.isHidden() for widget in props.pixelate_widgets)
    assert tab.right_layout.keyframes_block.cb_interpolation.isEnabled()


# ---- pixelate ----


def test_pixelate_area_editing(tab):
    # dragging and resizing the pixelate area makes keyframes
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # the pixelate frame resizes from a corner and shows its size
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
    assert item.rect_values() == {"x": 100, "y": 100, "w": 300, "h": 150, "angle": 0.0}
    item.set_rect(0, 0, 1, 1)  # never smaller than a handle
    assert item.rect_values()["w"] >= 8
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # pixelate area typed values and saved state
    layer = tab.add_pixelate(30, 40, "discrete")
    at(tab, 2)
    tab.on_value_edited("w", 500)
    assert layer.keyframes[-1].values["w"] == 500
    state = tab.get_state()
    tab.set_state(state)
    back = tab.layers[0]
    assert back.kind == "pixelate" and back.static["block_x"] == 30 and back.interp == "discrete"
    assert tab.items[back.id].rect_values()["w"] == pytest.approx(500)  # the playhead is still at 2 s


def test_turning_a_pixelate_area(tab):
    # 12222026 dragging just outside a corner turns it and makes a keyframe
    from PyQt6.QtCore import QPointF, Qt
    layer = tab.add_pixelate(16, 16, "linear")
    item = tab.items[layer.id]
    item.set_rect(100, 100, 200, 100)
    tab.on_item_changed(item)
    assert not tab.right_layout.keyframes_block.spins["angle"].isHidden()
    at(tab, 2)

    class Event:
        def __init__(self, x, y, shift=False):
            self.point, self.shift = QPointF(x, y), shift

        def pos(self):
            return item.mapFromScene(self.point)

        def scenePos(self):
            return self.point

        def button(self):
            return Qt.MouseButton.LeftButton

        def modifiers(self):
            return Qt.KeyboardModifier.ShiftModifier if self.shift else Qt.KeyboardModifier.NoModifier

        def accept(self):
            pass

    assert item.isSelected()
    item.mousePressEvent(Event(320, 210))  # outside the bottom right corner; the centre is (200, 150)
    item.mouseMoveEvent(Event(140, 270))  # a quarter turn clockwise
    assert item.rotation() == pytest.approx(90)
    item.mouseMoveEvent(Event(80, 90))
    item.mouseMoveEvent(Event(260, 30))
    assert item.rotation() == pytest.approx(270)  # keeps counting past 180
    item.mouseMoveEvent(Event(255, 30, shift=True))
    assert item.rotation() % 15 == 0
    item.mouseReleaseEvent(Event(255, 30))
    assert layer.keyframes[-1].time == pytest.approx(2) and layer.keyframes[-1].values["angle"] == item.rotation()
    assert layer.keyframes[0].values["angle"] == 0

    # a turned area is resized along its own sides and the opposite corner stays
    item.set_rect(100, 100, 200, 100, 30)
    fixed = item.mapToScene(QPointF(0, 0))
    target = item.mapToScene(QPointF(260, 140))
    grab = item.mapToScene(QPointF(200, 100))
    item.mousePressEvent(Event(grab.x(), grab.y()))
    item.mouseMoveEvent(Event(target.x(), target.y()))
    values = item.rect_values()
    assert (values["w"], values["h"], values["angle"]) == pytest.approx((260, 140, 30))
    now = item.mapToScene(QPointF(0, 0))
    assert (now.x(), now.y()) == pytest.approx((fixed.x(), fixed.y()))
    item.mouseReleaseEvent(Event(target.x(), target.y()))

    tab.on_value_edited("angle", -12.5)  # typed
    assert item.rotation() == pytest.approx(-12.5)


def test_pixelate_dialog_and_button(tab, monkeypatch, app):
    # the add pixelate button asks for the options and cancel adds nothing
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
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # the real dialog gives its values
    from app.ui.components.keyframe.pixelate_dialog import PixelateDialog
    dialog = PixelateDialog()
    dialog.spin_x.setValue(70)
    dialog.spin_y.setValue(100)
    dialog.cb_interpolation.setCurrentIndex(2)
    assert dialog.values() == (70, 100, "smooth")
    tab.reset_ui()
    tab.current_video_path = "x.mp4"
    tab.clock = 0.0
    # adding a pixelate area keeps block size and interpolation and hides nothing else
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


# ---- 12222026 follow a face ----
class FakeFollowWorker:
    """Stands in for the thread: the test decides when it ends."""

    def __init__(self, path, layer_id, start, end, center, size):
        from unittest.mock import MagicMock
        self.layer_id, self.start_time, self.end_time, self.center = layer_id, start, end, center
        self.progress, self.finished_signal = MagicMock(), MagicMock()
        self.done, self.error, self.keyframes, self.cancelled = False, "", [], False

    def start(self):
        pass

    def wait(self):
        pass

    def deleteLater(self):
        pass

    def isRunning(self):
        return not self.done

    def cancel(self):
        self.cancelled = True


@pytest.fixture
def follow_tab(tab, monkeypatch):
    from app.ui.components.keyframe import keyframe_tab as module
    monkeypatch.setattr(module, "FaceFollowWorker", FakeFollowWorker)
    monkeypatch.setattr(tab, "duration_ms", lambda: 10000)
    tab.messages = []
    tab.log_message.connect(tab.messages.append)
    yield tab
    tab.follow_worker = None


def test_follow_button_puts_keyframes_on_the_area(follow_tab, monkeypatch):
    from app.services import face_follow_service as follow
    tab = follow_tab
    layer = tab.add_pixelate(16, 16, "discrete")
    button = tab.right_layout.props_block.btn_follow
    assert not button.isHidden()
    at(tab, 3)
    button.click()
    worker = tab.follow_worker
    assert (worker.layer_id, worker.start_time, worker.end_time) == (layer.id, 3, 10)
    assert not tab.right_layout.apply_button.isEnabled() and button.text() == "⏹️"
    assert worker in tab.main_window.running_jobs()
    tab.on_apply()  # no export of half a job
    assert tab.worker is None
    tab.on_follow_finished()  # a late signal of an older worker
    assert tab.follow_worker is worker
    worker.keyframes = [kf.Keyframe(3, follow._area(200, 200, 100, 100, 20)),
                        kf.Keyframe(6, follow._area(400, 200, 100, 100, 0))]
    worker.path, worker.done = follow.Path([], 2.5, 7.0), True
    tab.on_follow_finished()
    assert [key.time for key in layer.keyframes] == [0, 3, 6] and layer.interp == "linear"
    assert tab.items[layer.id].rotation() == pytest.approx(20)
    assert tab.follow_worker is None and button.text() == "🙂" and tab.right_layout.apply_button.isEnabled()
    assert any("2.5" in message and "7.0" in message for message in tab.messages)

    # keyframes after the playhead are replaced only when the user agrees
    monkeypatch.setattr(tab.main_window, "ask_yes_no", lambda *_args: False)
    tab.follow_face()
    assert tab.follow_worker is None
    monkeypatch.setattr(tab.main_window, "ask_yes_no", lambda *_args: True)
    tab.follow_face()
    button.click()  # the same button stops it
    assert tab.follow_worker.cancelled
    tab.follow_worker.done, tab.follow_worker.error = True, "stopped"
    tab.on_follow_finished()
    assert [key.time for key in layer.keyframes] == [0, 3, 6] and "stopped" in tab.messages[-1]


def test_follow_needs_a_pixelate_area_and_time_left(follow_tab):
    tab = follow_tab
    tab.follow_face()
    tab.add_text_layer()
    assert tab.right_layout.props_block.btn_follow.isHidden()
    tab.follow_face()
    assert tab.follow_worker is None
    layer = tab.add_pixelate(16, 16, "linear")
    layer.end = 4
    at(tab, 5)
    tab.follow_face()
    assert tab.follow_worker is None
    at(tab, 0)
    tab.follow_face()
    worker = tab.follow_worker
    assert worker.end_time == 4
    tab.reset_ui()  # the video is closed
    assert worker.cancelled and tab.follow_worker is None


# ---- 12222026 undo ----
def test_undo_takes_back_each_kind_of_change(tab):
    messages = []
    tab.log_message.connect(messages.append)
    tab.undo()
    assert messages[-1] == "Nothing to undo."
    layer = tab.add_pixelate(16, 16, "linear")
    before = dict(layer.keyframes[0].values)
    at(tab, 3)
    tab.on_value_edited("angle", 30)
    tab.on_value_edited("x", 5)
    tab.add_text_layer()
    tab.right_layout.layers_block.select_row(0)
    tab.remove_layer()
    assert [item.kind for item in tab.layers] == ["text"]

    tab.undo()  # the removed area is back, below the text and with its item in the preview
    assert [item.kind for item in tab.layers] == ["pixelate", "text"]
    assert tab.layers[0].id == layer.id and tab.items[layer.id].scene() is tab.scene
    tab.undo()  # no text
    tab.undo()  # x
    assert tab.items[layer.id].rotation() == pytest.approx(30)
    assert tab.items[layer.id].pos().x() == pytest.approx(before["x"])
    tab.undo()  # angle: the keyframe at 3 s goes with it
    assert len(tab.layers[0].keyframes) == 1 and tab.items[layer.id].rotation() == 0
    assert tab.selected_layer() is tab.layers[0]
    tab.undo()
    assert tab.layers == [] and tab.items == {}
    tab.undo()
    assert messages[-1] == "Nothing to undo."
    drawn = tab.add_pixelate(16, 16, "linear")  # goes on working after an undo
    drag(tab, drawn, pos=(1, 2))
    tab.undo()
    assert tab.layers[0].keyframes[0].values["x"] != 1


def test_undo_restores_the_keyframes_replaced_by_following(follow_tab, monkeypatch):
    tab = follow_tab
    monkeypatch.setattr(tab.main_window, "ask_yes_no", lambda *_args: True)
    layer = tab.add_pixelate(16, 16, "smooth")
    kf.set_keyframe(layer, 5, {"x": 77})
    tab.request_save()
    old = kf.to_data(tab.layers)
    tab.follow_face()
    worker = tab.follow_worker
    from app.services import face_follow_service as follow
    worker.keyframes = [kf.Keyframe(0, follow._area(200, 200, 100, 100, 20))]
    worker.path, worker.done = follow.Path(), True
    tab.on_follow_finished()
    assert kf.to_data(tab.layers) != old
    tab.undo()
    assert kf.to_data(tab.layers) == old and tab.layers[0].interp == "smooth"


def test_undo_does_not_cross_projects(tab):
    tab.add_text_layer()
    state = tab.get_state()
    tab.set_state(state)
    tab.undo()
    assert len(tab.layers) == 1
    tab.reset_ui()
    tab.undo()
    assert tab.layers == []


def test_ctrl_z_works_from_the_fields_too(tab, window, app):
    window.tabs.setCurrentWidget(tab)
    window.show()
    window.activateWindow()
    app.processEvents()
    tab.add_pixelate(16, 16, "linear")
    spin = tab.right_layout.keyframes_block.spins["x"]
    for target in (spin, tab):
        tab.on_value_edited("x", 5)
        target.setFocus()
        QTest.keyClick(target, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        app.processEvents()
        assert tab.layers[0].keyframes[0].values["x"] != 5, target
        QTest.keyClick(target, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        app.processEvents()
        assert tab.layers[0].keyframes[0].values["x"] == 5, target
        tab.undo()
    window.tabs.setCurrentIndex(0)  # another tab: its layers stay as they are
    tab.on_value_edited("x", 5)
    QTest.keyClick(window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    app.processEvents()
    assert tab.layers[0].keyframes[0].values["x"] == 5
    window.hide()
