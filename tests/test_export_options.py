# Author: Banh Vinh (@apacheservices68)
"""12222026 The export options change only the encoder part of a command, and every tool still makes a good file."""
import os
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.helpers import check_cuda_support, get_media_info
from app.services import export_options as eo
from app.services import face_follow_service, keyframe_service, speed_service, stabilize_service, subtitle_service
from app.services.ai_process_worker import AIProcessWorker
from app.services.color_service import ColorOptions, ColorWorker
from app.services.crop_follow_service import Camera
from app.services.crop_follow_worker import CropFollowWorker
from app.services.crop_worker import CropWorker
from app.services.export_options import ExportOptions
from app.services.keyframe_export_worker import KeyframeExportWorker
from app.services.periodic_cut_worker import PeriodicCutWorker
from app.services.speed_worker import SpeedWorker
from app.services.stabilize_worker import StabilizeWorker
from app.services.subtitle_worker import SubtitleWorker
from app.services.util_worker import UtilWorker
from tests.helpers import needs_ffmpeg

SOURCE = {"codec": "h264", "size": (1920, 1080), "bitrate": 8_000_000}
CMD = ["ffmpeg", "-y", "-i", "in.mp4", "-vf", "hflip", "-c:v", "libx264", "-b:v", "8000k", "-profile:v", "high",
       "-c:a", "copy", "-b:a", "192k", "out.mp4"]


@pytest.fixture
def source(monkeypatch):
    data = dict(SOURCE)
    monkeypatch.setattr(eo, "_source", lambda path: data)
    return data


def value(cmd, flag):
    return cmd[cmd.index(flag) + 1] if flag in cmd else None


def test_the_default_leaves_the_command_alone(monkeypatch):
    monkeypatch.setattr(eo, "_source", lambda path: 1 / 0)  # not even asked
    assert eo.adapt(CMD, eo.DEFAULT, "in.mp4") is CMD


def test_quality_is_a_share_of_the_bitrate(source):
    rates = [int(value(eo.adapt(CMD, ExportOptions(q), "in.mp4"), "-b:v")) for q in (eo.HIGH, eo.MEDIUM, eo.SMALL)]
    assert rates == [12_000_000, 5_600_000, 3_200_000]
    cmd = eo.adapt(CMD, ExportOptions(eo.SMALL), "in.mp4")
    assert value(cmd, "-b:a") == "192k" and value(cmd, "-c:v") == "libx264" and cmd[-1] == "out.mp4"


def test_a_tool_that_encodes_by_quality_gets_a_bitrate(source):
    cmd = ["ffmpeg", "-hwaccel", "cuda", "-i", "in.mp4", "-c:v", "h264_nvenc", "-cq", "24", "-b:v", "0", "out.mp4"]
    small = eo.adapt(cmd, ExportOptions(eo.SMALL), "in.mp4")
    assert value(small, "-b:v") == "3200000" and "-cq" not in small and value(small, "-hwaccel") == "cuda"
    assert value(eo.adapt(cmd, ExportOptions(height=720), "in.mp4"), "-cq") == "24"  # only smaller: same quality
    source["bitrate"] = 0
    assert value(eo.adapt(cmd, ExportOptions(eo.SMALL), "in.mp4"), "-cq") == "32"


def test_h265(source):
    cmd = eo.adapt(CMD, ExportOptions(codec=eo.H265), "in.mp4")
    assert value(cmd, "-c:v") == "libx265" and value(cmd, "-tag:v") == "hvc1" and "-profile:v" not in cmd
    assert value(cmd, "-b:v") == "5200000"
    source["codec"] = "hevc"
    assert value(eo.adapt(CMD, ExportOptions(codec=eo.H265), "in.mp4"), "-b:v") == "8000000"
    avi = eo.adapt([*CMD[:-1], "out.avi"], ExportOptions(codec=eo.H265), "in.avi")
    assert value(avi, "-c:v") == "libx264"


def test_resolution_limits_the_short_side_and_never_enlarges(source):
    cmd = eo.adapt(CMD, ExportOptions(height=720), "in.mp4")
    assert value(cmd, "-vf").startswith("hflip,scale=")
    assert int(value(cmd, "-b:v")) == int(8_000_000 * (720 / 1080) ** 2)
    assert value(eo.adapt(CMD, ExportOptions(height=720), "in.mp4", (608, 480)), "-vf") == "hflip"
    assert eo.adapt(CMD, ExportOptions(height=720), "in.mp4", resize=False) is CMD


def test_every_preset_is_found_again():
    assert [eo.preset_of(options) for options in eo.PRESETS.values()] == list(eo.PRESETS)
    assert eo.preset_of(ExportOptions(eo.MEDIUM, eo.H265, 480)) == ""


# ---- the real tools ----
@pytest.fixture(scope="module")
def video(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("export") / "nguồn có dấu.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc2=size=960x540:rate=30000/1001:duration=1",
                    "-f", "lavfi", "-i", "sine=duration=1", "-pix_fmt", "yuv420p", "-shortest", path],
                   capture_output=True, check=True)
    return path


def camera():
    run = [face_follow_service.Sample(i / 30, 300 + i, 270, 80, 80, 0.0) for i in range(30)]
    return Camera([run], (640, 500), (960, 540))


TOOLS = {
    "crop": (lambda v, o: CropWorker(v, o, 10, 10, 640, 500, 1), (614, 480)),
    "crop follow": (lambda v, o: CropFollowWorker(v, o, camera(), (960, 540)), (614, 480)),
    "rotate": (lambda v, o: UtilWorker(v, o, "rotate", "Rotate 90°"), (480, 854)),
    "resize": (lambda v, o: UtilWorker(v, o, "resize", target_size=(800, 500)), (800, 500)),
    "speed": (lambda v, o: SpeedWorker(v, speed_service.SpeedOptions(1.5)), (854, 480)),
    "periodic cut": (lambda v, o: PeriodicCutWorker(v, 0.3, 0.5), (854, 480)),
    "stabilize": (lambda v, o: StabilizeWorker(v, "light", 5), (854, 480)),
    "colour": (lambda v, o: ColorWorker(v, ColorOptions(contrast=20, fade_in=0.2)), (854, 480)),
    "subtitle": (lambda v, o: SubtitleWorker(v, subtitle_service.SubtitleOptions(
        [subtitle_service.SubtitleLine(0, 1, "Xin chào")])), (854, 480)),
    "keyframes": (lambda v, o: KeyframeExportWorker(v, [keyframe_service.new_text_layer(
        0, 10, 60, {"text": "HH", "border": 0}, font_size=40)]), (854, 480)),
    "watermark & ai": (lambda v, o: AIProcessWorker(v, o, None, check_cuda_support(), False, 0, "Square", "", False, 0),
                       (854, 480)),
}


@needs_ffmpeg
@pytest.mark.parametrize("gpu", [False, True], ids=["cpu", "gpu"])
@pytest.mark.parametrize("name", TOOLS)
def test_every_tool_with_h265_and_480p(app, video, tmp_path, monkeypatch, name, gpu):
    if gpu and not check_cuda_support():
        pytest.skip("no NVENC on this computer")
    if name == "stabilize" and not stabilize_service.available():
        pytest.skip("the FFmpeg for macOS has no vidstab")
    if not gpu:
        for module in ("color_service", "crop_service", "crop_follow_worker", "util_service", "speed_worker", "periodic_cut_worker",
                       "stabilize_worker", "subtitle_worker", "keyframe_export_worker"):
            monkeypatch.setattr(f"app.services.{module}.check_cuda_support", lambda: False)
        monkeypatch.setitem(globals(), "check_cuda_support", lambda: False)
    make, size = TOOLS[name]
    eo.use(ExportOptions(eo.MEDIUM, eo.H265, 480))
    worker = make(video, str(tmp_path / "ra.mp4"))
    eo.use(eo.DEFAULT)  # the running job keeps what it started with
    messages = []
    getattr(worker, "log_signal", worker.progress).connect(lambda *args: messages.append(args))
    getattr(worker, "finished_signal", worker.finished).connect(lambda *args: messages.append(args))
    worker.run()
    assert messages[-1][0] is True, messages
    assert not any("trying the CPU" in str(m) for m in messages), messages
    streams = get_media_info(messages[-1][1] if os.path.isfile(messages[-1][1]) else worker.output_path)["streams"]
    picture = next(s for s in streams if s["codec_type"] == "video")
    assert (picture["codec_name"], picture["codec_tag_string"], picture["pix_fmt"]) == ("hevc", "hvc1", "yuv420p")
    assert abs(picture["width"] - size[0]) <= 2 and picture["height"] == size[1]
    assert any(s["codec_type"] == "audio" for s in streams)
