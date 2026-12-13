# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QDoubleSpinBox, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout

from app.core.i18n import _
from app.services import periodic_cut_service as svc
from app.ui.components.icon_button import IconButton, action_row


class RightPeriodicCutBlockWidget(QGroupBox):
    """Keep the first part of every cycle of the video; the timeline shows what stays and what goes."""
    values_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(_("Cut multiple segments"), parent)
        self._idle = True
        self._duration = 0.0
        layout = QVBoxLayout(self)

        self.spin_keep = self._add_row(layout, _("Keep length (s)"), svc.DEFAULT_KEEP,
                                       _("Seconds kept at the start of every cycle"))
        self.spin_period = self._add_row(layout, _("Repeat every (s)"), svc.DEFAULT_PERIOD,
                                         _("Seconds from the start of one kept segment to the start of the next"))

        self.lbl_info = QLabel()
        self.lbl_info.setWordWrap(True)
        layout.addWidget(self.lbl_info)
        self.lbl_error = QLabel()
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setStyleSheet("color: #ff6b6b;")
        layout.addWidget(self.lbl_error)

        self.apply_button = IconButton("✂️", _("Cut Multiple Segments"))
        layout.addLayout(action_row(self.apply_button))

        self.spin_keep.valueChanged.connect(self._on_changed)
        self.spin_period.valueChanged.connect(self._on_changed)
        self._on_changed()

    @staticmethod
    def _add_row(layout, title, value, tooltip):
        row = QHBoxLayout()
        label = QLabel(title)
        spin = QDoubleSpinBox()
        spin.setDecimals(2)
        spin.setSingleStep(0.5)
        spin.setRange(0.0, svc.MAX_SECONDS)
        spin.setValue(value)
        label.setToolTip(tooltip)
        spin.setToolTip(tooltip)
        row.addWidget(label)
        row.addWidget(spin, 1)
        layout.addLayout(row)
        return spin

    # --- values ---
    def keep(self) -> float:
        return self.spin_keep.value()

    def period(self) -> float:
        return self.spin_period.value()

    def error(self) -> str:
        return svc.validate(self.keep(), self.period())

    def ranges(self) -> list:
        """Kept (start, end) seconds for the timeline; empty while the form is invalid."""
        return svc.keep_ranges(self._duration, self.keep(), self.period())

    def set_duration(self, seconds: float):
        seconds = max(0.0, seconds)
        # 13122026 The tab calls this from values_changed too: stop here when nothing changed, or it loops
        if seconds == self._duration:
            return
        self._duration = seconds
        self._on_changed()

    # --- behaviour ---
    def _on_changed(self, *args):
        error = self.error()
        self.lbl_error.setText(error)
        self.lbl_error.setVisible(bool(error))
        if error or self._duration <= 0:
            self.lbl_info.setText("")
        else:
            count = len(self.ranges())
            total = svc.output_duration(self._duration, self.keep(), self.period())
            self.lbl_info.setText(_("{count} segments, output about {seconds:.1f} s").format(count=count, seconds=total))
        self._update_state()
        self.values_changed.emit()

    def _update_state(self):
        self.apply_button.setEnabled(not self.error() and self._idle)

    def set_idle(self, idle: bool):
        self._idle = idle
        self._update_state()

    def reset_ui(self):
        self._duration = 0.0
        self.spin_keep.setValue(svc.DEFAULT_KEEP)
        self.spin_period.setValue(svc.DEFAULT_PERIOD)
        self.set_idle(True)
        self._on_changed()
