# Author: Banh Vinh (@apacheservices68)
"""12262026 The icon files exist in every format and the app gives them to its windows."""
import os
import subprocess
import sys

import pytest
from PIL import Image

from app.core import app_icon
from app.core.constants import BASE_DIR

ICONS = os.path.join(BASE_DIR, "assets", "icons")


def test_every_format_holds_the_sizes_its_system_asks_for():
    with Image.open(os.path.join(ICONS, "app.ico")) as icon:
        assert {(16, 16), (24, 24), (32, 32), (48, 48), (256, 256)} <= set(icon.info["sizes"])
    with Image.open(os.path.join(ICONS, "app.icns")) as icon:
        assert (512, 512, 2) in icon.info["sizes"]
    with Image.open(os.path.join(ICONS, "app.png")) as icon:
        assert icon.size == (512, 512)
        assert icon.convert("RGBA").getpixel((0, 0))[3] == 0  # round corners


@pytest.mark.parametrize("system, name", [("win32", "app.ico"), ("linux", "app.png"), ("darwin", "app.png")])
def test_icon_of_the_windows(qapp, monkeypatch, system, name):
    monkeypatch.setattr(sys, "platform", system)
    assert os.path.basename(app_icon.icon_path()) == name
    before = qapp.windowIcon()
    try:
        app_icon.install_app_icon(qapp)
        assert not qapp.windowIcon().pixmap(32, 32).isNull()
    finally:
        qapp.setWindowIcon(before)


def test_mac_bundle_keeps_its_own_icon(qapp, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(qapp, "setWindowIcon", lambda icon: pytest.fail("the Dock icon was replaced"))
    app_icon.install_app_icon(qapp)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux menu entry")
def test_linux_menu_entry(tmp_path):
    folder = tmp_path / "Mini app"
    (folder / "_internal" / "assets" / "icons").mkdir(parents=True)
    with open(os.path.join(ICONS, "app.png"), "rb") as source:
        (folder / "_internal" / "assets" / "icons" / "app.png").write_bytes(source.read())
    program = folder / "minilossless"
    program.write_text("#!/bin/sh\n")
    program.chmod(0o755)
    script = folder / "install-shortcut.sh"
    with open(os.path.join(BASE_DIR, "assets", "linux", "install-shortcut.sh"), encoding="utf-8") as source:
        script.write_text(source.read(), encoding="utf-8")
    env = {**os.environ, "XDG_DATA_HOME": str(tmp_path / "data")}
    subprocess.run(["bash", str(script)], check=True, env=env, timeout=30)
    entry = tmp_path / "data" / "applications" / "minilossless.desktop"
    picture = tmp_path / "data" / "icons" / "hicolor" / "512x512" / "apps" / "minilossless.png"
    assert f'Exec="{program}"' in entry.read_text(encoding="utf-8")
    assert picture.exists()
    subprocess.run(["bash", str(script), "--remove"], check=True, env=env, timeout=30)
    assert not entry.exists() and not picture.exists()
