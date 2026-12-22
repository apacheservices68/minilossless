# Author: Banh Vinh (@apacheservices68)
"""12222026 Colour and fade tool of the Resize & Rotate page, with a still picture that shows the result."""
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QDoubleSpinBox, QGridLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from app.core.i18n import _
from app.services.color_service import FADE_MAX, ColorOptions, ColorPreviewWorker

PREVIEW_HEIGHT = 120
PREVIEW_DELAY_MS = 200


class ColorBlock(QWidget):
    def __init__(self, position, parent=None):
        """`position`: returns the time of the player in seconds."""
        super().__init__(parent)
        self.setObjectName("clear")
        self.position = position
        self.video_path = ""
        self.worker = None
        self.picture = QPixmap()
        self.preview = QLabel()
        self.preview.setFixedHeight(PREVIEW_HEIGHT)
        self.preview.setMinimumWidth(1)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setToolTip(_("The picture at the playhead with these colours"))

        self.sliders, self.numbers = {}, {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        for row, (name, text) in enumerate((("brightness", _("Brightness")), ("contrast", _("Contrast")),
                                            ("saturation", _("Saturation")), ("warmth", _("Warmth")))):
            slider, number = QSlider(Qt.Orientation.Horizontal), QLabel("0")
            slider.setRange(-100, 100)
            number.setFixedWidth(32)
            number.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            slider.valueChanged.connect(lambda value, label=number: label.setText(f"{value:+d}" if value else "0"))
            slider.valueChanged.connect(self.refresh_later)
            for column, widget in enumerate((QLabel(text), slider, number)):
                grid.addWidget(widget, row, column)
            self.sliders[name], self.numbers[name] = slider, number
        self.spin_fade_in, self.spin_fade_out = self._fade_box(), self._fade_box()
        for row, (text, box) in enumerate(((_("Fade in"), self.spin_fade_in), (_("Fade out"), self.spin_fade_out)), 4):
            grid.addWidget(QLabel(text), row, 0)
            grid.addWidget(box, row, 1, 1, 2)
        self.btn_reset = QPushButton(_("Reset"))
        self.btn_reset.setToolTip(_("Put the colours and the fades back to zero"))
        self.btn_reset.clicked.connect(self.reset_values)
        grid.addWidget(self.btn_reset, 6, 0, 1, 3, Qt.AlignmentFlag.AlignRight)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 10)
        layout.setSpacing(8)
        layout.addWidget(self.preview)
        layout.addLayout(grid)

        self.apply_button = QPushButton(_("Apply colours"))
        self.apply_button.setToolTip(_("Save a new video with these colours and fades"))
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(PREVIEW_DELAY_MS)
        self.timer.timeout.connect(self.refresh)

    @staticmethod
    def _fade_box() -> QDoubleSpinBox:
        box = QDoubleSpinBox()
        box.setRange(0, FADE_MAX)
        box.setSingleStep(0.5)
        box.setDecimals(1)
        box.setSuffix(_(" s"))
        box.setSpecialValueText(_("Off"))
        box.setToolTip(_("From or to a black, silent picture"))
        return box

    def options(self) -> ColorOptions:
        return ColorOptions(**{name: slider.value() for name, slider in self.sliders.items()},
                            fade_in=self.spin_fade_in.value(), fade_out=self.spin_fade_out.value())

    def reset_values(self):
        for box in (*self.sliders.values(), self.spin_fade_in, self.spin_fade_out):
            box.setValue(0)

    def set_idle(self, idle: bool):
        self.apply_button.setEnabled(idle)

    # ----- the still picture -----
    def set_video(self, path: str):
        self.video_path = path or ""
        self.picture = QPixmap()
        self.preview.clear()
        self.refresh_later()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_later()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.show_picture()

    def refresh_later(self, *_args):
        if self.isVisible() and self.video_path:
            self.timer.start()

    def refresh(self):
        """One FFmpeg at a time; a change made meanwhile is drawn when it is done."""
        if not self.isVisible() or not self.video_path:
            return
        if self.worker is not None:
            self.timer.start()
            return
        self.worker = ColorPreviewWorker(self.video_path, self.position(), self.options())
        self.worker.finished.connect(self.on_picture)
        self.worker.start()

    def on_picture(self):
        worker, self.worker = self.worker, None
        if worker is None:
            return
        worker.wait()
        if worker.args[0] == self.video_path and worker.png:
            self.picture.loadFromData(worker.png)
            self.show_picture()
        worker.deleteLater()

    def show_picture(self):
        if not self.picture.isNull():
            self.preview.setPixmap(self.picture.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                       Qt.TransformationMode.SmoothTransformation))

    def stop(self):
        """Qt aborts the process when a running thread is destroyed."""
        self.timer.stop()
        if self.worker is not None:
            self.worker.finished.disconnect(self.on_picture)
            self.worker.wait()
            self.worker = None
