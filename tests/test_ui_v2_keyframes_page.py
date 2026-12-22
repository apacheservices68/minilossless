# Author: Banh Vinh (@apacheservices68)
"""12222026 The v2 Keyframes page runs the v1 KeyframeTab logic on the shared player."""
import subprocess

import pytest

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.keyframe.keyframe_tab import KeyframeTab
from app.ui_v2.keyframes_page import KeyframesPageV2
from app.ui_v2.label_button import LabelButton
from app.ui_v2.main_window_v2 import MainWindowV2

PAGE = 6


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
    assert main_window_module.KeyframeTab is KeyframeTab
    assert type(window.keyframe_tab) is KeyframesPageV2


def test_the_player_draws_in_the_scene_of_the_layers_on_this_page_only(window):
    view = window.keyframe_tab.player_view
    assert view.player is window.engine.player
    assert window.engine.player.videoOutput() is view.video_item
    window.tabs.setCurrentIndex(0)
    assert window.engine.player.videoOutput() is window.engine.video_widget


def test_buttons_are_words(window):
    right = window.keyframe_tab.right_layout
    assert isinstance(right.layers_block.btn_add_text, LabelButton)
    assert right.layers_block.btn_add_text.text() == "Text"
    assert right.layers_block.btn_delete.text() == "Delete from here"
    assert right.keyframes_block.btn_toggle.text() == "Add key"
    assert right.apply_button.text() == "Apply"
    assert right.props_block.btn_follow.text() == "Follow face"


def test_a_text_layer_and_a_keyframe_work(window, video):
    window.set_active_video(video)
    tab = window.keyframe_tab
    tab.add_text_layer()
    assert len(tab.layers) == 1
    layer = tab.layers[0]
    assert tab.items[layer.id].scene() is tab.scene
    tab.toggle_keyframe()
    assert window.keyframe_tab.right_layout.keyframes_block.btn_toggle.text() in ("Add key", "Remove key")


def test_the_edit_menu_commands_exist(window):
    texts = [a.text().split("\t")[0] for a in window.edit_menu.actions() if not a.isSeparator()]
    assert "Add text layer" in texts


def test_no_sideways_overflow_in_the_right_column(window):
    scroll = window.keyframe_tab.right_layout.options_scroll
    assert scroll.widget().minimumSizeHint().width() <= scroll.viewport().width()
