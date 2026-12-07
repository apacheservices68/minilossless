# Author: Banh Vinh (@apacheservices68)
"""A QMediaPlayer whose calls never block the Python GIL, so Qt's media threads cannot deadlock with the UI thread."""
from PyQt6.QtCore import Q_ARG, QMetaObject, Qt, QUrl
from PyQt6.QtMultimedia import QMediaPlayer


class SafeMediaPlayer(QMediaPlayer):
    """
    12072026 Why this exists: every QAudioOutput made in Python is a sip wrapper, and when Qt's FFmpeg audio thread
    destroys its renderer it calls back into Python (disconnectNotify) and waits for the GIL while it holds the
    audio output's connection mutex. If the UI thread is inside player.stop() / setSource() at that moment it holds
    the GIL and waits for the same mutex: the app freezes for good (seen after a keyframe export, when the popup is
    answered and the other tabs' players are reset).

    play, pause, stop, setSource and setPosition are therefore queued: Qt runs the real slot from the event loop,
    where the GIL is free, and the calls of one player still run in the order they were made. The player changes
    state a moment after the call returns, like it already does for loading a source.
    """

    def _queue(self, name: str, *args) -> None:
        QMetaObject.invokeMethod(self, name, Qt.ConnectionType.QueuedConnection, *args)

    def play(self) -> None:
        self._queue("play")

    def pause(self) -> None:
        self._queue("pause")

    def stop(self) -> None:
        self._queue("stop")

    def setSource(self, source: QUrl) -> None:
        self._queue("setSource", Q_ARG(QUrl, source))

    def setPosition(self, position: int) -> None:
        self._queue("setPosition", Q_ARG("qint64", int(position)))
