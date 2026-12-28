# Author: Banh Vinh (@apacheservices68)
"""12272026 The AI blur works on several frames at once; the video must be the same as when it did one after the other."""
import subprocess
import threading
import time

import cv2
import numpy as np
import pytest

from app.ai import detectors, pipeline
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import ffmpeg_service, steady_fps
from app.services.frame_flow import WAITING, ReadAhead, WriteBehind
from tests.helpers import needs_ffmpeg


def threads():
    return [t.name for t in threading.enumerate() if t.name.startswith("frame ")]


def test_everything_passes_once_and_in_order():
    items, written = iter(range(200)), []
    with WriteBehind(lambda a, b: written.append((a, b))) as writer, ReadAhead(lambda: next(items, None)) as reader:
        for item in reader:
            writer.put(item, -item)
        writer.finish()
    assert written == [(n, -n) for n in range(200)] and not threads()


def test_few_frames_wait_and_leaving_early_stops_the_reader():
    read = []

    def endless():
        read.append(1)
        return len(read)

    with ReadAhead(endless) as reader:
        assert next(iter(reader)) == 1
        time.sleep(0.2)
        assert len(read) <= WAITING + 2
    assert not threads()


def test_errors_reach_the_caller():
    def broken():
        raise ValueError("bad frame")

    with pytest.raises(ValueError, match="bad frame"), ReadAhead(broken) as reader:
        list(reader)

    def full(_item):
        raise OSError("pipe")

    with pytest.raises(OSError, match="pipe"), WriteBehind(full) as writer:
        for item in range(100):
            writer.put(item)
    with pytest.raises(OSError, match="pipe"), WriteBehind(full) as writer:
        writer.put(1)
        writer.finish()
    assert not threads()


class Models:
    """Stands in for both face models: a bright square is a face, seen in some frames only weakly or not at all."""

    def detect(self, image):
        return type("Result", (), {"detections": []})()

    def setInputSize(self, _size):
        pass

    def close(self):
        pass


def bright_square(_self, frame):
    rows, columns = np.nonzero(frame[:, :, 1] > 200)
    if not len(rows):
        return []
    x, y = int(columns.min()), int(rows.min())
    return [((x, y, int(columns.max()) - x + 1, int(rows.max()) - y + 1), 0.95, float(x % 40) - 20)]


@needs_ffmpeg
@pytest.mark.parametrize("shape,style", [("Ellipse", "Gaussian"), ("Square", "Pixel")])
def test_the_export_gives_ffmpeg_the_frames_of_one_after_the_other(tmp_path, monkeypatch, shape, style):
    monkeypatch.setattr(detectors.CombinedFaceDetector, "_yunet_boxes", bright_square)
    monkeypatch.setattr(ffmpeg_service, "get_face_detector", lambda: detectors.CombinedFaceDetector(Models(), Models()))
    source = str(tmp_path / "in.mp4")
    # The square moves, and is away for a while: then the box is held and moved with the picture
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=25:d=2,eq=brightness=-0.3",
                    "-f", "lavfi", "-i", "color=white:s=60x60:r=25:d=2", "-filter_complex",
                    "[0][1]overlay=x=40+t*60:y=70:enable='not(between(t,0.8,1.2))'", "-c:v", "libx264", "-pix_fmt", "yuv420p", source], check=True)
    options = dict(face_blur_enabled=True, face_blur_pct=100.0, face_blur_type=shape, face_blur_image_path=None,
                   face_blur_style=style, face_blur_strength=21, bg_blur_enabled=False, bg_blur_strength=1)
    written, real_put = [], steady_fps.SteadyFrames.put
    monkeypatch.setattr(steady_fps.SteadyFrames, "put", lambda self, frame, seconds: (written.append(frame), real_put(self, frame, seconds)))
    ffmpeg_service.process_video_ai(input_video_path=source, output_video_path=str(tmp_path / "out.mp4"), **options)

    tool = pipeline.AIPipeline(detector=detectors.CombinedFaceDetector(Models(), Models()))
    capture, wanted, plain = cv2.VideoCapture(source), [], []
    while (answer := capture.read())[0]:
        plain.append(answer[1].tobytes())
        wanted.append(tool.process_frame(frame=answer[1], **options).tobytes())
    assert len(written) == 50 and written == wanted and sum(a != b for a, b in zip(plain, wanted)) > 40
    assert not threads()


@needs_ffmpeg
def test_cancelling_and_a_dead_ffmpeg_end_all_threads(tmp_path, monkeypatch):
    source, said = str(tmp_path / "in.mp4"), []
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=25:d=4",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", source], check=True)
    worker = type("Worker", (), {"_is_cancelled": False})()
    signals = type("Signals", (), {})()
    signals.finished = type("S", (), {"emit": staticmethod(lambda *a: said.append(a))})()
    signals.progress = type("S", (), {"emit": staticmethod(lambda pct, _m: setattr(worker, "_is_cancelled", pct >= 20))})()
    ffmpeg_service.process_video_ai(input_video_path=source, output_video_path=str(tmp_path / "a.mp4"), signals=signals, worker=worker)
    assert said[-1] == (False, "Process was cancelled by user.") and not threads()

    signals.progress.emit = lambda *_a: None
    worker._is_cancelled = False
    ffmpeg_service.process_video_ai(input_video_path=source, output_video_path=str(tmp_path / "nowhere" / "a.mp4"), signals=signals, worker=worker)
    assert said[-1][0] is False and not threads()
