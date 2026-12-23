# Author: Banh Vinh (@apacheservices68)
"""12232026 Divide a video into equal parts."""
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.core.keyframes_helper import build_keyframe_probe_cmd, parse_keyframes
from app.services import ffmpeg_service
from app.services.split_service import split_evenly
from tests.helpers import needs_ffmpeg


def test_equal_parts_without_keyframes():
    parts = split_evenly(10.0, 4)
    assert parts == [{"start": 0.0, "end": 2.5}, {"start": 2.5, "end": 5.0}, {"start": 5.0, "end": 7.5}, {"start": 7.5, "end": 10.0}]


def test_cuts_move_to_the_nearest_keyframe_rounded_up():
    parts = split_evenly(9.0, 3, [0.0, 2.0, 3.3333333, 5.9, 8.0])
    assert [p["start"] for p in parts] == [0.0, 3.334, 5.9] and [p["end"] for p in parts] == [3.334, 5.9, 9.0]


def test_too_few_keyframes_keep_the_equal_cuts():
    assert split_evenly(9.0, 3, [0.0, 4.0]) == split_evenly(9.0, 3)
    assert split_evenly(9.0, 3, [0.0]) == split_evenly(9.0, 3)


@pytest.mark.parametrize("duration,count", [(0.3, 5), (0.0, 2), (10.0, 0)])
def test_parts_that_make_no_sense(duration, count):
    assert split_evenly(duration, count) == []


@needs_ffmpeg
def test_the_exported_parts_hold_every_picture_and_hardly_repeat_any(tmp_path):
    video = str(tmp_path / "v.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=30000/1001:duration=21",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-bf", "3", "-g", "50", video],
                   capture_output=True, check=True)
    keyframes = parse_keyframes(subprocess.run(build_keyframe_probe_cmd(video), capture_output=True, text=True).stdout,
                                from_file_start=True)

    def pictures(path):
        return int(subprocess.run([get_ffprobe_path(), "-v", "error", "-count_packets", "-show_entries",
                                   "stream=nb_read_packets", "-of", "csv=p=0", path],
                                  capture_output=True, text=True, check=True).stdout.strip().strip(","))
    total = 0
    for number, part in enumerate(split_evenly(21.0, 5, keyframes)):
        out = str(tmp_path / f"{number}.mp4")
        start, end = (ffmpeg_service.format_seconds_to_time(part[key]) for key in ("start", "end"))
        ffmpeg_service.cut_video(video, out, start, end, part["end"] - part["start"])
        total += pictures(out)
    assert 0 <= total - pictures(video) <= 4 * 4
