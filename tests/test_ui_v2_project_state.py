# Author: Banh Vinh (@apacheservices68)
"""12262026 The project file keeps the v2 pages: crop, rotate, resize, speed, the options of Cut and Audio."""
import json

import pytest

from app.core.config_manager import save_project_state
from app.services import face_follow_service as follow
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until
from tests.test_config_manager import MockMainWindow

pytestmark = needs_ffmpeg


@pytest.fixture
def clip(tmp_path):
    return make_keyframe_video(tmp_path / "clip.mp4")


@pytest.fixture
def window(app, clip):
    window = MainWindowV2()
    window.set_active_video(clip)
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def edit(window):
    right = window.resize_tab.right_layout
    window.crop_tab.right_layout.ratio_buttons["1:1"].click()
    window.crop_tab.right_layout.width_spinbox.setValue(40)
    right.rotate_block.rotate_options_dropdown.setCurrentIndex(1)
    right.resize_block.width_spinbox.setValue(100)
    right.speed_block.rb_slow.setChecked(True)
    right.speed_block.video_slider.setValue(right.speed_block.video_slider.minimum())
    window.audio_tab.volume.spin.setValue(4)
    window.basic_tab.txt_watermark.setText("Tên kênh")


def pages(window):
    return window.editor_state()


def test_everything_comes_back_after_closing_the_video(app, window, clip, tmp_path):
    file = tmp_path / "clip.json"
    assert pages(window) == {}
    edit(window)
    wait_until(file.exists)  # saved by itself, a moment after the last change
    before = pages(window)
    assert {"cut", "audio", "crop", "resize"} < before.keys()
    assert json.loads(file.read_text(encoding="utf-8"))["editor"] == before

    window.crop_tab.right_layout.width_spinbox.setValue(30)
    changed = pages(window)
    assert changed != before
    window.close_video()  # at once: the last change is not lost
    window.set_active_video(clip)
    assert pages(window) == changed
    assert window.crop_tab.right_layout.width_spinbox.value() == 30
    assert window.basic_tab.txt_watermark.text() == "Tên kênh"
    app.processEvents()
    for undo in window.page_undo:
        undo.record()
        assert undo.history.undo() is None  # opening a project is not a step

    # v1 saves the same file without knowing these pages
    classic = MockMainWindow()
    classic.selected_video_path = clip
    save_project_state(classic)
    assert json.loads(file.read_text(encoding="utf-8"))["editor"] == changed


def test_the_path_of_a_followed_face_is_kept(app, window, clip, monkeypatch):
    monkeypatch.setattr(follow, "scan_faces", lambda *_args, **_options: (
        (i / 10, [follow.Sample(i / 10, 30 + 2 * i, 36, 10, 10, 0)]) for i in range(30)))
    tab = window.crop_tab
    tab.right_layout.ratio_buttons["1:1"].click()
    tab.right_layout.width_spinbox.setValue(40)
    tab.right_layout.follow_button.click()
    wait_until(lambda: tab.follow.active)
    corner = tab.follow.camera.corner_at(2.0)
    window.close_video()
    assert not tab.follow.active
    window.set_active_video(clip)
    assert tab.follow.active and tab.follow.camera.size == (40, 40) and tab.follow.camera.corner_at(2.0) == corner


@pytest.mark.parametrize("damage", [
    lambda editor: editor.update(version=99),
    lambda editor: editor.update(picture=[8, 8]),
    lambda editor: editor["crop"].update(size="wrong", ratio="7:3"),
])
def test_a_file_that_does_not_fit_leaves_the_page_untouched(app, window, clip, tmp_path, damage):
    file = tmp_path / "clip.json"
    box = window.crop_tab.overlay_widget.crop_rect
    window.crop_tab.right_layout.width_spinbox.setValue(40)
    window.close_video()
    data = json.loads(file.read_text(encoding="utf-8"))
    damage(data["editor"])
    file.write_text(json.dumps(data), encoding="utf-8")
    window.set_active_video(clip)
    assert window.crop_tab.overlay_widget.crop_rect == box and "crop" not in pages(window)
