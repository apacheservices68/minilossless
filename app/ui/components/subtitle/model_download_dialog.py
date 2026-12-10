# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QVBoxLayout

from app.core.i18n import _
from app.services import model_download_service
from app.services.model_download_worker import ModelDownloadWorker

MB = 1024 * 1024


class ModelDownloadDialog(QDialog):
    """
    12102026 First use of Auto caption: downloads the speech model with a progress bar. Closing it while the
    download runs asks first. Accepted means the model is ready.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = None
        self.setWindowTitle(_("Downloading the speech model"))
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        self.lbl_info = QLabel(_(
            "Auto caption needs a speech model. It is being downloaded now (about {size} MB, only once). "
            "Please keep this window open.").format(size=model_download_service.total_size() // MB))
        self.lbl_info.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.lbl_status = QLabel()
        self.lbl_status.setWordWrap(True)

        row = QHBoxLayout()
        self.btn_retry = QPushButton(_("Try again"))
        self.btn_retry.setVisible(False)
        self.btn_close = QPushButton(_("Cancel"))
        row.addStretch()
        row.addWidget(self.btn_retry)
        row.addWidget(self.btn_close)

        layout.addWidget(self.lbl_info)
        layout.addWidget(self.progress)
        layout.addWidget(self.lbl_status)
        layout.addLayout(row)

        self.btn_retry.clicked.connect(self.start)
        self.btn_close.clicked.connect(self.reject)

    def is_downloading(self) -> bool:
        return self.worker is not None

    def start(self):
        if self.worker is not None:
            return
        self.btn_retry.setVisible(False)
        self.lbl_status.setText(_("Connecting..."))
        self.worker = ModelDownloadWorker()
        self.worker.progress.connect(self.on_progress)
        self.worker.finished_signal.connect(self.on_finished)
        self.worker.start()

    def on_progress(self, done, total):
        if total:
            self.progress.setValue(int(done * 1000 / total))
            self.lbl_status.setText(_("{done} of {total} MB").format(done=done // MB, total=total // MB))

    def on_finished(self, success, error):
        if self.worker is None:
            return  # already stopped by abort()
        self._drop_worker()
        if success:
            self.accept()
        elif error:
            self.lbl_status.setText(_("Download failed: {error}").format(error=error))
            self.btn_retry.setVisible(True)

    def _drop_worker(self):
        worker, self.worker = self.worker, None
        worker.wait()
        worker.deleteLater()

    def abort(self):
        """Stop the download without asking (the app is closing)."""
        if self.worker is not None:
            self.worker.cancel()
            self._drop_worker()

    def reject(self):
        """Close button, Esc and the window's X all come here."""
        if self.worker is not None:
            answer = QMessageBox.question(
                self, _("Stop the download?"),
                _("If you close this window, you will not be able to use Auto caption. Stop the download?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if not self.isVisible():
                return  # the download finished while the question was open
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.abort()
        super().reject()
