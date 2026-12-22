# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 Audio page runs the v1 AudioProcessingTab logic on reused widgets and the shared player."""
import subprocess

import pytest

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.audio.audio_processing_tab import AudioProcessingTab
from app.ui_v2.audio_page import AudioPageV2
from app.ui_v2.label_button import LabelButton
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import needs_ffmpeg, wait_until


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.show()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


@pytest.fixture
def video(tmp_path):
    path = str(tmp_path / "a.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=4",
                    "-f", "lavfi", "-i", "sine=duration=4", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac",
                    "-shortest", path], capture_output=True, check=True)
    return path


def test_the_v1_class_is_put_back_and_the_page_is_v2(window):
    assert main_window_module.AudioProcessingTab is AudioProcessingTab
    assert type(window.audio_tab) is AudioPageV2


def test_the_page_uses_the_shared_player(window):
    view = window.audio_tab.left_widget.video_player
    assert view is window.audio_tab.player_view and view.engine is window.engine
    assert view is not window.basic_tab.player_view  # own controls, same player
    assert view.player is window.basic_tab.player_view.player


def test_buttons_are_text_buttons(window):
    tab = window.audio_tab
    assert isinstance(tab.mute_controls.export_button, LabelButton)
    assert tab.mute_controls.export_button.text() == "Run export"
    assert tab.volume.btn_normalize.text() == "Normalise"
    assert tab.segment_manager.btn_add_seg.text() == "Add"


def test_smart_mute_options_show_only_when_it_is_on(window):
    window.tabs.setCurrentIndex(2)
    controls = window.audio_tab.mute_controls
    assert not controls.ai_controls_widget.isVisible()
    controls.smart_mute_checkbox.setChecked(True)
    assert controls.ai_controls_widget.isVisible() and controls.speech_only_checkbox.isVisible()
    assert not controls.mute_all_checkbox.isVisible()  # v1 rule: one mode at a time
    controls.beep_checkbox.setChecked(True)
    assert controls.file_picker_widget.isVisible()


def test_set_start_and_end_buttons_fill_the_segment_fields(window):
    tab = window.audio_tab
    tab.player_view.btn_set_start.click()
    tab.player_view.btn_set_end.click()
    assert tab.segment_manager.txt_manual_start.text() == "00:00:00.000"
    assert tab.segment_manager.txt_manual_end.text() == "00:00:00.000"


def test_export_without_a_video_only_logs(window):
    messages = []
    window.audio_tab.log_message.connect(messages.append)
    window.audio_tab.mute_controls.export_button.click()
    assert messages == ["No video file loaded."]


def test_options_column_has_no_sideways_scroll(window):
    window.tabs.setCurrentIndex(2)
    window.audio_tab.mute_controls.smart_mute_checkbox.setChecked(True)
    wait_until(lambda: window.audio_tab.options_scroll.widget().isVisible())
    assert window.audio_tab.options_scroll.horizontalScrollBar().maximum() == 0


@needs_ffmpeg
def test_one_video_load_and_the_position_goes_with_the_player(window, video, monkeypatch):
    window.set_active_video(video)
    player = window.engine.player
    wait_until(lambda: player.duration() > 0)
    calls = []
    real = type(player).setSource
    monkeypatch.setattr(type(player), "setSource", lambda self, url: (calls.append(url), real(self, url))[1])
    player.setPosition(1500)
    wait_until(lambda: abs(player.position() - 1500) < 200)
    window.tabs.setCurrentIndex(2)  # Audio
    window.tabs.setCurrentIndex(0)
    window.tabs.setCurrentIndex(2)
    assert calls == []  # the video was not loaded again
    assert abs(player.position() - 1500) < 300
    assert window.engine.video_widget.parentWidget() is window.audio_tab.player_view
    view = window.audio_tab.player_view
    assert view.lbl_time.text().startswith("00:00:01")


@needs_ffmpeg
def test_segment_added_in_the_manager_reaches_the_timeline_and_the_project(window, video):
    window.set_active_video(video)
    window.tabs.setCurrentIndex(2)
    manager = window.audio_tab.segment_manager
    manager.txt_manual_start.setText("00:00:01.000")
    manager.txt_manual_end.setText("00:00:02.000")
    manager.btn_add_seg.click()
    assert window.audio_tab.segment_timeline.segments == [(1.0, 2.0)]
    assert window.audio_tab.get_state()["segments"] == [{"start": 1.0, "end": 2.0}]


def test_each_tool_brings_its_own_main_button(window):
    """12222026 Four tools, one place for the button: it follows the tool that was opened last."""
    window.tabs.setCurrentIndex(2)
    tab = window.audio_tab
    buttons = (tab.mute_controls.export_button, tab.volume.btn_run, tab.volume.btn_normalize, tab.audio_fix.btn_run)
    for index, button in enumerate(buttons):
        if index:  # the first one is open from the start
            tab.tools.sections[index].header.click()
        assert [b.isVisible() for b in buttons] == [b is button for b in buttons]
    assert tab.volume.cb_target.isVisible() and tab.volume.slider.isVisible()  # they all stay open


def test_smart_mute_has_names_and_straight_columns(app, window):
    """12222026 Every setting has a name in words, and the sliders and the numbers line up."""
    window.tabs.setCurrentIndex(2)
    window.show()
    mute = window.audio_tab.mute_controls
    mute.smart_mute_checkbox.click()
    for _round in range(5):
        app.processEvents()
    sliders = (mute.threshold_slider, mute.duration_slider, mute.padding_slider)
    numbers = (mute.threshold_spinbox, mute.duration_spinbox, mute.padding_spinbox)
    for column in (sliders, numbers):
        assert len({(w.x(), w.width()) for w in column}) == 1 and all(w.isVisible() for w in column)
    boxes = (mute.speech_only_checkbox, mute.whisper_checkbox, mute.beep_checkbox)
    assert [box.text() for box in boxes] == ["Speech only", "Include whispers", "Beep"]
    assert len({box.x() for box in boxes}) == 1 and not mute.file_picker_widget.isVisible()
    mute.beep_checkbox.click()
    assert mute.file_picker_widget.isVisible() and mute.get_settings()["replace_beep"]
    mute.threshold_slider.setValue(400)
    assert mute.get_settings()["threshold"] == 0.4
    mute.reset_ui()
    assert not mute.ai_controls_widget.isVisible() and mute.mute_all_checkbox.isVisible()
