# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from app.ui.advance_watermark_tab import AdvanceWatermarkTab


def test_add_text_uses_typed_content_and_properties(app):
    tab = AdvanceWatermarkTab()
    editor = tab.text_editor_widget
    editor.txt_overlay_text.setText("Xin chào")
    editor.spin_font_size.setValue(48)
    editor.slider_rotation.setValue(15)
    editor.slider_opacity.setValue(50)

    tab.add_new_text_overlay()

    item = tab.overlay_items[0]
    assert item.toPlainText() == "Xin chào"
    assert editor.item(0).text() == "Xin chào"
    assert (item.font_size, item.angle, item.opacity_val) == (48, 15.0, 0.5)


def test_add_blank_text_falls_back_to_numbered_name(app):
    tab = AdvanceWatermarkTab()
    tab.text_editor_widget.txt_overlay_text.setText("   ")

    tab.add_new_text_overlay()

    assert tab.overlay_items[0].toPlainText() == "Text 1"


def add_text(tab, text):
    tab.text_editor_widget.txt_overlay_text.setText(text)
    tab.add_new_text_overlay()


def test_typing_after_add_does_not_overwrite_previous_text(app):
    tab = AdvanceWatermarkTab()
    editor = tab.text_editor_widget

    add_text(tab, "A")
    assert editor.txt_overlay_text.text() == ""
    assert editor.get_selected_row() == 0
    editor.txt_overlay_text.setText("typing the next text")
    assert tab.overlay_items[0].toPlainText() == "A"
    assert editor.item(0).text() == "A"
    add_text(tab, "B")

    assert [item.toPlainText() for item in tab.overlay_items] == ["A", "B"]


def test_sliders_act_on_the_text_just_added(app):
    tab = AdvanceWatermarkTab()
    editor = tab.text_editor_widget
    add_text(tab, "A")
    item = tab.overlay_items[0]

    editor.slider_rotation.setValue(30)
    editor.slider_opacity.setValue(40)
    editor.spin_font_size.setValue(60)

    assert (item.angle, item.opacity_val, item.font_size) == (30.0, 0.4, 60)
    assert item.toPlainText() == "A" and editor.item(0).text() == "A"
    assert tab.selected_item is item


def test_clicking_the_new_text_lets_the_user_edit_it(app):
    tab = AdvanceWatermarkTab()
    tab.resize(1200, 800)
    tab.show()
    editor = tab.text_editor_widget
    view = tab.video_player_widget.view
    add_text(tab, "A")
    QApplication.processEvents()

    center = view.mapFromScene(tab.overlay_items[0].sceneBoundingRect().center())
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=center)

    assert editor.txt_overlay_text.text() == "A"
    editor.txt_overlay_text.setText("A2")
    assert tab.overlay_items[0].toPlainText() == "A2"
    tab.close()


def test_select_edit_then_click_blank_area(app):
    tab = AdvanceWatermarkTab()
    tab.resize(1200, 800)
    tab.show()
    editor = tab.text_editor_widget
    view = tab.video_player_widget.view
    add_text(tab, "A")
    add_text(tab, "B")
    QApplication.processEvents()

    # Select in the list, then edit
    editor.set_selected_row(0)
    assert editor.txt_overlay_text.text() == "A"
    editor.txt_overlay_text.setText("A2")
    assert tab.overlay_items[0].toPlainText() == "A2"

    # Clicking an empty area of the player clears the selection
    blank = view.mapFromScene(QPointF(1000, 600))
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=blank)
    assert tab.selected_item is None
    assert editor.get_selected_row() == -1
    editor.txt_overlay_text.setText("C")
    assert [item.toPlainText() for item in tab.overlay_items] == ["A2", "B"]

    # Clicking a text on the player selects it again for editing
    center = view.mapFromScene(tab.overlay_items[1].sceneBoundingRect().center())
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=center)
    assert tab.selected_item is tab.overlay_items[1]
    assert editor.txt_overlay_text.text() == "B"
    assert editor.get_selected_row() == 1

    tab.delete_selected_text()
    assert [item.toPlainText() for item in tab.overlay_items] == ["A2"]
    assert tab.selected_item is None
    assert editor.txt_overlay_text.text() == ""
    tab.close()


def test_loaded_project_does_not_preselect_text(app):
    tab = AdvanceWatermarkTab()
    tab.set_state({"texts": [{"text": "A"}]})

    add_text(tab, "B")

    assert [item.toPlainText() for item in tab.overlay_items] == ["A", "B"]


def test_background_blur_strength_is_the_same_after_reset(app):
    tab = AdvanceWatermarkTab()
    filters = tab.ai_filters_widget
    default = filters.spin_bg_strength.value()
    filters.spin_bg_strength.setValue(301)

    filters.reset_ui()

    assert filters.spin_bg_strength.value() == default == 101


def test_project_without_blur_type_or_style_uses_the_first_entry(app):
    tab = AdvanceWatermarkTab()
    filters = tab.ai_filters_widget
    filters.set_state({"face_blur_type": "Image", "face_blur_style": "Box"})

    filters.set_state({"cuda": False})
    state = filters.get_state()
    assert (state["face_blur_type"], state["face_blur_style"]) == ("Square", "Gaussian")

    filters.set_state({"face_blur_type": "Old value", "face_blur_style": None})
    state = filters.get_state()
    assert (state["face_blur_type"], state["face_blur_style"]) == ("Square", "Gaussian")
