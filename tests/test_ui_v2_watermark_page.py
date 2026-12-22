# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 Watermark & AI page runs the v1 AdvanceWatermarkTab logic on the shared player."""
import subprocess

import pytest

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.advance_watermark_tab import AdvanceWatermarkTab
from app.ui_v2.label_button import LabelButton
from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.watermark_page import WatermarkPageV2

PAGE = 1


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1300, 800)
    window.show()
    window.tabs.setCurrentIndex(PAGE)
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
    assert main_window_module.AdvanceWatermarkTab is AdvanceWatermarkTab
    assert type(window.advance_tab) is WatermarkPageV2


def test_the_player_draws_in_the_scene_of_the_overlays_on_this_page_only(window):
    view = window.advance_tab.video_player_widget
    assert view.player is window.engine.player
    assert window.engine.player.videoOutput() is view.video_item
    window.tabs.setCurrentIndex(0)
    assert window.engine.player.videoOutput() is window.engine.video_widget


def test_buttons_and_labels_are_words(window):
    tab = window.advance_tab
    assert isinstance(tab.export_widget.btn_start_process, LabelButton)
    assert tab.export_widget.btn_start_process.text() == "Run AI export"
    tab.export_widget.set_processing_state(True)
    assert tab.export_widget.btn_start_process.text() == "Working..."
    tab.export_widget.set_processing_state(False)
    assert tab.export_widget.btn_start_process.text() == "Run AI export"


def test_add_text_overlay_goes_in_the_scene(window, video):
    window.set_active_video(video)
    tab = window.advance_tab
    tab.add_new_text_overlay()
    assert len(tab.overlay_items) == 1
    assert tab.overlay_items[0].scene() is tab.video_player_widget.scene


def test_ai_filters_open_on_click(window):
    ai = window.advance_tab.ai_filters_widget
    assert not ai.isVisible()
    ai.parentWidget().parentWidget().header.click()
    assert ai.isVisible()


def test_no_sideways_overflow_in_the_right_column(window):
    scroll = window.advance_tab.options_scroll
    window.advance_tab.ai_filters_widget.parentWidget().parentWidget().header.click()  # the widest block, opened
    assert scroll.widget().minimumSizeHint().width() <= scroll.viewport().width()
