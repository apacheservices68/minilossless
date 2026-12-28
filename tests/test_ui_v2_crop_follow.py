# Author: Banh Vinh (@apacheservices68)
"""12222026 The Follow face button of the v2 Crop page: search, preview, changes of the box, export."""
import re
import subprocess
import time

import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import face_follow_service as follow
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg


def scan(path, start, end, frame_size, on_progress, check, **_options):
    """In place of the face detector: a face walks from x = 100 to 540 in four seconds."""
    for index in range(100):
        check()
        on_progress(index)
        yield index / 25, [follow.Sample(index / 25, 100 + 4.4 * index, 180, 60, 60, 0)]


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    path = str(tmp_path / "walk.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=4",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", path], capture_output=True, check=True)
    monkeypatch.setattr(follow, "scan_faces", scan)
    monkeypatch.setattr("app.services.crop_follow_worker.check_cuda_support", lambda: False)
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    window.set_active_video(path)
    window.tabs.setCurrentIndex(3)
    wait_until(lambda: window.engine.player.duration() > 0)
    for _round in range(5):
        app.processEvents()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def go_to(window, seconds):
    window.engine.player.setPosition(int(seconds * 1000))
    wait_until(lambda: abs(window.engine.player.position() - seconds * 1000) < 45)


def start_following(window):
    tab = window.crop_tab
    tab.right_layout.ratio_buttons["9:16"].click()
    tab.right_layout.follow_button.click()
    wait_until(lambda: tab.follow.active)
    return tab


def test_the_box_follows_the_playhead(window):
    tab = start_following(window)
    assert tab.right_layout.follow_button.isChecked() and tab.right_layout.process_button.isEnabled()
    places = []
    for seconds in (0.4, 2.0, 3.6):
        go_to(window, seconds)
        box = tab.overlay_widget.crop_rect
        assert (box.x(), box.y()) == tab.follow.camera.corner_at(tab.follow.now())
        assert tab.right_layout.pos_x_spinbox.value() == box.x() and tab.right_layout.preview.box == box
        places.append(box.x())
    assert places[0] < places[1] < places[2]


def test_a_new_size_and_a_drag_keep_following(window):
    tab = start_following(window)
    overlay = tab.overlay_widget
    go_to(window, 2.0)
    tab.right_layout.ratio_buttons["1:1"].click()
    tab.right_layout.width_spinbox.setValue(200)
    assert tab.follow.camera.size == (200, 200)
    before = overlay.crop_rect
    scale = overlay.width() / 640
    start = QPoint(round(before.center().x() * scale), round(before.center().y() * scale))
    end = start + QPoint(round(30 * scale), round(20 * scale))
    QTest.mousePress(overlay, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(overlay, end)
    QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=end)
    assert (tab.follow.offset[0], tab.follow.offset[1]) == pytest.approx((30, 20), abs=2)
    assert overlay.crop_rect.x() == pytest.approx(before.x() + 30, abs=2)
    x = overlay.crop_rect.x()
    go_to(window, 2.6)
    assert overlay.crop_rect.x() > x + 20 and tab.follow.active


def test_off_leaves_the_box_where_it_is(window):
    tab = start_following(window)
    go_to(window, 2.0)
    box = tab.overlay_widget.crop_rect
    tab.right_layout.follow_button.click()
    assert not tab.follow.active and not tab.right_layout.follow_button.isChecked()
    go_to(window, 3.0)
    assert tab.overlay_widget.crop_rect == box
    start_following(window)
    tab.right_layout.reset_button.click()
    assert not tab.follow.active


def test_export_uses_the_moving_box(window, monkeypatch):
    tab = start_following(window)
    done = []
    monkeypatch.setattr(window, "on_video_processed", lambda *args: None, raising=False)
    tab.video_processed.disconnect()
    tab.video_processed.connect(lambda source, outputs: done.append(outputs))
    tab.right_layout.process_button.click()
    assert not tab.right_layout.process_button.isEnabled()
    wait_until(lambda: done, timeout=30)
    assert re.search(r"walk_Crop_(\d\d_){5}\d\d\.mp4$", done[0][0]) and tab.right_layout.process_button.isEnabled()
    assert tab.right_layout.process_button.text() == "Crop"


def test_a_search_can_be_stopped_and_dies_with_the_video(window, monkeypatch):
    def endless(path, start, end, frame_size, on_progress, check, **_options):
        while True:
            check()
            on_progress(7)
            time.sleep(0.005)
            yield 0.0, []
    monkeypatch.setattr(follow, "scan_faces", endless)
    tab = window.crop_tab
    button = tab.right_layout.follow_button
    button.click()
    wait_until(lambda: button.text() == "Stop 7%")
    assert window.has_running_jobs() and not tab.right_layout.process_button.isEnabled()
    button.click()
    assert tab.follow.worker is None and not button.isChecked() and button.text() == "Follow face"
    assert tab.right_layout.process_button.isEnabled()
    button.click()
    monkeypatch.setattr(window, "confirm_close_video", lambda: True)
    window.close_video()
    assert tab.follow.worker is None and not window.has_running_jobs()


def test_a_box_as_large_as_the_picture_has_nowhere_to_go(window):
    tab = window.crop_tab
    tab.right_layout.place_buttons["largest"].click()
    tab.right_layout.follow_button.click()
    assert tab.follow.worker is None and not tab.right_layout.follow_button.isChecked()
