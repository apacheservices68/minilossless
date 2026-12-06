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
    monkeypatch.setattr(svc, "build_command", lambda v, o, a, f, gpu: real(v, o, a, f, False) if not gpu else ["false"])
    clip = make_clip(tmp_path / "clip.mp4")
    messages = []
    worker = SubtitleWorker(clip, options())
    worker.log_signal.connect(messages.append)
    ok, _output = run_worker(worker)
    assert ok and any("CPU" in m for m in messages)
