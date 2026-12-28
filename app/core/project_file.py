# Author: Banh Vinh (@apacheservices68)
"""12272026 Where the project of a video is kept, and how it is read and written without losing anything."""
import json
import os

OTHER_NAME = ".losslesscut.json"  # when <name>.json belongs to something else


def _read(path: str):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, RecursionError):
        return None


def is_project(data) -> bool:
    return isinstance(data, dict) and ("basic_cut" in data or "video_path" in data)


def _belongs_to_other(path: str, data: dict, video_path: str) -> bool:
    """The project is that of another video that is still beside it, such as clip.mp4 when clip.mov is opened."""
    name = str(data.get("video_path") or "").replace("\\", "/").rsplit("/", 1)[-1]
    other = os.path.join(os.path.dirname(video_path), name)
    if not name or name == os.path.basename(video_path) or not os.path.isfile(other):
        return False
    if os.path.basename(path) not in (os.path.splitext(name)[0] + ".json", name + ".json",
                                      os.path.splitext(name)[0] + OTHER_NAME, name + OTHER_NAME):
        return False  # a renamed copy of a video with its project
    try:
        return not os.path.samefile(other, video_path)
    except OSError:
        return True


def project_path(video_path: str) -> str:
    """
    <name>.json beside the video. Another name when that file is not a project of this app, is damaged, or belongs to
    another video: <name>.losslesscut.json or <name>.<extension>.json.
    """
    base = os.path.splitext(video_path)[0]
    usual, other, own, last = base + ".json", base + OTHER_NAME, video_path + ".json", video_path + OTHER_NAME
    found = {path: _read(path) for path in (own, usual, other, last)}
    for path, data in found.items():
        if is_project(data) and not _belongs_to_other(path, data, video_path):
            return path
    order = (usual, own, other) if is_project(found[usual]) else (usual, other, own)
    return next((path for path in order if not os.path.exists(path)), last)


def foreign_file(video_path: str) -> str:
    """The <name>.json that is not a project of this app; empty when there is none."""
    usual = os.path.splitext(video_path)[0] + ".json"
    return usual if os.path.exists(usual) and not is_project(_read(usual)) else ""


def read_project(video_path: str) -> dict:
    """The project of a video; empty when there is none or it cannot be read."""
    data = _read(project_path(video_path))
    return data if is_project(data) else {}


def write_project(video_path: str, data: dict) -> str:
    """Write a new file first and put it in place last, so an error or a power cut keeps the old one. Returns its path."""
    path = os.path.realpath(project_path(video_path))
    text = json.dumps(data, indent=4, ensure_ascii=False)
    temp = path + ".tmp"
    try:
        with open(temp, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    except OSError:
        try:
            os.remove(temp)
        except OSError:
            pass
        raise
    return path
