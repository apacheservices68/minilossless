# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QCheckBox, QDoubleSpinBox, QFontComboBox, QGridLayout, QGroupBox, QLabel

from app.core.i18n import _
from app.services import subtitle_service
from app.ui.components.color_picker_button import ColorPickerButton
from app.ui.components.icon_button import IconButton


class RightStyleBlockWidget(QGroupBox):
    """One style for every line: font, size, colors and the position (dragged on the player)."""

    style_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(_("Style (all lines)"), parent)
        self.pos_x, self.pos_y = subtitle_service.DEFAULT_POS
        self.init_ui()

    def init_ui(self):
        layout = QGridLayout(self)
        self.cb_font = QFontComboBox()
        self.cb_font.setCurrentFont(QFont("DejaVu Sans"))
        self.spin_size = QDoubleSpinBox()
        self.spin_size.setRange(1.0, 30.0)
        self.spin_size.setSingleStep(0.5)
        self.spin_size.setSuffix(" %")
        self.spin_size.setValue(subtitle_service.DEFAULT_SIZE_PERCENT)
        self.spin_size.setToolTip(_("Font size as a percent of the video height"))
        self.btn_color = ColorPickerButton(subtitle_service.DEFAULT_COLOR, _("Text color"))
        self.btn_outline = ColorPickerButton(subtitle_service.DEFAULT_OUTLINE_COLOR, _("Outline color"))
        self.spin_outline = QDoubleSpinBox()
        self.spin_outline.setRange(0.0, 30.0)
        self.spin_outline.setSingleStep(1.0)
        self.spin_outline.setSuffix(" %")
        self.spin_outline.setValue(subtitle_service.DEFAULT_OUTLINE_WIDTH)
        self.spin_outline.setToolTip(_("Outline thickness as a percent of the font size"))
        self.chk_bold = QCheckBox(_("Bold"))
        self.chk_bold.setChecked(True)
        self.lbl_pos = QLabel()
        self.btn_reset_pos = IconButton("🎯", _("Reset the position"))

        layout.addWidget(QLabel(_("Font")), 0, 0)
        layout.addWidget(self.cb_font, 0, 1, 1, 3)
        layout.addWidget(QLabel(_("Size")), 1, 0)
        layout.addWidget(self.spin_size, 1, 1)
        layout.addWidget(self.chk_bold, 1, 2, 1, 2)
        layout.addWidget(QLabel(_("Color")), 2, 0)
        layout.addWidget(self.btn_color, 2, 1)
        layout.addWidget(QLabel(_("Outline")), 2, 2)
        layout.addWidget(self.btn_outline, 2, 3)
        layout.addWidget(QLabel(_("Thickness")), 3, 0)
        layout.addWidget(self.spin_outline, 3, 1)
        layout.addWidget(QLabel(_("Position")), 4, 0)
        layout.addWidget(self.lbl_pos, 4, 1, 1, 2)
        layout.addWidget(self.btn_reset_pos, 4, 3)
        layout.setColumnStretch(1, 1)

        self.cb_font.currentFontChanged.connect(lambda _font: self.style_changed.emit())
        self.spin_size.valueChanged.connect(lambda _value: self.style_changed.emit())
        self.spin_outline.valueChanged.connect(lambda _value: self.style_changed.emit())
        self.chk_bold.toggled.connect(lambda _checked: self.style_changed.emit())
        self.btn_color.color_changed.connect(lambda _color: self.style_changed.emit())
        self.btn_outline.color_changed.connect(lambda _color: self.style_changed.emit())
        self.btn_reset_pos.clicked.connect(self.reset_position)
        self._show_position()

    def style(self) -> subtitle_service.SubtitleStyle:
        return subtitle_service.SubtitleStyle(
            font_family=self.cb_font.currentFont().family(),
            size_percent=self.spin_size.value(),
            color=self.btn_color.color().name(),
            outline_color=self.btn_outline.color().name(),
            outline_width=self.spin_outline.value(),
            bold=self.chk_bold.isChecked(),
            pos_x=self.pos_x,
            pos_y=self.pos_y,
        )

    def set_style(self, style: subtitle_service.SubtitleStyle):
        """Show a saved style. No signal is sent."""
        widgets = (self.cb_font, self.spin_size, self.spin_outline, self.chk_bold, self.btn_color, self.btn_outline)
        for widget in widgets:
            widget.blockSignals(True)
        self.cb_font.setCurrentFont(QFont(style.font_family))
        self.spin_size.setValue(style.size_percent)
        self.spin_outline.setValue(style.outline_width)
        self.chk_bold.setChecked(style.bold)
        self.btn_color.set_color(style.color)
        self.btn_outline.set_color(style.outline_color)
        for widget in widgets:
            widget.blockSignals(False)
        self.set_position(style.pos_x, style.pos_y)

    def set_position(self, x: float, y: float, notify=False):
        self.pos_x, self.pos_y = x, y
        self._show_position()
        if notify:
            self.style_changed.emit()

    def reset_position(self):
        self.set_position(*subtitle_service.DEFAULT_POS, notify=True)

    def _show_position(self):
        self.lbl_pos.setText(f"X {self.pos_x * 100:.0f}%   Y {self.pos_y * 100:.0f}%")

    def reset_ui(self):
        self.pos_x, self.pos_y = subtitle_service.DEFAULT_POS
        self._show_position()
