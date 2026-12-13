# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDoubleSpinBox, QGroupBox, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget

from app.core.i18n import _
from app.services.volume_service import DB_MAX, DB_MIN
from app.ui.components.icon_button import IconButton, action_row

SLIDER_SCALE = 10  # 12062026 The slider moves in 0.1 dB steps; the box accepts 0.001 dB


class VolumeWidget(QWidget):
    """Block to raise or lower the volume by a number of dB, with its own run button."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox(_("Volume (dB)"))
        row = QHBoxLayout()

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(1, int(DB_MAX * SLIDER_SCALE))  # 12062026 0.1 dB is the first notch
        self.slider.setValue(1)
        self.slider.setToolTip(_("Drag to change the volume"))

        self.spin = QDoubleSpinBox()
        self.spin.setRange(DB_MIN, DB_MAX)
        self.spin.setDecimals(3)
        self.spin.setSingleStep(0.5)
        self.spin.setSuffix(" dB")
        self.spin.setToolTip(_("Gain from 0.001 to 30 dB"))

        row.addWidget(QLabel("🔊"))
        row.addWidget(self.slider, 1)
        row.addWidget(self.spin)
        # 13122026 The run button lives inside the block
        self.btn_run = IconButton("🔊", _("Run Volume Change"))
        block = QVBoxLayout()
        block.addLayout(row)
        block.addLayout(action_row(self.btn_run))
        group.setLayout(block)
        layout.addWidget(group)

        self.slider.valueChanged.connect(self._slider_changed)
        self.spin.valueChanged.connect(self._spin_changed)

    def _slider_changed(self, value):
        self.spin.blockSignals(True)
        self.spin.setValue(value / SLIDER_SCALE)
        self.spin.blockSignals(False)

    def _spin_changed(self, value):
        self.slider.blockSignals(True)
        self.slider.setValue(round(value * SLIDER_SCALE))
        self.slider.blockSignals(False)

    @property
    def db(self) -> float:
        return self.spin.value()

    def reset_ui(self):
        self.spin.setValue(DB_MIN)
