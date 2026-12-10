# Author: Banh Vinh (@apacheservices68)
"""SubtitleWorker: a real burn, validation errors, cancel and the GPU to CPU fallback."""
import os
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import subtitle_service as svc
from app.services.subtitle_worker import SubtitleWorker
from tests.helpers import needs_ffmpeg, wait_until


def make_clip(path, seconds=3):
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc=size=320x180:rate=20:duration={seconds}",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac",
           "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)]
    subprocess.run(cmd, capture_output=True, check=True)
    return str(path)


def run_worker(worker):
    done = []
    worker.finished_signal.connect(lambda ok, msg: done.append((ok, msg)))
    worker.start()
    wait_until(lambda: done, timeout=60)
    worker.wait()
    return done[0]


def options(*lines):
    return svc.SubtitleOptions(list(lines) or [svc.SubtitleLine(0, 2, "Xin chào")])


@needs_ffmpeg
def test_burn_writes_a_new_file_and_removes_the_temp_ass(app, tmp_path, monkeypatch):
    import app.services.subtitle_worker as worker_module
    monkeypatch.setattr(worker_module, "check_cuda_support", lambda: False)
    clip = make_clip(tmp_path / "clip.mp4")
    seen = []
    real = svc.write_ass_file
    monkeypatch.setattr(svc, "write_ass_file", lambda path, *a: (seen.append(path), real(path, *a)))
    ok, output = run_worker(SubtitleWorker(clip, options()))
    assert ok and output.endswith("clip_sub.mp4") and os.path.getsize(output) > 0
    assert seen and not os.path.exists(seen[0])
    assert svc.probe(output).width == 320


@needs_ffmpeg
def test_burn_changes_the_picture(app, tmp_path, monkeypatch):
    import app.services.subtitle_worker as worker_module
    monkeypatch.setattr(worker_module, "check_cuda_support", lambda: False)
    clip = make_clip(tmp_path / "clip.mp4")
    ok, output = run_worker(SubtitleWorker(clip, options(svc.SubtitleLine(0, 3, "WWWWWWWW"))))
    assert ok

    def frame(path):
        return subprocess.run([get_ffmpeg_path(), "-v", "quiet", "-ss", "1", "-i", path, "-frames:v", "1",
                               "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    assert frame(clip) != frame(output)


def test_empty_lines_fail_before_encoding(app, tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"x")
    ok, message = run_worker(SubtitleWorker(str(clip), svc.SubtitleOptions([])))
    assert not ok and "at least one" in message


@needs_ffmpeg
def test_gpu_failure_falls_back_to_cpu(app, tmp_path, monkeypatch):
    import app.services.subtitle_worker as worker_module
    monkeypatch.setattr(worker_module, "check_cuda_support", lambda: True)  # claims a GPU that is not there
    real = svc.build_command
    monkeypatch.setattr(svc, "build_command", lambda v, o, a, f, gpu, fps=None: real(v, o, a, f, False) if not gpu else ["false"])
    clip = make_clip(tmp_path / "clip.mp4")
    messages = []
    worker = SubtitleWorker(clip, options())
    worker.log_signal.connect(messages.append)
    ok, _output = run_worker(worker)
    assert ok and any("CPU" in m for m in messages)


@needs_ffmpeg
def test_ntsc_source_gives_sane_timestamps(app, tmp_path):
    """24000/1001 used to leave a first DTS of about -125 s with NVENC, and the player stopped a few seconds in."""
    import json
    clip = tmp_path / "ntsc.mp4"
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24000/1001:duration=3",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", str(clip)], capture_output=True, check=True)
    ok, output = run_worker(SubtitleWorker(str(clip), options()))
    assert ok
    from app.core.ffmpeg_resolver import get_ffprobe_path
    out = subprocess.run([get_ffprobe_path(), "-v", "quiet", "-select_streams", "v:0", "-show_entries",
                          "packet=dts_time", "-print_format", "json", output], capture_output=True, text=True).stdout
    assert min(float(p["dts_time"]) for p in json.loads(out)["packets"]) > -1.0


# 12102026 The burned file keeps the source's video bitrate and gets its audio untouched
def test_burn_command_uses_the_source_bitrate_and_copies_the_audio(tmp_path):
    from app.core.helpers import get_source_streams
    source = str(tmp_path / "source.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=size=320x180:rate=30:duration=2", "-f", "lavfi", "-i", "sine=duration=2",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-b:v", "400k", "-c:a", "aac", source], check=True)
    bitrate, audio = get_source_streams(source)
    assert bitrate > 0 and audio == ["aac"]
    for use_gpu in (True, False):
        cmd = svc.build_command(source, "out.mp4", "a.ass", "", use_gpu)
        assert cmd[cmd.index("-b:v") + 1] == str(bitrate) and cmd[cmd.index("-c:a") + 1] == "copy"
        assert "-cq" not in cmd and "-crf" not in cmd


def test_burn_command_uses_fixed_quality_only_without_a_source_bitrate(monkeypatch):
    monkeypatch.setattr(svc, "get_source_streams", lambda path: (0, []))
    gpu = svc.build_command("in.mp4", "out.mp4", "a.ass", "", True)
    cpu = svc.build_command("in.mp4", "out.mp4", "a.ass", "", False)
    assert gpu[gpu.index("-cq") + 1] == "26" and cpu[cpu.index("-crf") + 1] == "26"
    assert "-maxrate" not in gpu + cpu
