# Author: Banh Vinh (@apacheservices68)
import json
import os

import pytest

from app.core import user_cache
from app.services import original_file_service as service


@pytest.fixture
def trash(monkeypatch, tmp_path):
    """12052026 Stand-in for the system trash so tests do not fill the real one."""
    folder = tmp_path / "trash"
    folder.mkdir()

    def move(path):
        os.replace(path, folder / os.path.basename(path))
        return True

    monkeypatch.setattr(service, "move_to_trash", move)
    return folder


def make_files(tmp_path):
    video, data = tmp_path / "clip.mp4", tmp_path / "clip.json"
    video.write_bytes(b"video")
    data.write_text(json.dumps({"video_path": str(video)}))
    return video, data


def test_remembered_choice_round_trip():
    assert user_cache.load_delete_choice() is None
    user_cache.save_delete_choice(True, False)
    assert user_cache.load_delete_choice() == (True, False)
    assert user_cache.clear_delete_choice() is True
    assert user_cache.load_delete_choice() is None
    assert user_cache.clear_delete_choice() is False


@pytest.mark.parametrize("content", ["not json", "[]", "{}", '{"delete_original": "no", "delete_data": false}'])
def test_damaged_choice_file_is_ignored(content):
    os.makedirs(user_cache.cache_dir(), exist_ok=True)
    with open(user_cache.choice_path(), "w", encoding="utf-8") as f:
        f.write(content)
    assert user_cache.load_delete_choice() is None


@pytest.mark.parametrize("delete_data", [True, False])
def test_delete_original(tmp_path, trash, delete_data):
    video, data = make_files(tmp_path)
    moved, failed = service.delete_original(str(video), delete_data)
    assert not video.exists()
    assert data.exists() is not delete_data
    assert len(moved) == (2 if delete_data else 1) and not failed


def test_a_file_of_another_app_is_not_deleted_with_the_video(tmp_path, trash):
    video, data = make_files(tmp_path)
    data.write_text('{"fps": 25}')
    service.delete_original(str(video), True)
    assert not video.exists() and data.exists()


def test_data_is_kept_when_video_cannot_be_moved(tmp_path, monkeypatch):
    video, data = make_files(tmp_path)
    monkeypatch.setattr(service, "move_to_trash", lambda path: False)
    assert service.delete_original(str(video), True) == ([], [str(video)])
    assert data.exists()


def test_usable_output(tmp_path):
    video, _ = make_files(tmp_path)
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    output = tmp_path / "out.mp4"
    output.write_bytes(b"out")
    assert service.is_usable_output(str(video), str(output))
    assert not service.is_usable_output(str(video), str(video))
    assert not service.is_usable_output(str(video), str(empty))
    assert not service.is_usable_output(str(video), str(tmp_path / "missing.mp4"))
