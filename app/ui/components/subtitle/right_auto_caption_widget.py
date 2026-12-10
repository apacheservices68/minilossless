# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget

from app.core.i18n import _
from app.services import transcribe_service


class AutoCaptionWidget(QWidget):
    """12092026 Auto caption controls: the speech model state, a Generate / Cancel button and the progress."""

    generate_requested = pyqtSignal()
    cancel_requested = pyqtSignal()
    download_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = False
        self.init_ui()
        self.refresh_model()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.lbl_model = QLabel()
        self.lbl_model.setWordWrap(True)
        self.lbl_model.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.txt_hint = QLineEdit()
        self.txt_hint.setPlaceholderText(_("Hint words (optional): names, places, rare words"))
        self.txt_hint.setToolTip(_("Words that appear in the video, so the speech model spells them right"))

        self.btn_download = QPushButton(_("Download the speech model"))

        row = QHBoxLayout()
        self.btn_generate = QPushButton(_("Generate captions"))
        self.btn_generate.setToolTip(_("Listen to the video and fill the table with the recognized speech"))
        self.btn_cancel = QPushButton(_("Cancel"))
        self.btn_cancel.setVisible(False)
        row.addWidget(self.btn_generate, 1)
        row.addWidget(self.btn_cancel)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)

        layout.addWidget(self.lbl_model)
        layout.addWidget(self.btn_download)
        layout.addWidget(self.txt_hint)
        layout.addLayout(row)
        layout.addWidget(self.progress)

        self.btn_generate.clicked.connect(self.generate_requested.emit)
        self.btn_cancel.clicked.connect(self.cancel_requested.emit)
        self.btn_download.clicked.connect(self.download_requested.emit)

    def hint(self) -> str:
        return self.txt_hint.text().strip()

    def refresh_model(self):
        """Show whether the speech model is on this computer."""
        ready = transcribe_service.is_model_ready()
        if ready:
            self.lbl_model.setText(_("Speech model: PhoWhisper medium (int8), Vietnamese"))
        else:
            self.lbl_model.setText(_("The speech model is not downloaded yet. Auto caption needs it."))
        self.btn_download.setVisible(not ready)
        self.btn_generate.setEnabled(ready and not self._running)

    def set_running(self, running: bool):
        self._running = running
        self.btn_cancel.setVisible(running)
        self.progress.setVisible(running)
        self.progress.setValue(0)
        self.btn_generate.setEnabled(not running and transcribe_service.is_model_ready())

    def set_progress(self, percent: int):
        self.progress.setValue(percent)

    def reset_ui(self):
        self.set_running(False)
        self.txt_hint.clear()
        self.refresh_model()
