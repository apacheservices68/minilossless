# Author: Banh Vinh (@apacheservices68)
"""12222026 Fit / 1:1 of the viewer, on every v2 page."""
import subprocess

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.viewer_tools import ZoomButton
from tests.helpers import needs_ffmpeg, wait_until

GRAPHICS_PAGES = (1, 4, 5, 6)  # the pages with a scene measured in video pixels


@pytest.fixture
def window(app, tmp_path):
    path = str(tmp_path / "big.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=5:duration=2",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", path],
                   capture_output=True, check=True)
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    window.set_active_video(path)
    wait_until(lambda: window.engine.player.duration() > 0)
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def button(window):
    shown = [b for b in window.tabs.currentWidget().findChildren(ZoomButton) if b.isVisible()]
    assert len(shown) == 1
    return shown[0]


def scale(view):
    return view.transform().m11() * view.devicePixelRatioF()


@needs_ffmpeg
def test_one_to_one_and_back_on_the_graphics_pages(window):
    for index in GRAPHICS_PAGES:
        window.tabs.setCurrentIndex(index)
        view = window.tabs.currentWidget().player_view.view
        wait_until(lambda: view.sceneRect().width() == 1920)
        wait_until(lambda: scale(view) < 0.7)
        button(window).click()
        assert button(window).text() == "1:1" and window.act_actual_size.isChecked()
        assert scale(view) == pytest.approx(1.0) and view.horizontalScrollBar().maximum() > 0
        button(window).click()
        assert button(window).text() == "Fit" and window.act_fit.isChecked()
        wait_until(lambda: scale(view) < 0.7)
        assert view.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff


@needs_ffmpeg
def test_the_choice_goes_with_the_page_change(window):
    window.act_actual_size.trigger()
    for index in GRAPHICS_PAGES:
        window.tabs.setCurrentIndex(index)
        assert button(window).text() == "1:1"
        assert scale(window.tabs.currentWidget().player_view.view) == pytest.approx(1.0)


@needs_ffmpeg
def test_cut_and_audio_show_a_view_that_scrolls(window):
    engine = window.engine
    for index in (0, 2):
        window.tabs.setCurrentIndex(index)
        page = window.tabs.currentWidget().player_view
        button(window).click()
        assert engine.actual_view.isVisible() and engine.actual_view.parentWidget() is page
        assert not engine.video_widget.isVisible()
        assert engine.player.videoOutput() is engine.actual_view.video_item
        wait_until(lambda: engine.actual_view.sceneRect().width() == 1920)
        assert scale(engine.actual_view) == pytest.approx(1.0)
        button(window).click()
        assert engine.video_widget.isVisible() and not engine.actual_view.isVisible()
        assert engine.player.videoOutput() is engine.video_widget


@needs_ffmpeg
def test_the_crop_box_stays_on_the_picture_while_it_moves(window):
    window.tabs.setCurrentIndex(3)
    tab = window.crop_tab
    container, overlay = tab.video_container, tab.overlay_widget
    box = overlay.crop_rect
    button(window).click()
    assert overlay.width() == round(1920 / container.devicePixelRatioF())
    assert overlay.geometry() == tab.player_view.view.geometry()
    assert overlay.crop_rect == box
    before = overlay.pos()
    wheel = QWheelEvent(QPointF(300, 300), QPointF(container.mapToGlobal(QPoint(300, 300))), QPoint(), QPoint(0, 120),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(container, wheel)
    assert overlay.pos() == before + QPoint(0, 60)
    assert tab.h_ruler.x() == overlay.x() and tab.v_ruler.y() == overlay.y()
    container.move_picture(99999, 99999)  # never past the edge of the picture
    assert overlay.pos() == container._area().topLeft()
    button(window).click()
    assert overlay.width() < 1200 and overlay.crop_rect == box
