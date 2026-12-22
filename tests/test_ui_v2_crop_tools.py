# Author: Banh Vinh (@apacheservices68)
"""12222026 Ratios, alignment, dragging and the live result of the v2 Crop page."""
import random
import subprocess

import pytest
from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtTest import QTest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui_v2 import crop_geometry as geo
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import needs_ffmpeg, wait_until

W, H = 1920, 1080


def inside(box, width=W, height=H):
    return box.x() >= 0 and box.y() >= 0 and box.x() + box.width() <= width and box.y() + box.height() <= height


def test_a_ratio_gives_the_largest_box_around_the_place(app):
    assert geo.with_ratio(QRect(384, 216, 1152, 648), 9 / 16, W, H) == QRect(656, 0, 608, 1080)
    assert geo.with_ratio(QRect(0, 0, 100, 100), 9 / 16, W, H).x() == 0
    assert geo.with_ratio(QRect(5, 6, 70, 80), None, W, H) == QRect(5, 6, 70, 80)
    assert geo.largest(16 / 9, 1080, 1920) == (1080, 608)


def test_alignment(app):
    box = QRect(100, 100, 400, 200)
    corners = {name: geo.align(box, name, W, H).topLeft() for name in ("left", "right", "top", "bottom", "center")}
    assert corners == {"left": QPoint(0, 100), "right": QPoint(1520, 100), "top": QPoint(100, 0),
                       "bottom": QPoint(100, 880), "center": QPoint(760, 440)}


def test_a_typed_size_keeps_the_ratio_and_stays_inside(app):
    box = QRect(656, 0, 608, 1080)
    assert geo.with_size(box, 9 / 16, W, H, w=304, h=1080).size() == QRect(0, 0, 304, 540).size()
    assert geo.with_size(box, 9 / 16, W, H, w=608, h=540).size() == QRect(0, 0, 304, 540).size()
    assert geo.with_size(box, 9 / 16, W, H, w=1900, h=1080).size() == box.size()  # too wide: the largest
    assert geo.with_size(QRect(1800, 0, 100, 100), None, W, H, w=300, h=100) == QRect(1620, 0, 300, 100)


@pytest.mark.parametrize("ratio", [r for r in geo.RATIOS.values()])
def test_any_drag_stays_inside_and_keeps_the_ratio(app, ratio):
    rng = random.Random(7)
    for _count in range(1500):
        box = geo.with_ratio(QRect(rng.randrange(900), rng.randrange(500), 200, 300), ratio, W, H)
        if ratio is not None:
            box = geo.with_size(box, ratio, W, H, w=rng.randrange(60, 500), h=box.height())
        handle = rng.choice(sorted(geo.HANDLES))
        point = QPoint(rng.randrange(-300, W + 300), rng.randrange(-300, H + 300))
        new = geo.resized(box, handle, point, ratio, W, H)
        assert inside(new) and new.width() > 0 and new.height() > 0, (box, handle, point, new)
        if ratio is not None and min(new.width(), new.height()) > 40:
            assert new.width() / new.height() == pytest.approx(ratio, rel=0.06), (box, handle, point, new)
        # The opposite corner or side does not move
        if handle[0] > 0:
            assert new.x() == box.x()
        if handle[0] < 0:
            assert new.x() + new.width() == box.x() + box.width()
        assert inside(geo.drawn(QPoint(rng.randrange(W), rng.randrange(H)), point, ratio, W, H))


@pytest.fixture
def window(app, tmp_path):
    path = str(tmp_path / "bars.mp4")
    # 640x360 with a 480x360 picture: 80 pixels of black at the left and at the right
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc2=size=480x360:rate=10:duration=4",
                    "-vf", "pad=640:360:80:0:black", "-pix_fmt", "yuv420p", "-c:v", "libx264", path],
                   capture_output=True, check=True)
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


def fields(tab):
    right = tab.right_layout
    return tuple(s.value() for s in (right.pos_x_spinbox, right.pos_y_spinbox, right.width_spinbox, right.height_spinbox))


@needs_ffmpeg
def test_ratio_and_place_buttons_reach_the_fields_the_crop_reads(window):
    tab = window.crop_tab
    tab.right_layout.ratio_buttons["9:16"].click()
    assert fields(tab) == (219, 0, 202, 360)
    tab.right_layout.place_buttons["left"].click()
    assert fields(tab) == (0, 0, 202, 360)
    tab.right_layout.width_spinbox.setValue(100)
    assert fields(tab)[2:] == (100, 178)
    tab.right_layout.place_buttons["largest"].click()
    assert fields(tab)[2:] == (202, 360)
    tab.right_layout.reset_button.click()
    assert tab.right_layout.ratio_buttons["free"].isChecked() and fields(tab) == (128, 72, 384, 216)


@needs_ffmpeg
def test_the_mouse_moves_resizes_and_draws(window):
    tab = window.crop_tab
    overlay = tab.overlay_widget
    scale = overlay.width() / 640

    def drag(start, end):
        points = [QPoint(round(x * scale), round(y * scale)) for x, y in (start, end)]
        QTest.mousePress(overlay, Qt.MouseButton.LeftButton, pos=points[0])
        QTest.mouseMove(overlay, points[1])
        QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=points[1])

    drag((320, 180), (340, 190))  # inside: move
    assert fields(tab) == pytest.approx((148, 82, 384, 216), abs=2)
    drag((532, 298), (432, 248))  # the bottom right handle: resize
    assert fields(tab) == pytest.approx((148, 82, 284, 166), abs=2)
    drag((500, 300), (600, 350))  # outside: a new box
    assert fields(tab) == pytest.approx((500, 300, 100, 50), abs=2)
    box = fields(tab)
    QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
    assert fields(tab) == box  # a click does not throw the box away


@needs_ffmpeg
def test_the_result_shows_the_box_live(app, window):
    tab = window.crop_tab
    preview = tab.right_layout.preview
    tab.right_layout.ratio_buttons["9:16"].click()
    assert preview.lbl_size.text() == "202 × 360"
    assert preview.view.scene() is tab.player_view.scene
    assert preview.view.width() / preview.view.height() == pytest.approx(202 / 360, abs=0.02)
    shown = preview.view.mapToScene(preview.view.viewport().rect()).boundingRect()
    assert shown.center().x() == pytest.approx(219 + 101, abs=4) and shown.width() == pytest.approx(202, abs=6)
    window.close_video()
    assert preview.lbl_size.text() == "" and not preview.view.isVisible()


@needs_ffmpeg
def test_black_bars_button_fits_the_box_to_the_picture(window):
    tab = window.crop_tab
    tab.right_layout.ratio_buttons["1:1"].click()
    tab.right_layout.bars_button.click()
    assert not tab.right_layout.bars_button.isEnabled()
    wait_until(lambda: tab.bars_worker is None)
    assert fields(tab) == pytest.approx((80, 0, 480, 360), abs=2)
    assert tab.right_layout.bars_button.isEnabled() and tab.right_layout.ratio_buttons["free"].isChecked()


@needs_ffmpeg
def test_closing_the_video_stops_the_search(window):
    tab = window.crop_tab
    tab.right_layout.bars_button.click()
    window.close_video()
    assert tab.bars_worker is None and tab.right_layout.bars_button.isEnabled()
