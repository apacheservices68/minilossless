# Author: Banh Vinh (@apacheservices68)
import math

import pytest
from PyQt6.QtCore import QPointF, QRectF, QSizeF, Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog, QGraphicsScene, QLabel, QMessageBox

from app.services import image_validation
from app.services.overlay_renderer import render_overlay_image
from app.ui.advance_watermark_tab import AdvanceWatermarkTab
from app.ui.overlay import quad_geometry as geometry
from app.ui.overlay.image_overlay_item import ImageOverlayItem
from app.ui.overlay.transform_box import BODY, CORNER, EDGE, ROTATE, Hit

NO_KEYS = Qt.KeyboardModifier.NoModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
CTRL = Qt.KeyboardModifier.ControlModifier


def make_png(tmp_path, name="logo.png", width=100, height=50, color="red"):
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(color))
    path = tmp_path / name
    assert image.save(str(path))
    return str(path)


def size(quad):
    return geometry.length(quad[1] - quad[0]), geometry.length(quad[3] - quad[0])


def test_quad_geometry():
    # quad validity
    assert geometry.is_valid(geometry.rect_quad(0, 0, 100, 50))
    mirrored = [QPointF(100, 0), QPointF(0, 0), QPointF(0, 50), QPointF(100, 50)]
    assert not geometry.is_valid(mirrored)
    bow_tie = [QPointF(0, 0), QPointF(100, 50), QPointF(100, 0), QPointF(0, 50)]
    assert not geometry.is_valid(bow_tie)
    assert not geometry.is_valid(geometry.rect_quad(0, 0, 3, 50))
    # rotation keeps the size
    quad = geometry.rect_quad(10, 20, 100, 50)
    turned = geometry.rotate(quad, geometry.centroid(quad), math.pi / 2)
    assert size(turned) == pytest.approx((100, 50))
    assert turned[1].y() > turned[0].y() and abs(turned[1].x() - turned[0].x()) < 1e-6
    # scale about a corner keeps that corner
    quad = geometry.rect_quad(10, 10, 100, 50)
    bigger = geometry.scale_uniform(quad, quad[0], 2)
    assert (bigger[0].x(), bigger[0].y()) == (10, 10)
    assert size(bigger) == pytest.approx((200, 100))
    # scale in axes
    quad = geometry.rect_quad(0, 0, 100, 50)
    u, v = geometry.axes(quad)
    result = geometry.scale_axes(quad, quad[0], u, v, 2, 3)
    assert size(result) == pytest.approx((200, 150))


def test_chosen_file_validation(app, tmp_path, monkeypatch):
    # a normal picture is accepted
    assert image_validation.validate_overlay_image(make_png(tmp_path)) is None
    assert image_validation.validate_overlay_image(make_png(tmp_path, "photo.jpg")) is None
    # missing oversized and non image files are rejected
    assert image_validation.validate_overlay_image(str(tmp_path / "nothing.png"))
    assert image_validation.validate_overlay_image("")

    fake = tmp_path / "notes.png"
    fake.write_text("this is not a picture")
    assert image_validation.validate_overlay_image(str(fake))

    big = tmp_path / "big.png"
    monkeypatch.setattr(image_validation, "MAX_IMAGE_BYTES", 10)
    big.write_bytes(open(make_png(tmp_path), "rb").read())
    assert "MB" in image_validation.validate_overlay_image(str(big))
    monkeypatch.undo()  # the real size limit again for the cases below
    # a gif and a huge side are rejected
    gif = tmp_path / "anim.gif"
    gif.write_bytes(b"GIF89a" + bytes(40))
    assert image_validation.validate_overlay_image(str(gif))

    wide = make_png(tmp_path, "wide.png", width=image_validation.MAX_IMAGE_SIDE + 1, height=1)
    assert image_validation.validate_overlay_image(wide)


def test_item_placement_shape_and_state(app, tmp_path):
    # item is placed inside the frame and keeps its proportions
    item = ImageOverlayItem.from_file(make_png(tmp_path))
    item.place_in(QRectF(0, 0, 1280, 720))

    width, height = size(item.quad())
    assert width / height == pytest.approx(2.0)
    assert width <= 1280 * 0.3 + 1e-6
    center = geometry.centroid(item.quad())
    assert (center.x(), center.y()) == pytest.approx((640, 360))
    # item rejects a bad shape and keeps the old one
    item = ImageOverlayItem.from_file(make_png(tmp_path))
    before = item.quad()
    assert not item.set_quad([QPointF(0, 0), QPointF(5, 5), QPointF(0, 5), QPointF(5, 0)])
    assert [(p.x(), p.y()) for p in item.quad()] == [(p.x(), p.y()) for p in before]
    # item state round trip
    item = ImageOverlayItem.from_file(make_png(tmp_path))
    item.set_quad([QPointF(10, 10), QPointF(210, 30), QPointF(190, 120), QPointF(0, 100)])
    item.apply_properties({"opacity": 0.4})

    restored = ImageOverlayItem.from_state(item.to_state())

    assert [(p.x(), p.y()) for p in restored.quad()] == [(p.x(), p.y()) for p in item.quad()]
    assert restored.opacity_val == 0.4 and restored.opacity() == 0.4
    # item from a missing file is none
    assert ImageOverlayItem.from_state({"path": str(tmp_path / "gone.png")}) is None


# --- Export ---
def export_with(item, width=640, height=360):
    scene = QGraphicsScene()
    video_item = QGraphicsVideoItem()
    video_item.setSize(QSizeF(width, height))
    scene.addItem(video_item)
    scene.addItem(item)
    return render_overlay_image([item], video_item, width, height)


def test_export_draws_the_picture(app, tmp_path):
    # export draws the picture at its corners
    item = ImageOverlayItem.from_file(make_png(tmp_path, color="#ff0000"))
    item.set_quad(geometry.rect_quad(100, 100, 200, 100))

    image = export_with(item)

    assert image.pixelColor(200, 150) == QColor("#ff0000")
    assert image.pixelColor(50, 50).alpha() == 0
    assert image.pixelColor(350, 150).alpha() == 0
    # export follows a skewed and faded picture
    item = ImageOverlayItem.from_file(make_png(tmp_path, color="#00ff00"))
    item.set_quad([QPointF(100, 100), QPointF(300, 100), QPointF(400, 200), QPointF(200, 200)])
    item.apply_properties({"opacity": 0.5})

    image = export_with(item)

    inside = image.pixelColor(250, 150)
    assert abs(inside.alpha() - 128) <= 2
    assert image.pixelColor(110, 190).alpha() == 0  # the skew moved the bottom edge to the right


# --- The handles ---
@pytest.fixture
def box_item(app, tmp_path):
    scene = QGraphicsScene(0, 0, 1280, 720)
    item = ImageOverlayItem.from_file(make_png(tmp_path))
    scene.addItem(item)
    item.set_quad(geometry.rect_quad(400, 300, 200, 100))
    item.setSelected(True)
    yield item, item._box  # the scene lives until the test ends


def drag(box, hit, dx, dy, modifiers=NO_KEYS):
    start = box._target.quad()
    press = QPointF(500, 350)
    return box.transformed_quad(hit, start, press, press + QPointF(dx, dy), modifiers)


def test_corner_and_edge_drags(box_item):
    # dragging a corner keeps the proportions
    item, box = box_item
    quad = drag(box, Hit(CORNER, 2), 100, 10)   # bottom-right, pulled mostly sideways
    width, height = size(quad)
    assert width / height == pytest.approx(2.0)
    assert (quad[0].x(), quad[0].y()) == pytest.approx((400, 300))   # the opposite corner stays
    # shift drag of a corner resizes freely
    item, box = box_item
    quad = drag(box, Hit(CORNER, 2), 100, 0, SHIFT)
    assert size(quad) == pytest.approx((300, 100))
    # ctrl drag of a corner moves only that corner
    item, box = box_item
    start = item.quad()
    quad = drag(box, Hit(CORNER, 2), 30, -20, CTRL)
    assert (quad[2].x(), quad[2].y()) == pytest.approx((630, 380))
    for index in (0, 1, 3):
        assert (quad[index].x(), quad[index].y()) == (start[index].x(), start[index].y())
    # dragging an edge stretches one direction
    item, box = box_item
    quad = drag(box, Hit(EDGE, 1), 50, 40)       # right edge: only the width follows
    assert size(quad) == pytest.approx((250, 100))
    # ctrl shift drag of an edge skews
    item, box = box_item
    quad = drag(box, Hit(EDGE, 0), 40, 0, CTRL | SHIFT)   # top edge slides sideways
    assert quad[0].x() == pytest.approx(440) and quad[1].x() == pytest.approx(640)
    assert (quad[3].x(), quad[3].y()) == (400, 400)


def test_rotate_flip_and_hit_test(box_item):
    # rotating turns the picture about its center
    item, box = box_item
    center = geometry.centroid(item.quad())
    start = item.quad()
    press = QPointF(center.x() + 100, center.y())
    quad = box.transformed_quad(Hit(ROTATE, 1), start, press, QPointF(center.x(), center.y() + 100), NO_KEYS)
    assert size(quad) == pytest.approx((200, 100))
    assert quad[1].y() > quad[0].y()     # the top edge now points downwards
    snapped = box.transformed_quad(Hit(ROTATE, 1), start, press,
                                   QPointF(center.x() + 100, center.y() + 30), SHIFT)
    assert math.degrees(math.atan2(snapped[1].y() - snapped[0].y(), snapped[1].x() - snapped[0].x())) \
        == pytest.approx(15)
    # the box refuses to flip the picture
    item, box = box_item
    assert drag(box, Hit(CORNER, 2), -400, -400) is None or not geometry.is_valid(
        drag(box, Hit(CORNER, 2), -400, -400))
    assert not item.set_quad(drag(box, Hit(CORNER, 2), -400, -400) or [])
    # hit test finds the parts
    item, box = box_item
    assert box.hit_test(QPointF(500, 350)) == Hit(BODY)
    assert box.hit_test(QPointF(400, 300)) == Hit(CORNER, 0)
    assert box.hit_test(QPointF(500, 300)) == Hit(EDGE, 0)
    assert box.hit_test(QPointF(385, 285)).kind == ROTATE
    assert box.hit_test(QPointF(900, 600)) is None


def test_mouse_drag_on_the_view_moves_and_resizes(app, tmp_path):
    tab = AdvanceWatermarkTab()
    tab.resize(1300, 800)
    tab.show()
    QApplication.processEvents()
    item = ImageOverlayItem.from_file(make_png(tmp_path))
    item.set_quad(geometry.rect_quad(400, 300, 200, 100))
    tab._add_overlay_item(item)
    view = tab.video_player_widget.view
    saved = []
    tab.auto_save_needed.connect(lambda: saved.append(1))

    def view_pos(x, y):
        return view.mapFromScene(QPointF(x, y))

    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=view_pos(500, 350))
    QTest.mouseMove(view.viewport(), view_pos(560, 380))
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=view_pos(560, 380))
    assert item.isSelected()
    moved = item.quad()
    assert (moved[0].x(), moved[0].y()) == pytest.approx((460, 330), abs=3)
    assert saved

    grab = view_pos(moved[2].x(), moved[2].y())
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=grab)
    QTest.mouseMove(view.viewport(), grab + view_pos(60, 0) - view_pos(0, 0))
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=grab + view_pos(60, 0) - view_pos(0, 0))
    width, height = size(item.quad())
    assert width > 200 and width / height == pytest.approx(2.0, rel=0.02)
    tab.close()


# --- In the tab ---
@pytest.fixture
def tab(app, monkeypatch):
    tab = AdvanceWatermarkTab()
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    tab.warnings = warnings
    return tab


def choose_file(monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (path, ""))


def test_adding_selecting_and_deleting_an_image(tab, tmp_path, monkeypatch):
    # adding an image puts it in the shared list
    choose_file(monkeypatch, make_png(tmp_path, "logo.png"))
    tab.text_editor_widget.txt_overlay_text.setText("Title")
    tab.add_new_text_overlay()
    tab.add_new_image_overlay()

    editor = tab.text_editor_widget
    assert [item.kind for item in tab.overlay_items] == ["text", "image"]
    assert editor.item(0).text() == "Title" and editor.item(1).text().endswith("logo.png")
    assert tab.selected_item is tab.overlay_items[1] and editor.get_selected_row() == 1
    assert not tab.composing_new_text
    assert not tab.warnings
    tab.reset_tab()
    tab.warnings.clear()
    # a selected image shows only its opacity
    choose_file(monkeypatch, make_png(tmp_path))
    tab.add_new_image_overlay()
    editor = tab.text_editor_widget

    assert not editor.edit_form.isRowVisible(editor.spin_font_size)
    assert not editor.edit_form.isRowVisible(editor.slider_rotation)
    assert editor.edit_form.isRowVisible(editor.slider_opacity)

    editor.slider_opacity.setValue(30)
    assert tab.overlay_items[0].opacity_val == 0.3

    tab.clear_text_selection()
    assert editor.edit_form.isRowVisible(editor.slider_rotation)
    tab.reset_tab()
    tab.warnings.clear()
    # an image can be deleted
    choose_file(monkeypatch, make_png(tmp_path))
    tab.add_new_image_overlay()
    tab.delete_selected_text()
    assert tab.overlay_items == [] and tab.text_editor_widget.count() == 0
    assert tab.video_player_widget.scene.items() == [tab.video_player_widget.video_item]


def test_refused_or_cancelled_file_adds_nothing(tab, monkeypatch, tmp_path):
    # cancelling the file dialog adds nothing
    choose_file(monkeypatch, "")
    tab.add_new_image_overlay()
    assert tab.overlay_items == [] and tab.warnings == []
    # an invalid file is refused with a message
    fake = tmp_path / "fake.png"
    fake.write_text("not a picture")
    choose_file(monkeypatch, str(fake))

    tab.add_new_image_overlay()

    assert tab.overlay_items == [] and len(tab.warnings) == 1


def test_saved_images_load_back(tab, tmp_path, monkeypatch):
    # texts and images come back in the same order
    choose_file(monkeypatch, make_png(tmp_path, "logo.png"))
    tab.add_new_image_overlay()
    tab.text_editor_widget.txt_overlay_text.setText("Over the logo")
    tab.add_new_text_overlay()
    state = tab.get_state()
    assert [t["z"] for t in state["texts"]] == [1] and [i["z"] for i in state["images"]] == [0]

    other = AdvanceWatermarkTab()
    other.set_state(state)

    assert [item.kind for item in other.overlay_items] == ["image", "text"]
    assert [other.text_editor_widget.item(i).text() for i in range(2)][1] == "Over the logo"
    tab.reset_tab()
    # a project without images still loads
    tab.set_state({"texts": [{"text": "A"}, {"text": "B"}]})
    assert [item.toPlainText() for item in tab.overlay_items] == ["A", "B"]
    tab.reset_tab()
    # a missing image file is skipped with a log line
    logged = []
    tab.log_message.connect(logged.append)
    tab.set_state({"texts": [{"text": "A"}], "images": [{"path": str(tmp_path / "gone.png")}]})
    assert [item.kind for item in tab.overlay_items] == ["text"]
    assert any("gone.png" in line for line in logged)


def test_the_help_popover_lists_the_gestures_and_opens_next_to_the_button(tab):
    tab.resize(1300, 800)
    tab.show()
    editor = tab.text_editor_widget

    editor.btn_help.click()

    popover = editor._help
    assert popover.isVisible()
    texts = [label.text() for label in popover.findChildren(QLabel)]
    assert any("Shift" in text for text in texts)
    assert popover.geometry().top() >= editor.btn_help.mapToGlobal(editor.btn_help.rect().bottomLeft()).y() - 1
    popover.close()


def test_a_new_image_starts_fully_opaque_whatever_the_text_opacity(tab, tmp_path, monkeypatch):
    editor = tab.text_editor_widget
    editor.txt_overlay_text.setText("Faded")
    editor.slider_opacity.setValue(40)
    tab.add_new_text_overlay()
    choose_file(monkeypatch, make_png(tmp_path))

    tab.add_new_image_overlay()

    image = tab.overlay_items[1]
    assert image.opacity_val == 1.0 and image.opacity() == 1.0
    assert editor.slider_opacity.value() == 100
    assert tab.overlay_items[0].opacity_val == 0.4
