# Author: Banh Vinh (@apacheservices68)
"""12222026 The list of recent videos and the notice about a new version."""
import os
import re

import pytest

from app.core import recent_files
from app.core.version import APP_VERSION
from app.services import update_service


def test_newest_first_without_doubles_and_never_more_than_ten(tmp_path):
    for number in range(12):
        recent_files.add(str(tmp_path / f"{number}.mp4"))
    recent_files.add(str(tmp_path / "5.mp4"))
    names = [os.path.basename(p) for p in recent_files.load()]
    assert names == ["5.mp4", "11.mp4", "10.mp4", "9.mp4", "8.mp4", "7.mp4", "6.mp4", "4.mp4", "3.mp4", "2.mp4"]
    recent_files.remove(str(tmp_path / "11.mp4"))
    assert len(recent_files.load()) == 9
    assert recent_files.clear() == recent_files.load() == []


@pytest.mark.parametrize("content", ["", "[]", '{"files": 3}', '{"files": [1, null, ""]}'])
def test_a_damaged_list_is_empty(isolated_user_cache, content):
    with open(os.path.join(isolated_user_cache, recent_files.FILE_NAME), "w") as f:
        f.write(content)
    assert recent_files.load() == []


def test_the_version_is_the_one_of_the_changelog():
    path = os.path.join(os.path.dirname(__file__), "..", "docs", "CHANGELOG.md")
    with open(path, encoding="utf-8") as f:
        assert re.search(r"^## \[(\d[^\]]*)\]", f.read(), re.M).group(1) == APP_VERSION


@pytest.mark.parametrize("latest, current, expected", [
    ("v1.0.46", "1.0.45", "1.0.46"), ("v1.0.45", "1.0.45", ""), ("v1.0.9", "1.0.45", ""), ("v1.1", "1.0.45", "1.1"),
    ("v2.0.0-rc1", "1.0.45", ""), (None, "1.0.45", ""), ("<b>9</b>", "1.0.45", "")])
def test_newer(latest, current, expected):
    assert update_service.newer(latest, current) == expected


def test_asks_once_a_day_and_not_when_switched_off():
    asked = []

    def fetch():
        asked.append(1)
        return "v99.0.0"

    assert update_service.check(1000, fetch) == "99.0.0"
    assert update_service.check(1000 + 3600, fetch) == "99.0.0" and len(asked) == 1
    update_service.check(1000 + 25 * 3600, fetch)
    assert len(asked) == 2
    update_service.set_enabled(False)
    assert update_service.check(1000 + 90 * 3600, fetch) == "" and len(asked) == 2


def test_no_network_is_silent():
    assert update_service.check(1000) == ""
