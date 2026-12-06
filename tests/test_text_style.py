# Author: Banh Vinh (@apacheservices68)
import pytest
from PyQt6.QtCore import QSizeF, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QGraphicsScene, QPushButton

from app.services.overlay_renderer import render_overlay_image
from app.ui.advance_watermark_tab import AdvanceWatermarkTab
from app.ui.components.color_picker_button import PRESET_COLORS, ColorPalettePopup, ColorPickerButton
from app.ui.overlay.text_overlay_item import MAX_BORDER_PERCENT, TextOverlayItem

WIDTH, HEIGHT = 640, 360


def export(item):
    scene = QGraphicsScene()
    video_item = QGraphicsVideoItem()
    video_item.setSize(QSizeF(WIDTH, HEIGHT))
    scene.addItem(video_item)
    scene.addItem(item)
    return render_overlay_image([item], video_item, WIDTH, HEIGHT)


def colors_in(image):
    return {image.pixelColor(x, y).name() for y in range(image.height()) for x in range(image.width())
            if image.pixelColor(x, y).alpha() == 255}


def dark_pixels(image):
    return sum(1 for y in range(image.height()) for x in range(image.width())
               if image.pixelColor(x, y).alpha() == 255 and image.pixelColor(x, y).name() == "#000000")


def make_item(**kwargs):
    item = TextOverlayItem(text="Hi", font_size=96, **kwargs)
    item.setPos(100, 100)
    return item


def test_default_text_is_white_with_a_black_border(app):
    colors = colors_in(export(make_item()))
    assert {"#ffffff", "#000000"} <= colors


def test_text_and_border_colors_are_used_in_the_export(app):
    colors = colors_in(export(make_item(color="#ff0000", border_color="#0000ff")))
    assert {"#ff0000", "#0000ff"} <= colors
    assert "#ffffff" not in colors and "#000000" not in colors


def test_no_border_draws_only_the_fill(app):
    colors = colors_in(export(make_item(color="#ff0000", border=0)))
    assert colors == {"#ff0000"}


def test_a_wider_border_covers_more_pixels(app):
    thin = dark_pixels(export(make_item(border=4)))
    thick = dark_pixels(export(make_item(border=MAX_BORDER_PERCENT)))
    assert 0 < thin < thick


def test_no_border_at_low_opacity_is_one_even_layer(app):
    image = export(make_item(color="#ff0000", border=0, opacity=0.5))
    alphas = {image.pixelColor(x, y).alpha() for y in range(HEIGHT) for x in range(WIDTH)}
    assert max(alphas) <= 130


def test_style_is_saved_and_an_old_file_gets_the_defaults(app):
    item = make_item(color="#12ab34", border_color="#ff00ff", border=20)
    restored = TextOverlayItem.from_state(item.to_state(), "DejaVu Sans")
    assert (restored.color_fill.name(), restored.color_stroke.name(), restored.border_percent) \
        == ("#12ab34", "#ff00ff", 20)

    old = TextOverlayItem.from_state({"text": "Old", "font_size": 40}, "DejaVu Sans")
    assert (old.color_fill.name(), old.color_stroke.name(), old.border_percent) == ("#ffffff", "#000000", 12)


# --- The color button ---
def test_choosing_a_preset_changes_the_color_and_sends_one_signal(app):
    button = ColorPickerButton("#ffffff")
    received = []
    button.color_changed.connect(received.append)
    button.show()

    button.click()
    popup = button._popup
    swatches = [b for b in popup.findChildren(QPushButton) if b.toolTip() in PRESET_COLORS]
    assert len(swatches) == len(PRESET_COLORS)
    swatches[2].click()

    assert button.color().name() == PRESET_COLORS[2]
    assert [c.name() for c in received] == [PRESET_COLORS[2]]
    assert not popup.isVisible()


def test_setting_a_color_in_code_is_silent_unless_asked(app):
    button = ColorPickerButton("#ffffff")
    received = []
    button.color_changed.connect(received.append)
    button.set_color("#123456")
    assert received == [] and button.color().name() == "#123456"
    button.set_color("#654321", notify=True)
    assert len(received) == 1


def test_the_other_color_button_uses_the_color_dialog(app, monkeypatch):
    from app.ui.components import color_picker_button as module
    seen = {}
    monkeypatch.setattr(module.QColorDialog, "getColor",
                        lambda initial, parent, title: seen.update(initial=initial.name()) or QColor("#abcdef"))
    popup = ColorPalettePopup(QColor("#112233"))
    chosen = []
    popup.color_chosen.connect(chosen.append)

    popup._choose_custom()

    assert seen["initial"] == "#112233" and chosen[0].name() == "#abcdef"


# --- In the tab ---
@pytest.fixture
def tab(app):
    return AdvanceWatermarkTab()


def test_a_new_text_uses_the_colors_and_border_in_the_editor(tab):
    editor = tab.text_editor_widget
    editor.btn_text_color.set_color("#ffcc00")
    editor.btn_border_color.set_color("#0a84ff")
    editor.slider_border.setValue(25)
    editor.txt_overlay_text.setText("Colored")

    tab.add_new_text_overlay()

    item = tab.overlay_items[0]
    assert (item.color_fill.name(), item.color_stroke.name(), item.border_percent) == ("#ffcc00", "#0a84ff", 25)


def test_controls_restyle_the_text_just_added_without_touching_its_words(tab):
    editor = tab.text_editor_widget
    editor.txt_overlay_text.setText("Keep me")
    tab.add_new_text_overlay()
    item = tab.overlay_items[0]

    editor.btn_text_color.set_color("#34c759", notify=True)
    editor.btn_border_color.set_color("#ff2d92", notify=True)
    editor.slider_border.setValue(0)

    assert (item.color_fill.name(), item.color_stroke.name(), item.border_percent) == ("#34c759", "#ff2d92", 0)
    assert item.toPlainText() == "Keep me" and editor.item(0).text() == "Keep me"


def test_selecting_a_text_shows_its_own_colors(tab):
    editor = tab.text_editor_widget
    for word, color in (("A", "#ff3b30"), ("B", "#0a84ff")):
        editor.txt_overlay_text.setText(word)
        editor.btn_text_color.set_color(color)
        tab.add_new_text_overlay()

    editor.set_selected_row(0)
    assert editor.btn_text_color.color().name() == "#ff3b30"
    editor.set_selected_row(1)
    assert editor.btn_text_color.color().name() == "#0a84ff"


def test_colors_survive_saving_the_project(tab):
    editor = tab.text_editor_widget
    editor.btn_text_color.set_color("#ff9500")
    editor.slider_border.setValue(7)
    editor.txt_overlay_text.setText("Saved")
    tab.add_new_text_overlay()

    other = AdvanceWatermarkTab()
    other.set_state(tab.get_state())

    item = other.overlay_items[0]
    assert (item.color_fill.name(), item.border_percent) == ("#ff9500", 7)


def test_a_selected_image_hides_the_color_and_border_rows(tab, tmp_path, monkeypatch):
    from PyQt6.QtGui import QImage
    from PyQt6.QtWidgets import QFileDialog
    image = QImage(60, 30, QImage.Format.Format_ARGB32)
    image.fill(QColor("red"))
    path = str(tmp_path / "logo.png")
    image.save(path)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (path, ""))

    tab.add_new_image_overlay()
    editor = tab.text_editor_widget
    assert not editor.edit_form.isRowVisible(editor.btn_text_color)
    assert not editor.edit_form.isRowVisible(editor.border_row)

    tab.clear_text_selection()
    assert editor.edit_form.isRowVisible(editor.btn_text_color)
    assert editor.edit_form.isRowVisible(editor.border_row)
