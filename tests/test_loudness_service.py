# Author: Banh Vinh (@apacheservices68)
import json
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import loudness_service as ls

MEASURED = {"input_i": "-27.5", "input_tp": "-9.1", "input_lra": "2.1", "input_thresh": "-38.0", "target_offset": "0.4"}


def test_parse_measurement_takes_the_json_block_out_of_the_log():
    log = "size=N/A time=00:00:01.00\n[Parsed_loudnorm_0 @ 0x1]\n" + json.dumps(MEASURED, indent=4) + "\n"
    assert ls.parse_measurement(log)["input_i"] == "-27.5"
    with pytest.raises(ValueError):
        ls.parse_measurement("no json here")


def test_silent_audio_is_detected():
    assert ls.is_silent({"input_i": "-inf"})
    assert ls.is_silent({"input_i": "-70.0"})
    assert not ls.is_silent({"input_i": "-27.5"})


def test_audio_bitrate_stays_in_range():
    assert ls.pick_audio_bitrate(0) == ls.DEFAULT_AUDIO_BITRATE
    assert ls.pick_audio_bitrate(64_000) == ls.MIN_AUDIO_BITRATE
    assert ls.pick_audio_bitrate(160_000) == 160_000
    assert ls.pick_audio_bitrate(900_000) == ls.MAX_AUDIO_BITRATE


def test_apply_command_copies_video_and_uses_measured_values(tmp_path):
    cmd = ls.build_apply_command("in.mp4", str(tmp_path / "out.mp4"), "podcast", MEASURED, 44100, 160_000)
    assert cmd[cmd.index("-c:v") + 1] == "copy"
    audio_filter = cmd[cmd.index("-af") + 1]
    assert "I=-16.0" in audio_filter and "TP=-1.5" in audio_filter and "measured_I=-27.5" in audio_filter
    assert "linear=true" in audio_filter
    assert cmd[cmd.index("-ar") + 1] == "44100" and cmd[cmd.index("-b:a") + 1] == "160000"
    assert "+faststart" in cmd


def test_unique_output_path_never_overwrites(tmp_path):
    video = tmp_path / "a.mp4"
    video.write_bytes(b"x")
    first = ls.unique_output_path(str(video))
    assert first.endswith("a_loud.mp4")
    (tmp_path / "a_loud.mp4").write_bytes(b"x")
    assert ls.unique_output_path(str(video)).endswith("a_loud_2.mp4")


def _make_quiet_video(path, volume):
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=duration=4:size=160x120:rate=10",
           "-f", "lavfi", "-i", f"sine=frequency=440:duration=4,volume={volume}",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)]
    subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, check=True)


def test_worker_brings_a_quiet_video_to_the_target(tmp_path):
    video = tmp_path / "quiet.mp4"
    _make_quiet_video(video, 0.05)
    worker = ls.LoudnessWorker(str(video), "video")
    results = []
    worker.finished_signal.connect(lambda ok, result: results.append((ok, result)))
    worker.run()
    assert results and results[0][0], results
    after = ls.parse_measurement(subprocess.run(
        ls.build_measure_command(results[0][1], "video"), capture_output=True, stdin=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace").stderr)
    assert abs(float(after["input_i"]) - (-14.0)) < 1.5
    before = ls.parse_measurement(subprocess.run(
        ls.build_measure_command(str(video), "video"), capture_output=True, stdin=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace").stderr)
    assert float(before["input_i"]) < -25


def test_worker_refuses_a_silent_video(tmp_path):
    video = tmp_path / "silent.mp4"
    _make_quiet_video(video, 0.0)
    worker = ls.LoudnessWorker(str(video), "video")
    results = []
    worker.finished_signal.connect(lambda ok, result: results.append((ok, result)))
    worker.run()
    assert results and results[0][0] is False
