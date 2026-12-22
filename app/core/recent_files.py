# Author: Banh Vinh (@apacheservices68)
"""12222026 The videos opened last, newest first. A small JSON file on this computer, never sent anywhere."""
import json
import os

from app.core import user_cache

FILE_NAME = "recent_files.json"
LIMIT = 10


def _path() -> str:
    return os.path.join(user_cache.cache_dir(), FILE_NAME)


def _key(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def load() -> list:
    """Return the remembered paths; a missing or damaged file is an empty list."""
    try:
        with open(_path(), "r", encoding="utf-8") as f:
            files = json.load(f)["files"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [p for p in files if isinstance(p, str) and p][:LIMIT] if isinstance(files, list) else []


def _save(files: list) -> list:
    try:
        os.makedirs(user_cache.cache_dir(), exist_ok=True)
        with open(_path(), "w", encoding="utf-8") as f:
            json.dump({"files": files}, f, ensure_ascii=False)
    except OSError:
        pass  # 12222026 A list that cannot be saved must not stop a video from opening
    return files


def add(path: str) -> list:
    path = os.path.abspath(path)
    return _save([path] + [p for p in load() if _key(p) != _key(path)][:LIMIT - 1])


def remove(path: str) -> list:
    return _save([p for p in load() if _key(p) != _key(path)])


def clear() -> list:
    return _save([])
