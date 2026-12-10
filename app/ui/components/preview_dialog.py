# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QEventLoop, Qt
from PyQt6.QtWidgets import QProgressDialog

from app.core.i18n import _
from app.services import preview_service
from app.services.preview_worker import PreviewWorker


def prepare_preview(parent, path: str, log=lambda text: None) -> None:
    """12102026 Before a video the players cannot show is loaded, make its H.264 copy behind a progress dialog."""
    if not preview_service.needs_preview(path):
        return
    dialog = QProgressDialog(_("This video uses AV1. Preparing a preview copy so you can see it..."),
                             _("Cancel"), 0, 100, parent)
    dialog.setWindowTitle(_("Preparing the preview"))
    dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
    dialog.setMinimumDuration(0)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)

    worker = PreviewWorker(path)
    loop = QEventLoop()
    result = []
    worker.progress.connect(dialog.setValue)
    worker.finished_signal.connect(lambda ok, text: (result.append((ok, text)), loop.quit()))
    dialog.canceled.connect(worker.cancel)
    dialog.show()
    worker.start()
    loop.exec()
    worker.wait()
    dialog.canceled.disconnect()  # closing the dialog below must not count as a cancel
    dialog.close()
    dialog.deleteLater()

    ok, text = result[0]
    if ok:
        preview_service.use_preview(path, text)
        log(_("The preview copy is only used for playback; processing uses your original file."))
    elif text:
        log(_("The preview could not be made: {error}").format(error=text))
    else:
        log(_("No preview was made, so the picture may stay black."))
