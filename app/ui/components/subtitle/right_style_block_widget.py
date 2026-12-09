# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFontComboBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSlider,
)

from app.core.i18n import _
from app.services import subtitle_service
from app.ui.components.color_picker_button import ColorPickerButton
from app.ui.components.icon_button import IconButton


BG_OPACITY_ON_PICK = 70  # percent


class RightStyleBlockWidget(QGroupBox):
    """One style for every line: font, size, colors and the position (dragged on the player)."""

    style_changed = pyqtSignal()
    apply_all_requested = pyqtSignal()
    highlight_changed = pyqtSignal()  # 12092026 The word highlight (on/off or its color) is for the whole video

    def __init__(self, parent=None):
        super().__init__(_("Style (selected line)"), parent)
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
        # 12092026 Background box behind the text: opacity 0 means no box
        self.btn_bg = ColorPickerButton(subtitle_service.DEFAULT_BG_COLOR, _("Background color"))
        self.slider_bg = QSlider(Qt.Orientation.Horizontal)
        self.slider_bg.setRange(0, 100)
        self.slider_bg.setValue(int(subtitle_service.DEFAULT_BG_OPACITY))
        self.slider_bg.setToolTip(_("Background opacity (0 = no background)"))
        self.lbl_bg = QLabel()
        self.lbl_bg.setMinimumWidth(40)
        self.lbl_bg.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        # 12092026 Colour the word being spoken (only for lines made by Auto caption)
        self.btn_highlight = ColorPickerButton(subtitle_service.DEFAULT_HIGHLIGHT_COLOR, _("Highlight color"))
        self.chk_highlight = QCheckBox(_("Word by word"))
        self.chk_highlight.setToolTip(
            _("Colour each word while it is spoken (needs lines from Auto caption). Applies to all lines."))
        self.btn_highlight.setEnabled(False)
        self.chk_bold = QCheckBox(_("Bold"))
        self.chk_bold.setChecked(True)
        self.lbl_pos = QLabel()
        self.btn_reset_pos = IconButton("🎯", _("Reset the position"))
        self.btn_apply_all = QPushButton(_("Apply this style to all lines"))
        self.btn_apply_all.setToolTip(_("Give every line this look. Each line keeps its own position."))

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
        layout.addWidget(QLabel(_("Background")), 3, 2)
        layout.addWidget(self.btn_bg, 3, 3)
        layout.addWidget(QLabel(_("Opacity")), 4, 0)
        opacity_row = QHBoxLayout()
        opacity_row.addWidget(self.slider_bg, 1)
        opacity_row.addWidget(self.lbl_bg)
        layout.addLayout(opacity_row, 4, 1, 1, 3)
        layout.addWidget(QLabel(_("Highlight")), 5, 0)
        layout.addWidget(self.btn_highlight, 5, 1)
        layout.addWidget(self.chk_highlight, 5, 2, 1, 2)
        layout.addWidget(QLabel(_("Position")), 6, 0)
        layout.addWidget(self.lbl_pos, 6, 1, 1, 2)
        layout.addWidget(self.btn_reset_pos, 6, 3)
        layout.addWidget(self.btn_apply_all, 7, 0, 1, 4)
        layout.setColumnStretch(1, 1)

        self.cb_font.currentFontChanged.connect(lambda _font: self.style_changed.emit())
        self.spin_size.valueChanged.connect(lambda _value: self.style_changed.emit())
        self.spin_outline.valueChanged.connect(lambda _value: self.style_changed.emit())
        self.chk_bold.toggled.connect(lambda _checked: self.style_changed.emit())
        self.btn_color.color_changed.connect(lambda _color: self.style_changed.emit())
        self.btn_outline.color_changed.connect(lambda _color: self.style_changed.emit())
        self.btn_bg.color_changed.connect(self._on_bg_color_changed)
        self.btn_highlight.color_changed.connect(self._on_highlight_color_changed)
        self.chk_highlight.toggled.connect(self._on_highlight_toggled)
        self.slider_bg.valueChanged.connect(self._on_opacity_changed)
        self.btn_reset_pos.clicked.connect(self.reset_position)
        self.btn_apply_all.clicked.connect(self.apply_all_requested.emit)
        self._show_position()
        self._show_opacity()

    def style(self) -> subtitle_service.SubtitleStyle:
        return subtitle_service.SubtitleStyle(
            font_family=self.cb_font.currentFont().family(),
            size_percent=self.spin_size.value(),
            color=self.btn_color.color().name(),
            outline_color=self.btn_outline.color().name(),
            outline_width=self.spin_outline.value(),
            bold=self.chk_bold.isChecked(),
            highlight=self.chk_highlight.isChecked(),
            highlight_color=self.btn_highlight.color().name(),
            bg_color=self.btn_bg.color().name(),
            bg_opacity=float(self.slider_bg.value()),
            pos_x=self.pos_x,
            pos_y=self.pos_y,
        )

    def set_style(self, style: subtitle_service.SubtitleStyle):
        """Show a saved style. No signal is sent."""
        widgets = (self.cb_font, self.spin_size, self.spin_outline, self.chk_bold, self.btn_color, self.btn_outline,
                   self.btn_bg, self.slider_bg, self.btn_highlight, self.chk_highlight)
        for widget in widgets:
            widget.blockSignals(True)
        self.cb_font.setCurrentFont(QFont(style.font_family))
        self.spin_size.setValue(style.size_percent)
        self.spin_outline.setValue(style.outline_width)
        self.chk_bold.setChecked(style.bold)
        self.btn_color.set_color(style.color)
        self.btn_outline.set_color(style.outline_color)
        self.btn_bg.set_color(style.bg_color)
        self.btn_highlight.set_color(style.highlight_color)
        self.chk_highlight.setChecked(style.highlight)
        self.btn_highlight.setEnabled(style.highlight)
        self.slider_bg.setValue(round(style.bg_opacity))
        for widget in widgets:
            widget.blockSignals(False)
        self._show_opacity()
        self.set_position(style.pos_x, style.pos_y)

    def set_position(self, x: float, y: float, notify=False):
        self.pos_x, self.pos_y = x, y
        self._show_position()
        if notify:
            self.style_changed.emit()

    def reset_position(self):
        self.set_position(*subtitle_service.DEFAULT_POS, notify=True)

    def _on_bg_color_changed(self, _color):
        # 12092026 Picking a color means the user wants the box, so an "Off" opacity is raised to a visible value
        if self.slider_bg.value() == 0:
            self.slider_bg.setValue(BG_OPACITY_ON_PICK)  # sends style_changed through the slider
        else:
            self.style_changed.emit()

    def _on_highlight_toggled(self, checked):
        self.btn_highlight.setEnabled(checked)
        self.style_changed.emit()
        self.highlight_changed.emit()

    def _on_highlight_color_changed(self, _color):
        self.style_changed.emit()
        self.highlight_changed.emit()

    def _on_opacity_changed(self, _value):
        self._show_opacity()
        self.style_changed.emit()

    def _show_opacity(self):
        value = self.slider_bg.value()
        self.lbl_bg.setText(f"{value}%" if value else _("Off"))

    def _show_position(self):
        self.lbl_pos.setText(f"X {self.pos_x * 100:.0f}%   Y {self.pos_y * 100:.0f}%")

    def reset_ui(self):
        self.pos_x, self.pos_y = subtitle_service.DEFAULT_POS
        self._show_position()
