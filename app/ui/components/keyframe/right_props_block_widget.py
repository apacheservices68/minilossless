# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QDoubleSpinBox, QGridLayout, QGroupBox, QLabel, QLineEdit, QSpinBox

from app.core.i18n import _
from app.services import keyframe_service as kf
from app.ui.components.color_picker_button import ColorPickerButton
from app.ui.components.icon_button import IconButton

FOLLOW_ICON, STOP_ICON = "🙂", "⏹️"


class RightPropsBlockWidget(QGroupBox):
    """What does not change over time: the text and its colors, or the name of the picture."""

    changed = pyqtSignal(dict)  # the static values that changed
    follow_requested = pyqtSignal()  # 12222026 also sent to stop it while it runs

    def __init__(self, parent=None):
        super().__init__(_("Layer Properties"), parent)
        self._loading = False
        layout = QGridLayout(self)
        self.txt_text = QLineEdit()
        self.btn_color = ColorPickerButton("#ffffff", _("Text color"))
        self.btn_border = ColorPickerButton("#000000", _("Outline color"))
        self.spin_border = QDoubleSpinBox()
        self.spin_border.setRange(0, 40)
        self.spin_border.setDecimals(0)
        self.spin_border.setSuffix(" %")
        self.spin_border.setToolTip(_("Outline thickness as a percent of the font size"))
        self.lbl_picture = QLabel()
        self.lbl_picture.setWordWrap(True)
        self.text_widgets = [QLabel(_("Text")), self.txt_text, QLabel(_("Color")), self.btn_color,
                             QLabel(_("Outline")), self.btn_border, self.spin_border]
        layout.addWidget(self.text_widgets[0], 0, 0)
        layout.addWidget(self.txt_text, 0, 1, 1, 5)
        layout.addWidget(self.text_widgets[2], 1, 0)
        layout.addWidget(self.btn_color, 1, 1)
        layout.addWidget(self.text_widgets[4], 1, 2)
        layout.addWidget(self.btn_border, 1, 3)
        layout.addWidget(self.spin_border, 1, 4)
        layout.addWidget(self.lbl_picture, 2, 0, 1, 6)
        # 12072026 The strength of a pixelate area: shown only for one, and fixed once the area is added
        self.spin_block_x = QSpinBox()
        self.spin_block_y = QSpinBox()
        self.pixelate_widgets = [QLabel(_("Block Size X")), self.spin_block_x, QLabel(_("Block Size Y")),
                                 self.spin_block_y]
        for spin in (self.spin_block_x, self.spin_block_y):
            spin.setRange(kf.MIN_BLOCK, kf.MAX_BLOCK)
            spin.setEnabled(False)
            spin.setToolTip(_("Fixed when the area was added. Delete it and add it again to change it."))
        layout.addWidget(self.pixelate_widgets[0], 3, 0)
        layout.addWidget(self.spin_block_x, 3, 1)
        layout.addWidget(self.pixelate_widgets[2], 3, 2)
        layout.addWidget(self.spin_block_y, 3, 3)
        self.btn_follow = IconButton(FOLLOW_ICON, "")
        self.set_following(False)
        self.btn_follow.clicked.connect(lambda: self.follow_requested.emit())
        self.pixelate_widgets.append(self.btn_follow)
        layout.addWidget(self.btn_follow, 4, 0, 1, 2)
        layout.setColumnStretch(5, 1)

        self.txt_text.textEdited.connect(lambda text: self._emit({"text": text}))
        self.btn_color.color_changed.connect(lambda color: self._emit({"color": color.name()}))
        self.btn_border.color_changed.connect(lambda color: self._emit({"border_color": color.name()}))
        self.spin_border.valueChanged.connect(lambda value: self._emit({"border": int(value)}))
        self.set_layer(None)

    def _emit(self, values: dict):
        if not self._loading:
            self.changed.emit(values)

    def set_following(self, running: bool):
        """12222026 While the face is being looked for, the same button stops it."""
        self.btn_follow.setText(STOP_ICON if running else FOLLOW_ICON)
        self.btn_follow.setToolTip(_("Stop following the face") if running else _(
            "Follow a face: from the playhead on, keyframes are made that keep the area on the face nearest to it"))

    def set_layer(self, layer):
        """Show a layer's fixed properties. No signal is sent."""
        self._loading = True
        try:
            is_text = layer is not None and layer.kind == kf.KIND_TEXT
            for widget in self.text_widgets:
                widget.setVisible(is_text)
            is_pixelate = layer is not None and layer.kind == kf.KIND_PIXELATE
            for widget in self.pixelate_widgets:
                widget.setVisible(is_pixelate)
            self.lbl_picture.setVisible(layer is not None and layer.kind == kf.KIND_IMAGE)
            if is_pixelate:
                self.spin_block_x.setValue(layer.static.get("block_x", kf.DEFAULT_BLOCK))
                self.spin_block_y.setValue(layer.static.get("block_y", kf.DEFAULT_BLOCK))
            self.setEnabled(layer is not None)
            if is_text:
                static = {**kf.TEXT_STATIC_DEFAULTS, **layer.static}
                if self.txt_text.text() != static["text"]:
                    self.txt_text.setText(static["text"])
                self.btn_color.set_color(static["color"])
                self.btn_border.set_color(static["border_color"])
                self.spin_border.setValue(static["border"])
            elif layer is not None and layer.kind == kf.KIND_IMAGE:
                self.lbl_picture.setText(layer.static.get("path", ""))
        finally:
            self._loading = False

    def reset_ui(self):
        self.set_layer(None)
