# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import QComboBox, QGroupBox, QHBoxLayout, QSpinBox

from app.core.i18n import _
from app.services import stabilize_service as svc
from app.ui.components.icon_button import IconButton, icon_label


class RightStabilizeBlockWidget(QGroupBox):
    """14122026 One row: how strong the smoothing is, how much to zoom to hide the borders, and the run button."""

    def __init__(self, parent=None):
        super().__init__(_("Stabilize video"), parent)
        self._idle = True

        self.cb_level = QComboBox()
        self.cb_level.addItem(_("Light"), "light")
        self.cb_level.addItem(_("Medium"), "medium")
        self.cb_level.addItem(_("Strong"), "strong")
        self.cb_level.setCurrentIndex(1)
        self.cb_level.setToolTip(_("How strongly the shake is smoothed"))

        self.spin_zoom = QSpinBox()
        self.spin_zoom.setRange(svc.ZOOM_MIN, svc.ZOOM_MAX)
        self.spin_zoom.setValue(svc.ZOOM_DEFAULT)
        self.spin_zoom.setSuffix(" %")
        self.spin_zoom.setToolTip(_("Zoom in to hide the empty borders the correction leaves"))

        self.apply_button = IconButton("🎥", _("Stabilize the video (a new file is saved next to the original)"))

        row = QHBoxLayout(self)
        row.addWidget(icon_label("🎚️", _("Strength"), self.cb_level))
        row.addWidget(self.cb_level)
        row.addWidget(icon_label("🔍", _("Zoom"), self.spin_zoom))
        row.addWidget(self.spin_zoom)
        row.addStretch(1)
        row.addWidget(self.apply_button)
        if not svc.available():  # 12282026 The macOS package: say it here, not after the user has started the job
            self.apply_button.setToolTip(_("Not available on macOS: the FFmpeg of this package cannot stabilize"))
            self.set_idle(True)

    @property
    def level(self) -> str:
        return self.cb_level.currentData()

    @property
    def zoom(self) -> int:
        return self.spin_zoom.value()

    def set_idle(self, idle: bool):
        """The tab calls this while another job runs, so the button stays locked until all are done."""
        self._idle = idle
        self.apply_button.setEnabled(idle and svc.available())

    def reset_ui(self):
        self.cb_level.setCurrentIndex(1)
        self.spin_zoom.setValue(svc.ZOOM_DEFAULT)
        self.set_idle(True)
