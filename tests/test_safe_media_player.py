# Author: Banh Vinh (@apacheservices68)
"""SafeMediaPlayer: calls are queued (no GIL held while Qt tears a player down) but keep their order."""
import time

import pytest
from PyQt6.QtCore import QUrl
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer

from app.ui.components.safe_media_player import SafeMediaPlayer
from tests.helpers import needs_ffmpeg
from tests.test_keyframe_export_worker import make_clip


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


def test_it_is_a_media_player(app):
    assert issubclass(SafeMediaPlayer, QMediaPlayer)


@needs_ffmpeg
def test_calls_run_later_in_the_order_they_were_made(app, tmp_path):
    clip = make_clip(tmp_path / "c.mp4", seconds=2)
    player = SafeMediaPlayer()
    player.setAudioOutput(QAudioOutput())
    player.setSource(QUrl.fromLocalFile(clip))
    assert player.source().isEmpty()  # queued: nothing has happened yet
    pump(app, 0.8)
    assert not player.source().isEmpty()
    player.setPosition(1000)
    player.play()
    pump(app, 0.5)
    assert player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
    player.pause()
    player.stop()
    player.setSource(QUrl())  # stop, then clear: still in that order after the queue runs
    pump(app, 0.5)
    assert player.playbackState() == QMediaPlayer.PlaybackState.StoppedState and player.source().isEmpty()


@needs_ffmpeg
def test_a_player_deleted_with_calls_pending_does_not_crash(app, tmp_path):
    clip = make_clip(tmp_path / "c.mp4", seconds=2)
    player = SafeMediaPlayer()
    player.setSource(QUrl.fromLocalFile(clip))
    player.play()
    player.deleteLater()
    del player
    pump(app, 0.5)


@needs_ffmpeg
def test_a_cleared_player_reports_zero_at_once_even_while_the_old_source_is_playing(app, tmp_path):
    clip = make_clip(tmp_path / "c.mp4", seconds=3)
    player = SafeMediaPlayer()
    player.setAudioOutput(QAudioOutput())
    player.setSource(QUrl.fromLocalFile(clip))
    pump(app, 0.8)
    player.play()
    pump(app, 0.6)
    assert player.duration() > 0 and player.position() > 0
    player.setSource(QUrl())  # queued: the old source is still the real one for a moment
    assert (player.duration(), player.position()) == (0, 0)
    assert player.playbackState() == QMediaPlayer.PlaybackState.StoppedState
    pump(app, 0.5)
    assert (player.duration(), player.position()) == (0, 0)
    player.setSource(QUrl.fromLocalFile(clip))  # a new source ends the "cleared" state
    pump(app, 0.8)
    assert player.duration() > 0
