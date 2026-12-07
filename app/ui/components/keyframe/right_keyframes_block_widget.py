# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QTimeEdit, QVBoxLayout, QWidget,
)

from app.core.i18n import N_, _
from app.services import keyframe_service as kf
from app.ui.components.icon_button import IconButton
from app.ui.components.subtitle.right_edit_block_widget import TIME_FORMAT, to_qtime, to_seconds

from .keyframe_bar_widget import KeyframeBar

DIM_STYLE = "color: #8a8a8a;"


class RightKeyframesBlockWidget(QGroupBox):
    """
    The keyframes of the selected layer, like the effect panel of Kdenlive: a bar with a diamond per keyframe,
    previous / add-or-delete / next buttons, and the values at the playhead.
    """

    seek_requested = pyqtSignal(int)  # milliseconds
    previous_requested = pyqtSignal()
    next_requested = pyqtSignal()
    toggle_requested = pyqtSignal()
    value_edited = pyqtSignal(str, float)  # field name, value
    interpolation_changed = pyqtSignal(str)
    apply_requested = pyqtSignal()
    range_changed = pyqtSignal(float, object)  # visible from, visible to (None: until the end)

    FIELD_LABELS = {"x": N_("X"), "y": N_("Y"), "w": N_("Width"), "h": N_("Height"), "font_size": N_("Size"),
                    "angle": N_("Rotation"), "opacity": N_("Opacity %")}
    FIELD_ORDER = ("x", "y", "w", "h", "font_size", "angle", "opacity")

    def __init__(self, parent=None):
        super().__init__(_("Keyframes"), parent)
        self._loading = False
        self.init_ui()
        self.set_layer_view(None)

    def init_ui(self):
        layout = QVBoxLayout(self)
        self.bar = KeyframeBar()
        layout.addWidget(self.bar)

        buttons = QHBoxLayout()
        self.btn_previous = IconButton("⏮️", _("Go to the previous keyframe"))
        self.btn_toggle = IconButton("◆", _("Add a keyframe at the playhead"))
        self.btn_next = IconButton("⏭️", _("Go to the next keyframe"))
        self.cb_interpolation = QComboBox()
        self.cb_interpolation.addItem(_("Linear"), kf.INTERP_LINEAR)
        self.cb_interpolation.addItem(_("Discrete"), kf.INTERP_DISCRETE)
        self.cb_interpolation.addItem(_("Smooth"), kf.INTERP_SMOOTH)
        self.cb_interpolation.setToolTip(_("How the values change between two keyframes"))
        self.btn_apply = IconButton("🎬", _("Apply (draw the layers into a new video)"))
        buttons.addWidget(self.btn_previous)
        buttons.addWidget(self.btn_toggle)
        buttons.addWidget(self.btn_next)
        buttons.addWidget(self.cb_interpolation, 1)
        buttons.addWidget(self.btn_apply)
        layout.addLayout(buttons)

        grid = QGridLayout()
        self.labels, self.spins = {}, {}
        ranges = {"x": (-20000, 20000, 1, 0), "y": (-20000, 20000, 1, 0), "w": (kf.MIN_BOX, 20000, 1, 0),
                  "h": (kf.MIN_BOX, 20000, 1, 0), "font_size": (1, 1000, 1, 0),
                  "angle": (-3600, 3600, 1, 1), "opacity": (0, 100, 5, 0)}
        for row, name in enumerate(self.FIELD_ORDER):
            low, high, step, decimals = ranges[name]
            spin = QDoubleSpinBox()
            spin.setRange(low, high)
            spin.setSingleStep(step)
            spin.setDecimals(decimals)
            spin.setKeyboardTracking(False)
            label = QLabel(_(self.FIELD_LABELS[name]))
            grid.addWidget(label, row // 2, (row % 2) * 2)
            grid.addWidget(spin, row // 2, (row % 2) * 2 + 1)
            self.labels[name], self.spins[name] = label, spin
            spin.valueChanged.connect(lambda value, field=name: self._edited(field, value))
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        layout.addLayout(grid)

        visible = QWidget()
        visible_row = QHBoxLayout(visible)
        visible_row.setContentsMargins(0, 0, 0, 0)
        self.time_from = QTimeEdit()
        self.time_to = QTimeEdit()
        for edit in (self.time_from, self.time_to):
            edit.setDisplayFormat(TIME_FORMAT)
            edit.setKeyboardTracking(False)
        self.chk_until_end = QCheckBox(_("Until the end"))
        self.chk_until_end.setChecked(True)
        visible_row.addWidget(QLabel(_("Show from")))
        visible_row.addWidget(self.time_from)
        visible_row.addWidget(QLabel(_("to")))
        visible_row.addWidget(self.time_to)
        visible_row.addWidget(self.chk_until_end)
        layout.addWidget(visible)

        self.bar.seek_requested.connect(self.seek_requested.emit)
        self.btn_previous.clicked.connect(self.previous_requested.emit)
        self.btn_next.clicked.connect(self.next_requested.emit)
        self.btn_toggle.clicked.connect(self.toggle_requested.emit)
        self.btn_apply.clicked.connect(self.apply_requested.emit)
        self.cb_interpolation.activated.connect(
            lambda _index: self.interpolation_changed.emit(self.cb_interpolation.currentData()))
        self.time_from.timeChanged.connect(lambda _time: self._range_edited())
        self.time_to.timeChanged.connect(lambda _time: self._range_edited())
        self.chk_until_end.toggled.connect(lambda _checked: self._range_edited())

    # ---- showing a layer ----
    def set_layer_view(self, layer, values=None, on_keyframe=False, previous=None, following=None,
                       duration_ms=0, position_ms=0):
        """Show what the layer is like at the playhead. No signal is sent. `layer` None means nothing selected."""
        self._loading = True
        try:
            has_layer = layer is not None
            kind = layer.kind if has_layer else kf.KIND_TEXT
            shown = kf.FIELDS[kind] if has_layer else ()
            for name in self.FIELD_ORDER:
                active = has_layer and name in shown and name in (values or {})
                self.labels[name].setVisible(has_layer and name in shown and (kind != kf.KIND_IMAGE or name == "opacity"))
                self.spins[name].setVisible(has_layer and name in shown and (kind != kf.KIND_IMAGE or name == "opacity"))
                self.spins[name].setEnabled(has_layer)
                self.spins[name].setStyleSheet("" if on_keyframe else DIM_STYLE)
                if active:
                    value = values[name] * 100 if name == "opacity" else values[name]
                    self.spins[name].setValue(value)
            for widget in (self.btn_toggle, self.btn_previous, self.btn_next, self.time_from, self.time_to,
                           self.chk_until_end):
                widget.setEnabled(has_layer)
            self.btn_previous.setEnabled(has_layer and previous is not None)
            self.btn_next.setEnabled(has_layer and following is not None)
            # 12072026 A pixelate area keeps the interpolation it was added with
            self.cb_interpolation.setEnabled(has_layer and kind != kf.KIND_PIXELATE)
            if has_layer:
                self.cb_interpolation.setCurrentIndex(max(0, self.cb_interpolation.findData(layer.interp)))
            self.btn_toggle.setText("◇" if on_keyframe else "◆")
            self.btn_toggle.setToolTip(_("Delete the keyframe at the playhead") if on_keyframe
                                       else _("Add a keyframe at the playhead"))
            self.btn_toggle.setEnabled(has_layer and not (on_keyframe and len(layer.keyframes) <= 1))
            if has_layer:
                self.time_from.setTime(to_qtime(layer.start))
                self.time_to.setTime(to_qtime(layer.end if layer.end is not None else duration_ms / 1000.0))
                self.chk_until_end.setChecked(layer.end is None)
                self.time_to.setEnabled(layer.end is not None)
            self.bar.set_data(duration_ms, [key.time for key in layer.keyframes] if has_layer else [], position_ms,
                              layer.start if has_layer else 0.0, layer.end if has_layer else None, has_layer)
        finally:
            self._loading = False

    # ---- edits ----
    def _edited(self, name: str, value: float):
        if not self._loading:
            self.value_edited.emit(name, value / 100.0 if name == "opacity" else value)

    def _range_edited(self):
        if self._loading:
            return
        self.time_to.setEnabled(not self.chk_until_end.isChecked())
        start = to_seconds(self.time_from.time())
        end = None if self.chk_until_end.isChecked() else to_seconds(self.time_to.time())
        self.range_changed.emit(start, end)

    def reset_ui(self):
        self.set_layer_view(None)
