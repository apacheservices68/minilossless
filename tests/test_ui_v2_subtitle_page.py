# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 Subtitle page runs the v1 SubtitleTab logic on the shared player."""
import subprocess

import pytest

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.subtitle.subtitle_tab import SubtitleTab
from app.ui_v2.label_button import LabelButton
from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.subtitle_page import SubtitlePageV2

PAGE = 5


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
    assert main_window_module.SubtitleTab is SubtitleTab
    assert type(window.subtitle_tab) is SubtitlePageV2


def test_the_page_uses_the_shared_player(window):
    tab = window.subtitle_tab
    assert tab.left_layout.video_player_widget.player is window.engine.player
    window.tabs.setCurrentIndex(PAGE)
    assert window.engine.player.videoOutput() is tab.player_view.video_item
    window.tabs.setCurrentIndex(0)
    assert window.engine.player.videoOutput() is window.engine.video_widget


def test_buttons_are_text_buttons(window):
    right = window.subtitle_tab.right_layout
    assert isinstance(right.apply_button, LabelButton) and right.apply_button.text() == "Burn subtitles"
    assert right.source_block.btn_add.text() == "Add"
    assert right.source_block.btn_clear.text() == "Clear all"


def test_style_is_collapsed_and_opens_on_click(window):
    window.tabs.setCurrentIndex(PAGE)
    style = window.subtitle_tab.right_layout.style_block
    assert not style.isVisible()
    section = style.parentWidget().parentWidget()
    section.header.click()
    assert style.isVisible()


def test_add_line_and_preview_item_live_in_the_scene(window, video):
    window.set_active_video(video)
    window.tabs.setCurrentIndex(PAGE)
    tab = window.subtitle_tab
    tab.on_add_line()
    assert len(tab.right_layout.source_block.lines()) == 1
    assert tab.preview.scene() is tab.left_layout.video_player_widget.scene


def test_no_sideways_overflow_in_the_right_column(window):
    window.tabs.setCurrentIndex(PAGE)
    scroll = window.subtitle_tab.right_layout.options_scroll
    assert scroll.widget().minimumSizeHint().width() <= scroll.viewport().width()
