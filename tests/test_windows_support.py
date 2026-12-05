# Author: Banh Vinh (@apacheservices68)
"""Behavior specific to Windows / the packaged build. Runs on every OS."""
import ast
import io
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from app.ai.processors import apply_replace_image
from app.core import audio_constants, ffmpeg_resolver, helpers, platform_setup, watermark_constants
from app.core.asset_manager import ASSETS

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def fake_windows(mocker, tmp_path, monkeypatch):
    bin_dir = tmp_path / "assets" / "bin"
    bin_dir.mkdir(parents=True)
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        (bin_dir / name).touch()
    mocker.patch("platform.system", return_value="Windows")
    mocker.patch.object(ffmpeg_resolver, "get_base_dir", return_value=tmp_path)
    monkeypatch.setenv("PATH", "C:\\Windows")
    return bin_dir


@pytest.mark.parametrize("getter,name", [
    (ffmpeg_resolver.get_ffmpeg_path, "ffmpeg.exe"),
    (ffmpeg_resolver.get_ffprobe_path, "ffprobe.exe"),
])
def test_windows_uses_bundled_exe_and_adds_dlls_to_path(fake_windows, getter, name):
    assert getter() == str(fake_windows / name)
    assert os.environ["PATH"] == f"{fake_windows.resolve()};C:\\Windows"


def test_frozen_base_dir_is_meipass(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert ffmpeg_resolver.get_base_dir() == tmp_path


@pytest.mark.parametrize("path", [
    audio_constants.VAD_MODEL_PATH,
    audio_constants.DEFAULT_BEEP_PATH,
    watermark_constants.DEFAULT_FONT_PATH,
])
def test_asset_paths_do_not_depend_on_working_directory(path):
    assert os.path.isabs(path)


def test_vad_model_is_bundled_at_build_time():
    assert os.path.basename(audio_constants.VAD_MODEL_PATH) in ASSETS


def test_windowed_build_without_std_streams_writes_to_log(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    platform_setup.ensure_std_streams(str(tmp_path))
    print("Đã xử lý xong")
    assert sys.stderr.fileno() >= 0  # faulthandler needs a real file
    sys.stdout.close()
    assert "Đã xử lý xong" in (tmp_path / "app.log").read_text(encoding="utf-8")


def test_legacy_console_encoding_does_not_crash_on_vietnamese(monkeypatch):
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)
    monkeypatch.setattr(sys, "stderr", console)
    platform_setup.ensure_std_streams()
    print("Lỗi ghi Pipe")
    console.flush()


def test_subprocesses_get_no_console_flag_once():
    class FakePopen:
        def __init__(self, *args, **kwargs):
            self.kwargs = kwargs

    module = SimpleNamespace(Popen=FakePopen)
    platform_setup.hide_console_windows(module)
    patched = module.Popen
    platform_setup.hide_console_windows(module)

    assert module.Popen is patched
    assert patched(["ffmpeg"]).kwargs["creationflags"] == platform_setup.CREATE_NO_WINDOW
    assert patched(["ffmpeg"], creationflags=0x200).kwargs["creationflags"] == 0x200 | platform_setup.CREATE_NO_WINDOW


@pytest.mark.parametrize("returncode,expected", [(0, True), (1, False)])
def test_nvenc_support_depends_on_real_encode(mocker, returncode, expected):
    run = mocker.patch("subprocess.run", return_value=SimpleNamespace(returncode=returncode))
    assert helpers.check_cuda_support() is expected
    assert "h264_nvenc" in run.call_args[0][0]


def test_nvenc_support_false_without_ffmpeg(mocker):
    mocker.patch("subprocess.run", side_effect=FileNotFoundError)
    assert helpers.check_cuda_support() is False


def test_text_mode_subprocesses_declare_encoding():
    """By default Windows decodes output with the ANSI codepage, which breaks on accented file names/metadata."""
    missing = []
    for source in (ROOT / "app").rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and ast.unparse(node.func).startswith("subprocess."):
                names = {k.arg for k in node.keywords}
                if names & {"text", "universal_newlines"} and "encoding" not in names:
                    missing.append(f"{source.name}:{node.lineno}")
    assert not missing


def test_replacement_image_with_unicode_path(tmp_path):
    image_path = tmp_path / "ảnh che mặt.png"
    ok, data = cv2.imencode(".png", np.full((8, 8, 3), 200, dtype=np.uint8))
    assert ok
    data.tofile(str(image_path))
    result = apply_replace_image(np.zeros((16, 16, 3), dtype=np.uint8), str(image_path))
    assert (result == 200).all()


def test_linux_falls_back_to_bundled_ffmpeg_after_system_one(mocker, tmp_path, monkeypatch):
    mocker.patch("platform.system", return_value="Linux")
    system_path = os.pathsep.join(["/usr/local/bin", "/usr/bin"])
    monkeypatch.setenv("PATH", system_path)
    monkeypatch.setenv("LD_LIBRARY_PATH", "")

    ffmpeg_resolver._setup_library_paths(tmp_path)
    ffmpeg_resolver._setup_library_paths(tmp_path)

    assert os.environ["PATH"] == os.pathsep.join([system_path, str(tmp_path.resolve())])
