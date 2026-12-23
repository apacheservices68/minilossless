# Author: Banh Vinh (@apacheservices68)
"""12232026 The AI export has one round frame rate; frames are repeated, never played faster, so the sound stays in time."""
import re
import subprocess
from unittest.mock import MagicMock

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import ffmpeg_service
from app.services.steady_fps import SteadyFrames, even_fps
from tests.helpers import needs_ffmpeg


@pytest.mark.parametrize("average,grid,expected", [
    ("60/1", "60/1", 60), ("1499/25", "1499/25", 60), ("30000/1001", "30000/1001", 30), ("10/1", "10/1", 10),
    ("70/3", "30/1", 30),       # a phone that drops to 20 fps in the dark
    ("29/1", "90000/1", 30),    # no real grid
    ("0/0", "0/0", 30), (None, None, 30),
])
def test_round_frame_rate(average, grid, expected):
    assert even_fps(average, grid) == expected


def frames(fps, times, lead=0.0):
    out = []
    steady = SteadyFrames(out.append, fps, lead)
    for number, seconds in enumerate(times):
        steady.put(number, seconds)
    steady.finish()
    return out


def test_frames_are_repeated_where_some_are_missing():
    assert frames(10, [0, 0.1, 0.4, 0.5]) == [0, 1, 1, 1, 2, 3]
    assert frames(10, [0, 0.1], lead=0.3) == [0, 0, 0, 0, 1]  # the picture starts after the sound


def test_almost_round_rates_get_one_frame_more_now_and_then():
    out = frames(60, [n / 59.96 for n in range(5996)])
    assert len(out) == 6000 and set(out) == set(range(5996))


def test_too_many_frames_are_left_out():
    assert frames(10, [0, 0.05, 0.1, 0.2]) in ([0, 2, 3], [1, 2, 3])


def test_a_video_without_times_goes_frame_by_frame():
    assert frames(10, [0, 0, 0, 0]) == [0, 1, 2, 3]


def flashes(path):
    text = subprocess.run([get_ffmpeg_path(), "-v", "error", "-i", path, "-map", "0:v", "-vf",
                           "signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"],
                          capture_output=True, text=True).stdout
    found, bright = [], False
    for seconds, level in re.findall(r"pts_time:(\S+)\s+lavfi.signalstats.YAVG=(\S+)", text):
        if float(level) > 150 and not bright:
            found.append(float(seconds))
        bright = float(level) > 150
    return found


@needs_ffmpeg
@pytest.mark.parametrize("rate,picture", [
    ("30", "select='not(between(t,2,5)*mod(n,2))'"),  # uneven
    ("1498/25", "null"),                              # 59.92
    ("30", "setpts=PTS+0.5/TB"),                      # the picture starts half a second after the sound
])
def test_the_picture_stays_with_the_sound(tmp_path, rate, picture):
    source, output = str(tmp_path / "in.mp4"), str(tmp_path / "out.mp4")
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"color=black:s=320x180:r={rate}:d=8,drawbox=c=white:t=fill:enable='gte(t,1)*lt(mod(t,1),0.09)',{picture}",
                    "-f", "lavfi", "-i", "sine=d=8", "-fps_mode", "vfr", "-pix_fmt", "yuv420p", "-c:v", "libx264",
                    "-c:a", "aac", source], check=True)
    signals = MagicMock()
    ffmpeg_service.process_video_ai(input_video_path=source, output_video_path=output, signals=signals)
    assert signals.finished.emit.call_args[0][0]
    before, after = flashes(source), flashes(output)
    assert len(before) == len(after) == 7
    assert max(abs(a - b) for a, b in zip(before, after)) < 0.04
    stream = [s for s in ffmpeg_service.get_video_info(output)["streams"] if s["codec_type"] == "video"][0]
    assert stream["r_frame_rate"] == stream["avg_frame_rate"] == ("60/1" if rate != "30" else "30/1")
