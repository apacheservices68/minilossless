# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QSpinBox

from app.core.i18n import _
from app.services import keyframe_service as kf


class PixelateDialog(QDialog):
    """12072026 Asked once when a pixelate area is added: its block size and interpolation cannot be changed later."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Add pixelate"))
        form = QFormLayout(self)
        self.spin_x = QSpinBox()
        self.spin_y = QSpinBox()
        for spin in (self.spin_x, self.spin_y):
            spin.setRange(kf.MIN_BLOCK, kf.MAX_BLOCK)
            spin.setValue(kf.DEFAULT_BLOCK)
        self.cb_interpolation = QComboBox()
        self.cb_interpolation.addItem(_("Linear"), kf.INTERP_LINEAR)
        self.cb_interpolation.addItem(_("Discrete"), kf.INTERP_DISCRETE)
        self.cb_interpolation.addItem(_("Smooth"), kf.INTERP_SMOOTH)
        form.addRow(_("Block Size X"), self.spin_x)
        form.addRow(_("Block Size Y"), self.spin_y)
        form.addRow(_("Interpolation"), self.cb_interpolation)
        note = QLabel(_("They cannot be changed after the area is added. To change them, delete it and add it again."))
        note.setWordWrap(True)
        form.addRow(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self) -> tuple:
        return self.spin_x.value(), self.spin_y.value(), self.cb_interpolation.currentData()
