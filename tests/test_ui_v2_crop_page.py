# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 Crop page runs the v1 CropVideoTab logic on the shared player."""
import subprocess

import pytest

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.crop.crop_video_tab import CropVideoTab
from app.ui_v2.crop_page import CropPageV2
from app.ui_v2.label_button import LabelButton
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import wait_until

CROP = 3


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1300, 800)
    window.show()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


@pytest.fixture
def video(tmp_path):
    path = str(tmp_path / "a.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=4",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", path], capture_output=True, check=True)
    return path


def test_the_v1_class_is_put_back_and_the_page_is_v2(window):
    assert main_window_module.CropVideoTab is CropVideoTab
    assert type(window.crop_tab) is CropPageV2


def test_the_page_uses_the_shared_player(window):
    assert window.crop_tab.video_player_widget.player is window.engine.player
    assert window.crop_tab.video_container.video_widget is window.crop_tab.video_player_widget.view


def test_buttons_are_text_buttons(window):
    layout = window.crop_tab.right_layout
    assert isinstance(layout.process_button, LabelButton)
    assert layout.process_button.text() == "Crop" and layout.reset_button.text() == "Reset"


def test_the_player_draws_in_the_graphics_item_on_this_page_only(window):
    """A native video widget would cover the crop overlay, so Crop uses a graphics item (as v1 does)."""
    view = window.crop_tab.video_player_widget
    window.tabs.setCurrentIndex(CROP)
    assert window.engine.player.videoOutput() is view.video_item
    window.tabs.setCurrentIndex(0)
    assert window.engine.player.videoOutput() is window.engine.video_widget


def test_the_graphics_item_has_the_display_size_of_the_video(window, video):
    window.set_active_video(video)
    window.tabs.setCurrentIndex(CROP)
    item = window.crop_tab.video_player_widget.video_item
    assert (item.size().width(), item.size().height()) == (160, 90)


def test_a_video_sets_the_crop_box_and_reset_restores_it(window, video):
    window.set_active_video(video)
    window.tabs.setCurrentIndex(CROP)
    tab = window.crop_tab
    spin = tab.right_layout
    assert (spin.width_spinbox.value(), spin.height_spinbox.value()) == (96, 54)  # 60% of 160x90
    spin.width_spinbox.setValue(50)
    assert tab.overlay_widget.crop_rect.width() == 50
    tab.reset_crop_to_default()
    assert spin.width_spinbox.value() == 96 and tab.overlay_widget.crop_rect.width() == 96


def test_no_sideways_overflow_in_the_right_column(window):
    window.tabs.setCurrentIndex(CROP)
    layout = window.crop_tab.right_layout
    assert layout.minimumSizeHint().width() <= layout.width()


def test_the_page_uses_the_v2_rulers(window):
    from app.ui_v2.ruler_v2 import RulerV2
    tab = window.crop_tab
    assert isinstance(tab.h_ruler, RulerV2) and isinstance(tab.v_ruler, RulerV2)
    tab.h_ruler.set_range(10, 50)
    tab.h_ruler.grab()  # paints without error, with the crop span and its tags
