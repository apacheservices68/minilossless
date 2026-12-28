# Author: Banh Vinh (@apacheservices68)
"""12272026 Saving a project never costs the user a file, and a strange .json never stops a video from opening."""
import json
import os

import pytest

from app.core import project_file
from app.core.config_manager import load_project_state, save_project_state
from app.services.original_file_service import project_data_path
from tests.test_config_manager import MockMainWindow


@pytest.fixture
def window(tmp_path):
    window = MockMainWindow()
    window.selected_video_path = str(tmp_path / "clip.mp4")
    return window


@pytest.mark.parametrize("content", ['{"name": "other app"}', "[1, 2]", "null", "{broken", ""])
def test_a_strange_file_is_kept_and_the_video_opens(window, tmp_path, content):
    strange = tmp_path / "clip.json"
    strange.write_text(content, encoding="utf-8")
    load_project_state(window, window.selected_video_path)
    window.advance_tab.set_state.assert_not_called()

    save_project_state(window)
    assert strange.read_text(encoding="utf-8") == content
    assert project_data_path(window.selected_video_path) == str(tmp_path / "clip.losslesscut.json")
    load_project_state(window, window.selected_video_path)
    window.advance_tab.set_state.assert_called_once()

    strange.unlink()  # the project is still found
    assert project_file.read_project(window.selected_video_path)["basic_cut"]["enabled"]


@pytest.mark.parametrize("problem", ["value", "disk"])
def test_a_failed_save_keeps_the_old_project(window, tmp_path, monkeypatch, problem):
    save_project_state(window)
    before = (tmp_path / "clip.json").read_text(encoding="utf-8")
    if problem == "value":
        window.audio_tab.get_state.return_value = {"segments": object()}
    else:
        def full(_descriptor):
            raise OSError("No space left on device")
        monkeypatch.setattr(project_file.os, "fsync", full)
        window.audio_tab.get_state.return_value = {"segments": [1]}
    save_project_state(window)
    assert (tmp_path / "clip.json").read_text(encoding="utf-8") == before
    assert os.listdir(tmp_path) == ["clip.json"]
    assert "Failed" in window.log.call_args[0][0]


def test_a_damaged_value_does_not_stop_the_video(window, tmp_path):
    (tmp_path / "clip.json").write_text(json.dumps({"video_path": "x", "basic_cut": {"cuts": None}}), encoding="utf-8")
    load_project_state(window, window.selected_video_path)
    assert "Failed" in window.log.call_args[0][0]


def test_the_picture_over_the_faces_comes_back(window):
    filters = window.advance_tab.get_state.return_value["ai_filters"]
    filters.update(face_blur=True, face_blur_type="Image", face_blur_image_path="/x/cat.png")
    save_project_state(window)
    load_project_state(window, window.selected_video_path)
    state = window.advance_tab.set_state.call_args[0][0]["ai_filters"]
    assert (state["face_blur_type"], state["face_blur_image_path"]) == ("Image", "/x/cat.png")


def test_two_videos_of_one_name_keep_their_own_projects(tmp_path):
    first, second = str(tmp_path / "clip.mp4"), str(tmp_path / "clip.mov")
    for path in (first, second):
        open(path, "wb").close()
        project_file.write_project(path, {"video_path": path})
    assert sorted(os.listdir(tmp_path)) == ["clip.json", "clip.mov", "clip.mov.json", "clip.mp4"]
    for path in (first, second):
        assert project_file.read_project(path) == {"video_path": path}
    os.remove(first)  # each keeps its own even when the other video is gone
    assert project_file.read_project(second) == {"video_path": second}


def test_a_third_video_and_one_named_like_a_project(tmp_path):
    names = ["clip.mp4", "clip.mov", "clip.mkv", "clip.mov.mp4"]
    for name in names:
        (tmp_path / name).write_bytes(b"")
    for _round in range(2):
        for name in names:
            project_file.write_project(str(tmp_path / name), {"video_path": str(tmp_path / name)})
    assert len({project_file.project_path(str(tmp_path / name)) for name in names}) == 4
    for name in names:
        assert project_file.read_project(str(tmp_path / name))["video_path"].endswith(name)


@pytest.mark.parametrize("stored", ["/old/place/clip.mov", "C:\\Videos\\old.mp4", "/old/first.mp4", None])
def test_old_moved_and_renamed_projects_still_open(tmp_path, stored):
    (tmp_path / "clip.mp4").write_bytes(b"")
    (tmp_path / "first.mp4").write_bytes(b"")  # the video was copied under a new name together with its project
    data = {"basic_cut": {}, **({"video_path": stored} if stored else {})}
    (tmp_path / "clip.json").write_text(json.dumps(data), encoding="utf-8")
    assert project_file.read_project(str(tmp_path / "clip.mp4")) == data
