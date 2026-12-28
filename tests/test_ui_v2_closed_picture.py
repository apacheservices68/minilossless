# Author: Banh Vinh (@apacheservices68)
"""12282026 A closed video leaves no picture on any page, also on the pages that are not open."""
import pytest
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtMultimedia import QVideoFrame

from app.ui_v2.main_window_v2 import MainWindowV2


@pytest.fixture
def window(app):
    window = MainWindowV2()
    yield window
    window.close()


def fill_every_page(window):
    """Show a picture on every page, in Fit and in 1:1, as if the user had been there. Returns the sinks."""
    picture = QImage(64, 36, QImage.Format.Format_RGB32)
    picture.fill(QColor("white"))
    sinks = []
    for actual in (True, False):
        window.engine.set_actual_size(actual)
        for index in range(window.tabs.count()):
            window.tabs.setCurrentIndex(index)
            sink = window.engine.player.videoSink()
            sink.setVideoFrame(QVideoFrame(picture))
            sinks.append(sink)
    assert len({id(sink) for sink in sinks}) > 4
    assert all(sink.videoFrame().isValid() for sink in sinks)
    return sinks


@pytest.mark.parametrize("closed_on", range(7))
def test_closing_the_video_empties_every_page(window, closed_on):
    sinks = fill_every_page(window)
    window.tabs.setCurrentIndex(closed_on)
    window.act_close.trigger()  # Ctrl+W
    assert not any(sink.videoFrame().isValid() for sink in sinks)


def test_another_video_empties_every_page(window, monkeypatch):
    monkeypatch.setattr("app.ui_v2.shared_player.show_first_frame", lambda player: None)
    monkeypatch.setattr(type(window.engine.player), "setSource", lambda self, url: None)
    sinks = fill_every_page(window)
    window.engine.load("/tmp/other.mp4")
    assert not any(sink.videoFrame().isValid() for sink in sinks)
