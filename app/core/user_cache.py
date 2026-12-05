# Author: Banh Vinh (@apacheservices68)
"""Remembered user choices, stored as a small JSON file in the per-user cache folder."""
import json
import os
import sys

APP_DIR_NAME = "minilossless"
CHOICE_FILE_NAME = "delete_original.json"


def cache_dir() -> str:
    if sys.platform == "win32":
        root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
    elif sys.platform == "darwin":
        root = os.path.expanduser("~/Library/Caches")
    else:
        root = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(root, APP_DIR_NAME)


def choice_path() -> str:
    return os.path.join(cache_dir(), CHOICE_FILE_NAME)


def load_delete_choice():
    """Return (delete_original, delete_data), or None when nothing valid is remembered."""
    try:
        with open(choice_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        delete_original, delete_data = data["delete_original"], data["delete_data"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    # 12052026 A damaged file must never turn into a silent deletion
    if not isinstance(delete_original, bool) or not isinstance(delete_data, bool):
        return None
    return delete_original, delete_data


def save_delete_choice(delete_original: bool, delete_data: bool) -> None:
    os.makedirs(cache_dir(), exist_ok=True)
    with open(choice_path(), "w", encoding="utf-8") as f:
        json.dump({"delete_original": bool(delete_original), "delete_data": bool(delete_data)}, f)


def clear_delete_choice() -> bool:
    """Forget the remembered choice. Return False when there was nothing to forget."""
    try:
        os.remove(choice_path())
    except FileNotFoundError:
        return False
    return True
