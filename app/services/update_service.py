# Author: Banh Vinh (@apacheservices68)
"""
12222026 Tells whether a newer version of the app was released.

It asks the public releases page of the project at most once a day, sends nothing about the user or the computer, and
never downloads or installs anything.
"""
import json
import os
import re
import time
import urllib.request

from app.core import problems, user_cache
from app.core.version import APP_VERSION

LATEST_URL = "https://api.github.com/repos/apacheservices68/minilossless/releases/latest"
RELEASES_PAGE = "https://github.com/apacheservices68/minilossless/releases/latest"
FILE_NAME = "update_check.json"
ONE_DAY = 24 * 3600
TIMEOUT = 10


def _path() -> str:
    return os.path.join(user_cache.cache_dir(), FILE_NAME)


def _load() -> dict:
    try:
        with open(_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(**changes):
    try:
        os.makedirs(user_cache.cache_dir(), exist_ok=True)
        data = {**_load(), **changes}
        with open(_path(), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


def is_enabled() -> bool:
    return _load().get("enabled") is not False


def set_enabled(enabled: bool):
    _save(enabled=bool(enabled))


def parse_version(text) -> tuple:
    """"v1.0.45" -> (1, 0, 45). Anything else, a pre-release like "v1.1.0-rc1" too, is ()."""
    match = re.fullmatch(r"v?(\d+(?:\.\d+)*)", text.strip()) if isinstance(text, str) else None
    return tuple(int(part) for part in match.group(1).split(".")) if match else ()


def newer(latest, current: str = APP_VERSION) -> str:
    """The number of `latest` without the "v" when it is newer than `current`, else ""."""
    version = parse_version(latest)
    return ".".join(map(str, version)) if version > parse_version(current) else ""


def fetch_latest() -> str:
    request = urllib.request.Request(LATEST_URL, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "desktop-app"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)["tag_name"]


def check(now: float = None, fetch=None) -> str:
    """
    The newer version, or "". Between two questions the last answer is used again. Without network it says nothing and
    tries again the next day. Blocking: call it from a background thread.
    """
    data = _load()
    if data.get("enabled") is False:
        return ""
    now = time.time() if now is None else now
    asked = data.get("asked")
    if isinstance(asked, (int, float)) and 0 <= now - asked < ONE_DAY:
        return newer(data.get("latest"))
    try:
        latest = (fetch or fetch_latest)()
    except Exception as error:  # no network, a proxy page, a cut answer: never the user's problem
        problems.note("Cannot ask for a new version", error)
        latest = data.get("latest")
    _save(asked=now, latest=latest)
    return newer(latest)
