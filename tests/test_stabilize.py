# Author: Banh Vinh (@apacheservices68)
import os
import subprocess
from fractions import Fraction
from unittest.mock import patch

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import stabilize_service as svc
from app.services.stabilize_worker import StabilizeWorker
from app.ui.components.utils.right_stabilize_block_widget import RightStabilizeBlockWidget
from tests.helpers import needs_vidstab


def test_the_button_stays_off_when_ffmpeg_cannot_stabilize(qapp, monkeypatch):
    monkeypatch.setattr(svc, "available", lambda: False)
    block = RightStabilizeBlockWidget()
    assert not block.apply_button.isEnabled() and "macOS" in block.apply_button.toolTip()
    block.set_idle(True)  # another job has ended
    assert not block.apply_button.isEnabled()
    monkeypatch.setattr(svc, "available", lambda: True)
    block = RightStabilizeBlockWidget()
    assert block.apply_button.isEnabled() and "macOS" not in block.apply_button.toolTip()


def test_only_macos_asks_ffmpeg_for_the_filter(monkeypatch):
    asked = []

    def run(cmd, **_options):
        asked.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, " ... loudnorm A->A", "")

    monkeypatch.setattr(svc.subprocess, "run", run)
    for system, wanted, calls in (("linux", True, 0), ("win32", True, 0), ("darwin", False, 1)):
        monkeypatch.setattr(svc.sys, "platform", system)
        svc.available.cache_clear()
        assert svc.available() is wanted and len(asked) == calls
    svc.available.cache_clear()


def test_output_path_is_unique_and_mp4_family(tmp_path):
    video = tmp_path / "clip.mkv"
    video.write_bytes(b"x")
    assert svc.output_path(str(video)).endswith("clip_stabilized.mp4")
    (tmp_path / "clip_stabilized.mp4").write_bytes(b"x")
    assert svc.output_path(str(video)).endswith("clip_stabilized_2.mp4")
    mov = tmp_path / "a.mov"
    assert svc.output_path(str(mov)).endswith("a_stabilized.mov")


def test_filters_use_the_level_and_clamp_the_zoom():
    assert "shakiness=8" in svc.detect_filter("strong") and svc.TRANSFORMS_FILE in svc.detect_filter("strong")
    text = svc.transform_filter("light", 99)
    assert "smoothing=10" in text and f"zoom={svc.ZOOM_MAX}" in text and "optzoom=0" in text
    assert "zoom=0" in svc.transform_filter("light", -5)


def test_transform_command_keeps_the_source_bitrate_and_copies_audio():
    with patch.object(svc, "get_source_streams", return_value=(4_000_000, ["aac"])):
        cmd = svc.build_transform_command("in.mp4", "out.mp4", "medium", 5, False)
    assert cmd[cmd.index("-b:v") + 1] == "4000000" and "-crf" not in cmd
    assert cmd[cmd.index("-c:a") + 1] == "copy"
    with patch.object(svc, "get_source_streams", return_value=(0, ["pcm_s16le"])):
        cmd = svc.build_transform_command("in.mp4", "out.mp4", "medium", 5, False)
    assert "-crf" in cmd and cmd[cmd.index("-c:a") + 1] == "aac"  # source bitrate unknown: fallback quality


def test_gpu_command_has_no_bframes_for_a_fractional_fps():
    with patch.object(svc, "get_source_streams", return_value=(4_000_000, ["aac"])):
        cmd = svc.build_transform_command("in.mp4", "out.mp4", "medium", 5, True, Fraction(30000, 1001))
        assert "-bf" in cmd
        assert "-bf" not in svc.build_transform_command("in.mp4", "out.mp4", "medium", 5, True, Fraction(30))


def _make_shaky_video(path):
    # 14122026 A test pattern slid around by a changing offset: the "camera" shakes
    shake = "crop=w=iw-32:h=ih-32:x=16+14*sin(n/2.3):y=16+10*cos(n/1.7)"
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc2=duration=3:size=320x240:rate=15",
           "-f", "lavfi", "-i", "sine=duration=3", "-vf", shake, "-pix_fmt", "yuv420p", "-c:a", "aac",
           "-shortest", str(path)]
    subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, check=True)


@needs_vidstab
def test_worker_stabilizes_a_video_in_a_folder_with_accents(tmp_path):
    folder = tmp_path / "thư mục có dấu"
    folder.mkdir()
    video = folder / "rung lắc.mp4"
    _make_shaky_video(video)
    worker = StabilizeWorker(str(video), "medium", 5)
    results = []
    worker.finished_signal.connect(lambda ok, result: results.append((ok, result)))
    worker.run()
    assert results and results[0][0], results
    out = results[0][1]
    assert os.path.isfile(out) and out.endswith("_stabilized.mp4")
    probe = subprocess.run([get_ffmpeg_path(), "-i", out], capture_output=True, text=True, stdin=subprocess.DEVNULL).stderr
    assert "288x208" in probe and "Audio:" in probe  # same size as the source (the crop in the test video), audio kept
