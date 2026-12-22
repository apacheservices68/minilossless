# Author: Banh Vinh (@apacheservices68)
"""
12222026 Drop a video (or, with a video open, a subtitle file) anywhere on the window.

The events are taken from the native windows, before Qt looks for a widget under the mouse: the text fields, the tables
and the pictures of the pages accept drops of their own, and the video of the Cut page is a native window with no
widget at all.
"""
import os

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QWindow
from PyQt6.QtWidgets import QApplication

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".flv", ".webm", ".m4v", ".ts", ".mts", ".m2ts", ".wmv", ".mpg",
                    ".mpeg", ".3gp"}
SUBTITLE_EXTENSIONS = {".srt", ".vtt"}


def dropped_file(mime) -> str:
    """The first video among the files, else the first subtitle file, else ""."""
    files = [url.toLocalFile() for url in mime.urls() if url.isLocalFile()] if mime.hasUrls() else []
    for wanted in (VIDEO_EXTENSIONS, SUBTITLE_EXTENSIONS):
        for path in files:
            if os.path.splitext(path)[1].lower() in wanted and os.path.isfile(path):
                return path
    return ""


def is_subtitle(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUBTITLE_EXTENSIONS


class WindowDrop(QObject):
    dropped = pyqtSignal(str)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.accepts = lambda path: True  # the window may refuse a file for now
        window.setAcceptDrops(True)

    def watch(self):
        """Once the window is shown, and again when a page brings another native window into it."""
        handle = self.window.windowHandle()
        if handle is not None:
            for native in (handle, *handle.findChildren(QWindow)):
                native.installEventFilter(self)  # a second time is the same as once

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind not in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            return False
        path = dropped_file(event.mimeData())
        if not path or QApplication.activeModalWidget() is not None or not self.accepts(path):
            return False  # not ours: a row moved inside a table, or text put into a field
        event.setDropAction(Qt.DropAction.CopyAction)  # never "move": the file stays where it is
        event.accept()
        if kind == QEvent.Type.Drop:
            # After the event: the other program waits for the answer, and opening may ask a question
            QTimer.singleShot(0, lambda: self.dropped.emit(path))
        return True
