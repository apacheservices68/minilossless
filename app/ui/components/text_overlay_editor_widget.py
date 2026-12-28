# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QSlider, QSpinBox, QListWidget, QGroupBox,
    QFormLayout, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal

from app.ui.components.color_picker_button import ColorPickerButton
from app.ui.components.help_popover import HelpPopover
from app.ui.components.icon_button import IconButton, action_row, icon_label
from app.core.i18n import _
from app.ui.overlay.text_overlay_item import (
    DEFAULT_BORDER_COLOR, DEFAULT_BORDER_PERCENT, DEFAULT_TEXT_COLOR, MAX_BORDER_PERCENT
)

SNAP_EVERY, SNAP_WITHIN = 45, 4  # degrees


def half_turn(angle) -> int:
    """12282026 The same direction between -179 and 180 degrees: older projects may have any angle from -360 to 360."""
    angle = round(angle) % 360
    return angle - 360 if angle > 180 else angle


def snapped(angle: int) -> int:
    """12282026 An upright or a level text is what most people want: near such an angle the slider goes to it."""
    straight = round(angle / SNAP_EVERY) * SNAP_EVERY
    return straight if abs(angle - straight) <= SNAP_WITHIN else angle


class TextOverlayEditorWidget(QWidget):
    add_text_overlay = pyqtSignal()
    add_image_overlay = pyqtSignal()
    delete_selected_text = pyqtSignal()
    selection_changed = pyqtSignal(int)
    properties_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        text_group = QGroupBox(_("Canva-Style Multi-Text Overlays"))
        text_layout = QVBoxLayout()
        
        self.edit_form = edit_form = QFormLayout()
        self.txt_overlay_text = QLineEdit("My Watermark")
        self.txt_overlay_text.textChanged.connect(self.on_properties_changed)
        
        self.spin_font_size = QSpinBox()
        self.spin_font_size.setRange(8, 200)
        self.spin_font_size.setValue(32)
        self.spin_font_size.valueChanged.connect(self.on_properties_changed)
        
        self.slider_rotation = QSlider(Qt.Orientation.Horizontal)
        # 12282026 It was -360 to 360: more than two degrees for each pixel of the slider, 90 could not be hit
        self.slider_rotation.setRange(-180, 180)
        self.slider_rotation.setValue(0)
        self.spin_rotation = QSpinBox()
        self.spin_rotation.setRange(-180, 180)
        self.spin_rotation.setWrapping(True)
        self.spin_rotation.setSuffix("°")
        self.spin_rotation.setToolTip(_("Rotation Angle (°)"))
        self.slider_rotation.sliderMoved.connect(lambda angle: self.slider_rotation.setValue(snapped(angle)))
        self.slider_rotation.valueChanged.connect(self.spin_rotation.setValue)
        self.spin_rotation.valueChanged.connect(self.slider_rotation.setValue)
        self.slider_rotation.valueChanged.connect(self.on_properties_changed)
        self.rotation_row = QWidget()
        rotation_layout = QHBoxLayout(self.rotation_row)
        rotation_layout.setContentsMargins(0, 0, 0, 0)
        rotation_layout.addWidget(self.slider_rotation, 1)
        rotation_layout.addWidget(self.spin_rotation)
        
        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(0, 100)
        self.slider_opacity.setValue(100)
        self.slider_opacity.valueChanged.connect(self.on_properties_changed)
        
        edit_form.addRow(icon_label("🔤", _("Text Content"), self.txt_overlay_text), self.txt_overlay_text)
        self.btn_text_color = ColorPickerButton(DEFAULT_TEXT_COLOR, _("Text Color"))
        self.btn_text_color.color_changed.connect(self.on_properties_changed)

        self.slider_border = QSlider(Qt.Orientation.Horizontal)
        self.slider_border.setRange(0, MAX_BORDER_PERCENT)
        self.slider_border.setValue(DEFAULT_BORDER_PERCENT)
        self.slider_border.setToolTip(_("Border Width (0 = no border)"))
        self.slider_border.valueChanged.connect(self.on_properties_changed)
        self.btn_border_color = ColorPickerButton(DEFAULT_BORDER_COLOR, _("Border Color"))
        self.btn_border_color.color_changed.connect(self.on_properties_changed)
        self.border_row = QWidget()
        border_layout = QHBoxLayout(self.border_row)
        border_layout.setContentsMargins(0, 0, 0, 0)
        border_layout.addWidget(self.slider_border, 1)
        border_layout.addWidget(self.btn_border_color)

        edit_form.addRow(icon_label("🔠", _("Font Size (px)"), self.spin_font_size), self.spin_font_size)
        edit_form.addRow(icon_label("🔄", _("Rotation Angle (°)"), self.slider_rotation), self.rotation_row)
        edit_form.addRow(icon_label("🎨", _("Text Color"), self.btn_text_color), self.btn_text_color)
        edit_form.addRow(icon_label("🔲", _("Border Width and Color"), self.border_row), self.border_row)
        edit_form.addRow(icon_label("💧", _("Opacity (%)"), self.slider_opacity), self.slider_opacity)
        text_layout.addLayout(edit_form)
        # 12062026 Rows that only make sense for text; hidden while a picture is selected
        self._text_style_rows = [self.txt_overlay_text, self.spin_font_size, self.rotation_row,
                                 self.btn_text_color, self.border_row]
        
        self.list_overlays = QListWidget()
        self.list_overlays.currentRowChanged.connect(self.selection_changed.emit)
        self.list_overlays.setMinimumHeight(48)
        self.list_overlays.setMaximumHeight(110)
        text_layout.addWidget(self.list_overlays)
        
        btn_add_text = IconButton("➕", _("Add New Text Overlay"))
        btn_add_text.clicked.connect(self.add_text_overlay.emit)

        btn_add_image = IconButton("🖼️", _("Add Image Watermark"))
        btn_add_image.clicked.connect(self.add_image_overlay.emit)

        btn_delete_text = IconButton("🗑️", _("Delete Selected Overlay"))
        btn_delete_text.clicked.connect(self.delete_selected_text.emit)

        self.btn_help = IconButton("❓", _("How to move, resize and rotate"))
        self.btn_help.clicked.connect(self.show_help)

        text_layout.addLayout(action_row(btn_add_text, btn_add_image, btn_delete_text, self.btn_help))
        
        text_group.setLayout(text_layout)
        layout.addWidget(text_group)

    def on_properties_changed(self):
        self.properties_changed.emit()

    def show_help(self):
        rows = [
            (_("Drag the picture"), _("Move it")),
            (_("Drag a corner"), _("Resize, keeping the proportions")),
            (_("Shift + drag a corner"), _("Resize freely")),
            (_("Drag the middle of an edge"), _("Stretch in one direction")),
            (_("Drag just outside a corner"), _("Rotate (hold Shift for 15° steps)")),
            (_("Ctrl + drag a corner"), _("Move one corner alone (distort, perspective)")),
            (_("Ctrl + Shift + drag an edge"), _("Skew")),
            (_("Drag a text"), _("Move it; size, rotation and opacity are set with the controls above")),
        ]
        self._help = HelpPopover(_("Editing watermarks"), rows, self)
        self._help.show_below(self.btn_help)

    def set_image_mode(self, enabled):
        """Show only what applies to a picture (its opacity), or everything again for a text."""
        for widget in self._text_style_rows:
            self.edit_form.setRowVisible(widget, not enabled)

    def load_item(self, item):
        """Show the properties of an overlay item in the controls."""
        self.set_image_mode(not item.has_text_style)
        self.set_properties(**item.editor_properties())

    def get_properties(self):
        return {
            'text': self.txt_overlay_text.text(),
            'font_size': self.spin_font_size.value(),
            'angle': float(self.slider_rotation.value()),
            'opacity': self.slider_opacity.value() / 100.0,
            'color': self.btn_text_color.color().name(),
            'border_color': self.btn_border_color.color().name(),
            'border': self.slider_border.value(),
        }

    def set_properties(self, text=None, font_size=None, angle=None, opacity=None,
                       color=None, border_color=None, border=None):
        """Fill the controls without sending signals; a value left as None is not touched."""
        controls = (
            (self.txt_overlay_text, text, lambda value: self.txt_overlay_text.setText(value)),
            (self.spin_font_size, font_size, lambda value: self.spin_font_size.setValue(value)),
            (self.slider_rotation, angle, self.show_angle),
            (self.slider_opacity, opacity, lambda value: self.slider_opacity.setValue(int(value * 100))),
            (self.btn_text_color, color, lambda value: self.btn_text_color.set_color(value)),
            (self.btn_border_color, border_color, lambda value: self.btn_border_color.set_color(value)),
            (self.slider_border, border, lambda value: self.slider_border.setValue(int(value))),
        )
        for widget, value, apply in controls:
            if value is not None:
                widget.blockSignals(True)
                apply(value)
                widget.blockSignals(False)

    def show_angle(self, angle):
        """Without a signal of the number field either: set_properties only fills the controls."""
        self.spin_rotation.blockSignals(True)
        self.spin_rotation.setValue(half_turn(angle))
        self.spin_rotation.blockSignals(False)
        self.slider_rotation.setValue(half_turn(angle))

    # Add on 08172026 @apacheservice68 | editor encapsulating all reset actions
    def reset_ui(self):
        self.list_overlays.clear()
        self.set_image_mode(False)
        self.txt_overlay_text.setText("")
        self.spin_font_size.setValue(32)
        self.slider_rotation.setValue(0)
        self.slider_opacity.setValue(100)
        self.btn_text_color.set_color(DEFAULT_TEXT_COLOR)
        self.btn_border_color.set_color(DEFAULT_BORDER_COLOR)
        self.slider_border.setValue(DEFAULT_BORDER_PERCENT)

    def add_overlay_item(self, name):
        self.list_overlays.addItem(name)

    def clear_overlays(self):
        self.list_overlays.clear()

    def clear_selection(self):
        """Clear the list selection and the input field, ready for a new text."""
        self.list_overlays.blockSignals(True)
        self.list_overlays.setCurrentRow(-1)
        self.list_overlays.clearSelection()
        self.list_overlays.blockSignals(False)

        self.txt_overlay_text.blockSignals(True)
        self.txt_overlay_text.clear()
        self.txt_overlay_text.blockSignals(False)
        self.set_image_mode(False)

    def select_row_with_empty_text(self, index):
        """Highlight a row without reloading its text, and empty the text field for the next text."""
        self.list_overlays.blockSignals(True)
        self.list_overlays.setCurrentRow(index)
        self.list_overlays.blockSignals(False)
        self.txt_overlay_text.blockSignals(True)
        self.txt_overlay_text.clear()
        self.txt_overlay_text.blockSignals(False)

    def set_selected_row(self, index):
        self.list_overlays.setCurrentRow(index)

    def get_selected_row(self):
        return self.list_overlays.currentRow()

    def take_item(self, index):
        return self.list_overlays.takeItem(index)

    def count(self):
        return self.list_overlays.count()
    
    def item(self, row):
        return self.list_overlays.item(row)
