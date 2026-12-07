# Author: Banh Vinh (@apacheservices68)
"""KeyframeWorker and the export command: a real encode with layers that move, cancel and the GPU fallback."""
import json
import subprocess
import threading
from fractions import Fraction

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.services import keyframe_service as kf
from app.services import subtitle_service
from app.services.keyframe_export_worker import KeyframeExportWorker
from tests.helpers import needs_ffmpeg, wait_until

W, H = 320, 180


def make_clip(path, seconds=3, rate="20", audio=True):
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"color=c=black:size={W}x{H}:rate={rate}:duration={seconds}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac"]
    cmd += ["-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)]
    subprocess.run(cmd, capture_output=True, check=True)
    return str(path)


def run_worker(worker, timeout=60):
    done = []
    worker.finished_signal.connect(lambda ok, msg: done.append((ok, msg)))
    worker.start()
    wait_until(lambda: done, timeout=timeout)
    worker.wait()
    return done[0]


def bright_center(path, at):
    """Column of the centre of the bright pixels in the frame at `at` seconds, or None (black clip, white text)."""
    raw = subprocess.run([get_ffmpeg_path(), "-v", "quiet", "-ss", str(at), "-i", path, "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    columns = [x for y in range(H) for x in range(W) if raw[y * W + x] > 128]
    return sum(columns) / len(columns) if columns else None


def moving_text(end_x=200):
    layer = kf.new_text_layer(0, 10, 60, {"text": "HHHH", "border": 0}, font_size=40)
    kf.set_keyframe(layer, 2, {"x": end_x})
    return layer


@pytest.fixture(autouse=True)
def cpu_only(monkeypatch):
    import app.services.keyframe_export_worker as worker_module
    monkeypatch.setattr(worker_module, "check_cuda_support", lambda: False)


# ---- command ----
def test_command_pipes_raw_bgra_and_overlays_it():
    cmd = kf.build_command("in.mp4", "out.mp4", 1280, 720, Fraction(30), False)
    assert cmd[cmd.index("-video_size") + 1] == "1280x720" and "pipe:0" in cmd
    assert cmd[cmd.index("-pix_fmt") + 1] == "bgra" and "overlay=0:0" in cmd[cmd.index("-filter_complex") + 1]
    assert "libx264" in cmd and "-bf" not in cmd and "-video_track_timescale" not in cmd and cmd[-1] == "out.mp4"


def test_gpu_command_with_a_fractional_fps_has_no_b_frames():
    cmd = kf.build_command("in.mp4", "out.mp4", 1280, 720, Fraction(24000, 1001), True)
    assert "h264_nvenc" in cmd and cmd[cmd.index("-bf") + 1] == "0"
    assert cmd[cmd.index("-framerate") + 1] == "24000/1001" and cmd[cmd.index("-video_track_timescale") + 1] == "24000"


def test_frame_count_and_output_name(tmp_path):
    assert kf.frame_count(3.0, Fraction(20)) == 60 and kf.frame_count(10.176, Fraction(24000, 1001)) == 244
    assert kf.frame_count(0.001, Fraction(30)) == 1
    video = str(tmp_path / "v.mp4")
    assert kf.output_path(video).endswith("v_kf.mp4")
    open(kf.output_path(video), "w").close()
    assert kf.output_path(video).endswith("v_kf_2.mp4")


# ---- real encodes ----
@needs_ffmpeg
def test_text_really_moves_across_the_exported_video(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    ok, output = run_worker(KeyframeExportWorker(clip, [moving_text()]))
    assert ok and output.endswith("clip_kf.mp4")
    early, late = bright_center(output, 0.1), bright_center(output, 2.5)
    assert early is not None and late is not None and late - early > 120
    middle = bright_center(output, 1.0)
    assert early < middle < late
    info = subtitle_service.probe(output)
    assert info.width == W and info.duration == pytest.approx(3.0, abs=0.3)
    streams = json.loads(subprocess.run([get_ffprobe_path(), "-v", "quiet", "-print_format", "json", "-show_streams",
                                         output], capture_output=True, text=True).stdout)["streams"]
    assert any(s["codec_type"] == "audio" for s in streams)


@needs_ffmpeg
def test_layer_that_starts_late_is_not_there_before(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    layer = kf.new_text_layer(2, 100, 60, {"text": "HHHH", "border": 0}, font_size=40)
    ok, output = run_worker(KeyframeExportWorker(clip, [layer]))
    assert ok and bright_center(output, 0.5) is None and bright_center(output, 2.5) is not None


@needs_ffmpeg
def test_no_layers_fails_before_encoding(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    ok, message = run_worker(KeyframeExportWorker(clip, []))
    assert not ok and "at least one" in message


@needs_ffmpeg
def test_missing_picture_is_skipped_and_logged(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    gone = kf.new_image_layer(0, "/no/such.png", [0, 0, 10, 0, 10, 10, 0, 10])
    messages = []
    worker = KeyframeExportWorker(clip, [gone, moving_text()])
    worker.log_signal.connect(messages.append)
    ok, _output = run_worker(worker)
    assert ok and any("/no/such.png" in m for m in messages)


@needs_ffmpeg
def test_gpu_failure_falls_back_to_cpu(app, tmp_path, monkeypatch):
    import app.services.keyframe_export_worker as worker_module
    monkeypatch.setattr(worker_module, "check_cuda_support", lambda: True)  # claims a GPU that is not there
    real = kf.build_command
    monkeypatch.setattr(kf, "build_command", lambda v, o, w, h, fps, gpu, blocks=(): real(v, o, w, h, fps, False, blocks) if not gpu
                        else ["false"])
    clip = make_clip(tmp_path / "clip.mp4")
    messages = []
    worker = KeyframeExportWorker(clip, [moving_text()])
    worker.log_signal.connect(messages.append)
    ok, _output = run_worker(worker)
    assert ok and any("CPU" in m for m in messages)


@needs_ffmpeg
def test_cancel_stops_ffmpeg_and_removes_the_partial_file(app, tmp_path):
    import os
    clip = make_clip(tmp_path / "clip.mp4", seconds=60)
    worker = KeyframeExportWorker(clip, [moving_text()])
    done = []
    worker.finished_signal.connect(lambda ok, msg: done.append((ok, msg)))
    worker.start()
    wait_until(lambda: any(p.poll() is None for p in worker.job._processes), timeout=30)
    worker.cancel()
    wait_until(lambda: done, timeout=30)
    worker.wait()
    assert done[0][0] is False and not os.path.exists(worker.output_path)


@needs_ffmpeg
def test_ntsc_source_keeps_sane_timestamps(app, tmp_path):
    clip = make_clip(tmp_path / "ntsc.mp4", seconds=3, rate="24000/1001")
    ok, output = run_worker(KeyframeExportWorker(clip, [moving_text()]))
    assert ok
    out = subprocess.run([get_ffprobe_path(), "-v", "quiet", "-select_streams", "v:0", "-show_entries",
                          "packet=dts_time", "-print_format", "json", output], capture_output=True, text=True).stdout
    assert min(float(p["dts_time"]) for p in json.loads(out)["packets"]) > -1.0


# ---- pixelate areas ----
def detail_clip(path, seconds=3):
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc2=size={W}x{H}:rate=20:duration={seconds}",
           "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "12", str(path)]
    subprocess.run(cmd, capture_output=True, check=True)
    return str(path)


def gray_frame(path, at):
    return subprocess.run([get_ffmpeg_path(), "-v", "quiet", "-ss", str(at), "-i", path, "-frames:v", "1",
                           "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout


def roughness(raw, left, right):
    """Mean difference between neighbouring pixels in a column range: high on detail, low inside blocks."""
    total = count = 0
    for y in range(0, H, 3):
        for x in range(left, right - 1):
            total += abs(raw[y * W + x] - raw[y * W + x + 1])
            count += 1
    return total / count


@needs_ffmpeg
def test_a_pixelate_area_blurs_only_its_own_part_of_the_frame(tmp_path):
    clip = detail_clip(tmp_path / "in.mp4")
    area = kf.new_pixelate_layer(0, (160, 0, 160, 180), 40, 40)
    worker = KeyframeExportWorker(clip, [area])
    ok, result = run_worker(worker)
    assert ok, result
    original, made = gray_frame(clip, 1), gray_frame(result, 1)
    assert roughness(made, 5, 150) == pytest.approx(roughness(original, 5, 150), rel=0.3)  # untouched
    assert roughness(made, 165, 315) < roughness(original, 165, 315) / 2  # blocky


@needs_ffmpeg
def test_the_pixelate_area_follows_its_keyframes_and_is_hidden_outside_its_range(tmp_path):
    clip = detail_clip(tmp_path / "in.mp4")
    area = kf.new_pixelate_layer(0, (0, 0, 120, 180), 40, 40)
    kf.set_keyframe(area, 2, {"x": 200})
    area.end = 2.5
    ok, result = run_worker(KeyframeExportWorker(clip, [area]))
    assert ok, result
    start, late, after = gray_frame(result, 0.1), gray_frame(result, 2.0), gray_frame(result, 2.8)
    plain = gray_frame(clip, 0.1)
    assert roughness(start, 5, 110) < roughness(plain, 5, 110) / 2 and \
        roughness(start, 205, 315) == pytest.approx(roughness(plain, 205, 315), rel=0.3)
    assert roughness(late, 205, 315) < roughness(gray_frame(clip, 2.0), 205, 315) / 2
    assert roughness(after, 5, 315) == pytest.approx(roughness(gray_frame(clip, 2.8), 5, 315), rel=0.3)  # gone


@needs_ffmpeg
def test_pixelate_and_a_text_layer_together(tmp_path):
    clip = make_clip(tmp_path / "black.mp4", audio=False)
    text = kf.new_text_layer(0, 10, 60, {"text": "HHHH", "border": 0}, font_size=40)
    area = kf.new_pixelate_layer(0, (0, 0, 100, 100), 20, 20)
    ok, result = run_worker(KeyframeExportWorker(clip, [area, text]))
    assert ok, result
    assert bright_center(result, 1) is not None  # the text is still drawn over the video
