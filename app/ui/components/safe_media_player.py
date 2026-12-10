# Author: Banh Vinh (@apacheservices68)
"""A QMediaPlayer whose calls never block the Python GIL, so Qt's media threads cannot deadlock with the UI thread."""
from PyQt6.QtCore import Q_ARG, QMetaObject, Qt, QUrl
from PyQt6.QtMultimedia import QMediaPlayer

from app.services import preview_service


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

    # 12072026 After a source is cleared, the queued setSource has not run yet, and a position update from the old
    # source can still arrive. The tabs read position() / duration() to draw their time label, so they would draw
    # the old duration again after the reset (the label stayed at the old total until the next Ctrl+W). Until a new
    # source is given, a cleared player reports 0 / stopped at once.
    _cleared = False

    def duration(self) -> int:
        return 0 if self._cleared else super().duration()

    def position(self) -> int:
        return 0 if self._cleared else super().position()

    def playbackState(self):
        return QMediaPlayer.PlaybackState.StoppedState if self._cleared else super().playbackState()

    def _queue(self, name: str, *args) -> None:
        QMetaObject.invokeMethod(self, name, Qt.ConnectionType.QueuedConnection, *args)

    def play(self) -> None:
        self._queue("play")

    def pause(self) -> None:
        self._queue("pause")

    def stop(self) -> None:
        self._queue("stop")

    def setSource(self, source: QUrl) -> None:
        self._cleared = source.isEmpty()
        # 12102026 A video Qt cannot decode is played from its H.264 copy
        if source.isLocalFile():
            source = QUrl.fromLocalFile(preview_service.playback_path(source.toLocalFile()))
        self._queue("setSource", Q_ARG(QUrl, source))

    def setPosition(self, position: int) -> None:
        self._queue("setPosition", Q_ARG("qint64", int(position)))
