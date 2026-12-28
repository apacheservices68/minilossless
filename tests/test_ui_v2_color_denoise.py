# Author: Banh Vinh (@apacheservices68)
"""12222026 The noise tool of the Audio page and the colour tool of the Resize & Rotate page."""
import subprocess

import pytest

from app.core import user_cache
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services.color_service import ColorOptions
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import needs_ffmpeg, wait_until


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "v.mp4"
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10:duration=3",
                    "-f", "lavfi", "-i", "aevalsrc=0.01*(random(0)*2-1)+0.3*sin(900*t)*lt(mod(t\\,1)\\,0.6):d=3",
                    "-pix_fmt", "yuv420p", str(path)], capture_output=True, check=True)
    user_cache.save_delete_choice(False, False)  # no question after an export
    return str(path)


def open_colour(window):
    window.tabs.setCurrentWidget(window.resize_tab)
    right = window.resize_tab.right_layout
    right.tools.sections[5].header.click()
    return right


@needs_ffmpeg
def test_the_colour_tool_previews_exports_and_opens_the_result(window, video):
    window.set_active_video(video)
    right = open_colour(window)
    block = right.color_block
    wait_until(lambda: not block.picture.isNull())
    before = block.picture.toImage()
    block.sliders["saturation"].setValue(-100)
    wait_until(lambda: block.picture.toImage() != before)
    assert block.numbers["saturation"].text() == "-100"
    right.action_bar.current_button().click()
    assert not block.apply_button.isEnabled() and not right.stabilize_block.apply_button.isEnabled()
    wait_until(lambda: window.selected_video_path.endswith("v_color.mp4"), timeout=30)
    assert block.apply_button.isEnabled() and block.options() == ColorOptions()


def test_a_job_of_another_tool_locks_the_colour_tool(window):
    right = window.resize_tab.right_layout
    right.stabilize_block.set_idle(False)
    assert not right.color_block.apply_button.isEnabled()
    right.stabilize_block.set_idle(True)
    assert right.color_block.apply_button.isEnabled()


def test_nothing_changed_is_said_and_not_exported(window):
    window.resize_tab.current_video_path = "/x.mp4"
    window.resize_tab.right_layout.color_block.apply_button.click()
    assert window.resize_tab.color_worker is None and "Nothing to do" in window.log_output.toPlainText()


def test_undo_covers_both_tools(window):
    block, undo = window.resize_tab.right_layout.color_block, window.page_undo[4]
    block.sliders["warmth"].setValue(30)
    undo.record()
    block.spin_fade_in.setValue(1.5)
    undo.record()
    undo.undo()
    assert (block.sliders["warmth"].value(), block.spin_fade_in.value()) == (30, 0)
    undo.undo()
    assert block.sliders["warmth"].value() == 0
    window.audio_tab.cb_denoise.setCurrentIndex(2)
    window.page_undo[2].record()
    window.page_undo[2].undo()
    assert window.audio_tab.cb_denoise.currentIndex() == 1


@needs_ffmpeg
def test_noise_reduction_exports_and_opens_the_result(window, video):
    window.set_active_video(video)
    window.tabs.setCurrentWidget(window.audio_tab)
    window.audio_tab.tools.sections[4].header.click()
    button = window.audio_tab.action_bar.current_button()
    assert button is window.audio_tab.btn_denoise
    button.click()
    assert not button.isEnabled() and window.audio_tab.denoise_worker in window.running_jobs() + [None]
    wait_until(lambda: window.selected_video_path.endswith("v_denoised.mp4"), timeout=30)
    assert button.isEnabled() and button.text() == "Remove noise"


@needs_ffmpeg
def test_closing_the_video_stops_both_jobs(window, video, monkeypatch):
    monkeypatch.setattr(window, "confirm_close_video", lambda: True)
    window.set_active_video(video)
    window.resize_tab.right_layout.color_block.spin_fade_in.setValue(1)
    window.resize_tab.on_apply_color()
    window.audio_tab.start_denoise()
    window.close_video()
    assert window.resize_tab.color_worker is None and window.audio_tab.denoise_worker is None
    assert window.audio_tab.btn_denoise.isEnabled() and window.running_jobs() == []
