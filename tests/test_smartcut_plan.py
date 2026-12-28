# Author: Banh Vinh (@apacheservices68)
"""12272026 Smart Cut near a keyframe: a cut on it copies everything, a cut a hair before it keeps its sound."""
import json
import subprocess

import pytest

from app.core import keyframes_helper as kh
from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.services.smartcut_service_v2 import SmartCutWorkerV2
from tests.helpers import needs_ffmpeg

KEYFRAMES = [0.0, 2.033333, 4.066667, 6.1]


def plan(start, end=5.0):
    return [(p["type"], p["start"], p["end"]) for p in kh.plan_smart_cut_segment(start, end, KEYFRAMES)]


# 12272026 The player gives milliseconds, so a cut on 2.033333 arrives as 2.033 or 2.034
@pytest.mark.parametrize("start", [2.033333, 2.033, 2.034, 2.0334])
def test_a_cut_on_a_keyframe_copies_everything(start):
    assert plan(start) == [("copy", 2.033333, 5.0)]


def test_a_cut_at_the_very_start_copies_everything():
    assert plan(0.0) == [("copy", 0.0, 5.0)]


@pytest.mark.parametrize("before", [0.001, 0.005, 0.011, 0.02])
def test_a_head_too_short_for_sound_is_left_out(before):
    assert plan(2.033333 - before) == [("copy", 2.033333, 5.0)]


def test_a_cut_between_keyframes_encodes_only_up_to_the_next_one():
    assert plan(1.0) == [("encode", 1.0, 2.033333), ("copy", 2.033333, 5.0)]
    assert plan(2.1) == [("encode", 2.1, 4.066667), ("copy", 4.066667, 5.0)]


def test_a_cut_without_a_keyframe_inside_is_encoded():
    assert plan(2.5, 3.5) == [("encode", 2.5, 3.5)]


def test_a_segment_that_ends_right_after_the_keyframe_is_not_lost():
    assert plan(2.02, 2.034)[0] == ("encode", 2.02, 2.033333)


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("plan") / "a.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=30:duration=8",
                    "-f", "lavfi", "-i", "sine=duration=8:sample_rate=48000", "-pix_fmt", "yuv420p", "-c:v", "libx264",
                    "-g", "61", "-sc_threshold", "0", "-c:a", "aac", "-shortest", path], capture_output=True, check=True)
    return path


def packets(path, kind):
    data = subprocess.run([get_ffprobe_path(), "-v", "error", "-select_streams", kind, "-show_packets",
                           "-show_data_hash", "md5", "-of", "json", path], capture_output=True, text=True, check=True)
    return json.loads(data.stdout)["packets"]


@needs_ffmpeg
@pytest.mark.parametrize("off", [0.0, -0.005, -0.011, -0.03])
def test_the_file_begins_at_the_cut_and_has_its_sound(video, tmp_path, off):
    key = kh.get_video_keyframes(video)[1]
    errors = []
    worker = SmartCutWorkerV2(video, str(tmp_path), [{"start": key + off, "end": key + 2.0}], {"export_mode": "separate"})
    worker.error_signal.connect(errors.append)
    worker.run()
    assert errors == []
    made = str(next(tmp_path.glob("*.mp4")))
    sound, pictures = packets(made, "a:0"), packets(made, "v:0")
    # 12272026 Each joined part may bring a packet or two more than it needs
    assert sum(float(p["duration_time"]) for p in sound) == pytest.approx(2.0 - off, abs=0.15)
    assert len(pictures) == pytest.approx(60 - off * 30, abs=3)
    if off > -0.02:
        source = {p["data_hash"] for p in packets(video, "v:0")}
        assert all(p["data_hash"] in source for p in pictures), "every picture is copied"


@needs_ffmpeg
def test_a_head_without_a_sound_packet_does_not_silence_the_segment(tmp_path):
    # 12272026 At 8 kHz one packet lasts 128 ms, so also a longer head can be without sound
    path = str(tmp_path / "slow.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=30:duration=6",
                    "-f", "lavfi", "-i", "sine=duration=6:sample_rate=8000", "-pix_fmt", "yuv420p", "-c:v", "libx264",
                    "-g", "61", "-sc_threshold", "0", "-c:a", "aac", "-shortest", path], capture_output=True, check=True)
    key = kh.get_video_keyframes(path)[1]
    segments = [{"start": key - off, "end": key + 1.5} for off in (0.03, 0.05, 0.07)]
    worker = SmartCutWorkerV2(path, str(tmp_path / "out"), segments, {"export_mode": "separate"})
    (tmp_path / "out").mkdir()
    worker.run()
    made = sorted((tmp_path / "out").glob("*.mp4"))
    assert len(made) == 3
    for file in made:
        assert sum(float(p["duration_time"]) for p in packets(str(file), "a:0")) > 1.2
