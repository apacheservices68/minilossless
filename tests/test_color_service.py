# Author: Banh Vinh (@apacheservices68)
"""12222026 Colours and fades."""
import subprocess
from fractions import Fraction

import cv2
import numpy as np
import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.helpers import get_media_info
from app.services import color_service as service
from app.services.color_service import ColorOptions
from tests.helpers import needs_ffmpeg


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("color") / "màu.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "color=0x806040:size=160x120:rate=20:duration=3",
                    "-f", "lavfi", "-i", "sine=duration=3", "-pix_fmt", "yuv420p", path], capture_output=True, check=True)
    return path


def result(video, options):
    worker, results = service.ColorWorker(video, options), []
    worker.finished_signal.connect(lambda ok, text: results.append((ok, text)))
    worker.run()
    assert results[0][0], results
    reader, means = cv2.VideoCapture(results[0][1]), []
    while (frame := reader.read()[1]) is not None:
        means.append(frame.reshape(-1, 3).mean(axis=0)[::-1])  # red, green, blue
    reader.release()
    return results[0][1], np.array(means)


def test_only_what_was_changed_is_in_the_filter():
    assert service.color_filter(ColorOptions(fade_in=1)) == ""
    assert service.color_filter(ColorOptions(contrast=50)).startswith("eq=brightness=0.000:contrast=1.300")
    assert service.color_filter(ColorOptions(warmth=100)) == "colortemperature=temperature=3250:pl=1"
    assert service.fade_filter("fade", ColorOptions(fade_out=3), 2) == "fade=t=out:st=1.000:d=1.000"
    with pytest.raises(ValueError):
        service.build_command("a.mp4", "b.mp4", ColorOptions(), 5, False)


@needs_ffmpeg
def test_the_colours_go_the_right_way(app, video):
    plain = cv2.VideoCapture(video).read()[1].reshape(-1, 3).mean(axis=0)[::-1]
    out, warm = result(video, ColorOptions(warmth=60))
    assert warm[5][0] - warm[5][2] > plain[0] - plain[2] + 10  # more red against blue
    assert get_media_info(out)["streams"][1]["codec_name"] == "aac" and len(warm) == 60
    assert result(video, ColorOptions(warmth=-60))[1][5][2] > plain[2] + 3  # the exact shift depends on the machine
    assert result(video, ColorOptions(brightness=50))[1][5].mean() > plain.mean() + 20
    assert np.ptp(result(video, ColorOptions(saturation=-100))[1][5]) < 4  # grey


@needs_ffmpeg
def test_fades_reach_black_and_silence_at_both_ends(app, video):
    out, means = result(video, ColorOptions(fade_in=1, fade_out=1))
    light = means.mean(axis=1)
    assert light[0] < 3 and light[-1] < 8 and light[10] < light[30] - 20 and light[50] < light[30] - 20
    sound = np.abs(np.frombuffer(subprocess.run(
        [get_ffmpeg_path(), "-v", "error", "-i", out, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
        capture_output=True, check=True).stdout, np.float32))
    assert sound[:200].max() < 0.02 and sound[11000:13000].max() > 0.1 and sound[23800:24000].max() < 0.02


@needs_ffmpeg
def test_the_preview_is_one_picture_with_the_same_colours(app, video):
    worker = service.ColorPreviewWorker(video, 1.0, ColorOptions(saturation=-100))
    worker.run()
    picture = cv2.imdecode(np.frombuffer(worker.png, np.uint8), cv2.IMREAD_COLOR)
    assert picture.shape[1] == service.PREVIEW_WIDTH and np.ptp(picture.reshape(-1, 3).mean(axis=0)) < 4


def test_no_b_frames_on_the_gpu_with_a_fractional_fps(monkeypatch):
    monkeypatch.setattr(service, "get_source_streams", lambda path: (4_000_000, ["aac"]))
    cmd = service.build_command("a.mp4", "b.mp4", ColorOptions(contrast=5), 5, True, Fraction(30000, 1001))
    assert cmd[cmd.index("-bf") + 1] == "0" and cmd[cmd.index("-b:v") + 1] == "4000000"
    assert cmd[cmd.index("-c:a") + 1] == "copy"
