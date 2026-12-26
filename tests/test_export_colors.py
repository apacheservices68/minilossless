# Author: Banh Vinh (@apacheservices68)
"""12262026 The Watermark & AI export keeps the colours of the source, and the blur comes out as it was drawn."""
import subprocess
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest

from app.ai import pipeline
from app.core import ffmpeg_config
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import ffmpeg_service
from tests.helpers import needs_ffmpeg

pytestmark = needs_ffmpeg
SIZE = (320, 180)
FACE = (110, 50, 80, 80)


def make_video(path, tags):
    # The picture is made with the matrix it is tagged with; otherwise some colours do not exist in RGB and are cut
    matrix = "bt709" if "bt709" in tags else "smpte170m"
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10:d=1",
                    "-vf", f"scale=out_color_matrix={matrix}:out_range=tv", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", *tags, str(path)], check=True)
    return str(path)


def planes(path):
    """The stored Y, U, V values: what a wrong matrix changes."""
    raw = subprocess.run([get_ffmpeg_path(), "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SIZE[1] * 3 // 2, SIZE[0]).astype(float)


def colour_of(path):
    stream = ffmpeg_service.get_video_info(path)["streams"][0]
    return [stream.get(key) for key in ("color_space", "color_primaries", "color_transfer")]


def export(source, output, **options):
    signals = MagicMock()
    ffmpeg_service.process_video_ai(input_video_path=source, output_video_path=output, signals=signals, **options)
    success, message = signals.finished.emit.call_args[0]
    assert success, message


@pytest.mark.parametrize("space", ["bt709", "smpte170m", None])
def test_colours_do_not_shift(tmp_path, monkeypatch, space):
    monkeypatch.setattr(ffmpeg_service, "get_origin_bitrate", lambda _path: 4_000_000)
    tags = ["-colorspace", space, "-color_primaries", space, "-color_trc", space] if space else []
    source, output = make_video(tmp_path / "in.mp4", tags), str(tmp_path / "out.mp4")
    export(source, output)
    before, after = planes(source), planes(output)
    assert before.shape == after.shape
    assert abs(before - after).mean() < 3  # BT.709 written as BT.601: about 8
    assert colour_of(output) == colour_of(source)


@pytest.mark.parametrize("style", ["Gaussian", "Pixel", "Box", "Blackout"])
def test_the_blur_comes_out_as_it_was_drawn(tmp_path, monkeypatch, style):
    monkeypatch.setattr(ffmpeg_service, "get_origin_bitrate", lambda _path: 4_000_000)
    monkeypatch.setattr(ffmpeg_service, "get_face_detector", lambda: object())
    monkeypatch.setattr(pipeline, "detect_faces", lambda _detector, _frame: [FACE])
    drawn, real = [], pipeline.AIPipeline.process_frame

    def process_frame(self, frame, **options):
        drawn.append((frame.copy(), real(self, frame=frame, **options)))
        return drawn[-1][1]

    monkeypatch.setattr(pipeline.AIPipeline, "process_frame", process_frame)
    source, output = make_video(tmp_path / "in.mp4", ["-colorspace", "bt709"]), str(tmp_path / "out.mp4")
    export(source, output, face_blur_enabled=True, face_blur_style=style, face_blur_strength=25)

    exported, capture = [], cv2.VideoCapture(output)
    while (answer := capture.read())[0]:
        exported.append(answer[1])
    assert len(exported) == len(drawn) == 10
    for (before, blurred), result in zip(drawn, exported):
        x, y, w, h = FACE
        inside = np.s_[y + 10:y + h - 10, x + 10:x + w - 10]
        to_blur = abs(result[inside].astype(float) - blurred[inside]).mean()
        to_face = abs(result[inside].astype(float) - before[inside]).mean()
        # 5: the sharp edges of the pixel blocks lose some colour, as in every 4:2:0 video
        assert to_blur < 5 and to_face > 3 * to_blur


def test_a_video_without_a_known_matrix_keeps_the_old_command():
    args = (320, 180, 10, "wm.png", "in.mp4", False, "out.mp4", 1000)
    plain = ffmpeg_config.get_ffmpeg_pipe_cmd(*args)
    for stream in ({}, {"color_space": "unknown"}, {"color_space": "bt2020nc"}):
        assert ffmpeg_config.get_ffmpeg_pipe_cmd(*args, color_stream=stream) == plain
