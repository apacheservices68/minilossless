# Author: Banh Vinh (@apacheservices68)
"""12222026 The path of a crop box that follows a face, and the export that uses it."""
import subprocess

import cv2
import numpy as np
import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import crop_follow_service as service
from app.services import crop_follow_worker as workers
from app.services import face_follow_service as follow
from tests.helpers import needs_ffmpeg

FPS = 25
FRAME = (640, 360)
SIZE = (200, 360)


def face(index, x, y=180.0, size=60.0):
    return follow.Sample(index / FPS, x, y, size, size, 0.0)


def frames_of(*positions):
    """`positions`: per frame a tuple with the x of every face."""
    return [(i / FPS, [face(i, x) for x in xs]) for i, xs in enumerate(positions)]


def test_the_face_at_the_playhead_is_followed_both_ways():
    frames = frames_of(*[(100 + i, 500 - i) for i in range(100)])
    runs = service.faces_path(frames, 2.0, (450, 180))
    assert len(runs) == 1 and [s.x for s in runs[0]] == [500 - i for i in range(100)]
    assert [s.time for s in runs[0]] == sorted(s.time for s in runs[0])


def test_a_cut_makes_two_parts_wherever_the_playhead_is():
    frames = frames_of(*[(100,)] * 50 + [(500,)] * 50)
    for playhead in (0.0, 1.0, 1.9, 1.96, 2.0, 3.0, 99.0):
        runs = service.faces_path(frames, playhead, (0, 0))
        assert [(run[0].time, run[-1].time) for run in runs] == [(0, 49 / FPS), (2, 99 / FPS)], playhead
    assert service.faces_path([], 0, (0, 0)) == []


def test_the_camera_ignores_small_moves_and_follows_large_ones():
    small = [face(i, 300 + 8 * np.sin(i / 5)) for i in range(200)]
    still = service.Camera([small], SIZE, FRAME)
    assert len({still.corner_at(t / 10)[0] for t in range(80)}) == 1
    walk = [face(i, 150 + 2 * i) for i in range(170)]
    camera = service.Camera([walk], SIZE, FRAME)
    xs = [camera.corner_at(i / FPS)[0] for i in range(170)]
    assert max(abs(b - a) for a, b in zip(xs, xs[1:])) <= 4 and xs == sorted(xs)
    for i in range(0, 170, 10):  # the face never gets near the side of the box, but at the edge of the picture
        assert 0 <= xs[i] <= FRAME[0] - SIZE[0]
        if 0 < xs[i] < FRAME[0] - SIZE[0]:
            assert 0.35 < (150 + 2 * i - xs[i]) / SIZE[0] < 0.65


def test_the_camera_jumps_at_a_cut_and_waits_without_a_face():
    camera = service.Camera([[face(i, 150) for i in range(25)], [face(i, 450) for i in range(50, 75)]], SIZE, FRAME)
    assert [camera.corner_at(t)[0] for t in (0, 0.9, 1.5, 1.99, 2.0, 9)] == [50, 50, 50, 50, 350, 350]
    moves = camera.moves(FPS)
    assert moves == [(0.0, 50, 0), (pytest.approx(2 - 0.5 / FPS), 350, 0)]
    assert service.commands_text(moves, 0.1) == "0.0000 crop x 50, crop y 0;\n2.0800 crop x 350, crop y 0;\n"


def test_the_offset_moves_the_framing():
    run = [face(i, 300) for i in range(50)]
    small = (100, 100)
    plain, moved = (service.Camera([run], small, FRAME, offset).corner_at(1) for offset in ((0, 0), (15, -20)))
    assert (moved[0] - plain[0], moved[1] - plain[1]) == (15, -20)
    assert plain[1] == 180 - 50 + 8  # the face is a little above the middle


def test_the_output_never_overwrites(tmp_path):
    source = tmp_path / "a.webm"
    assert service.output_path(str(source)) == str(tmp_path / "a_cropped.mp4")
    (tmp_path / "a_cropped.mp4").write_bytes(b"x")
    assert service.output_path(str(source)) == str(tmp_path / "a_cropped_2.mp4")


# ---- with FFmpeg ----
class SquareDetector:
    """Finds the green square of the test clip."""
    face_meter = None

    def detect_boxes(self, frame):
        ys, xs = np.nonzero((frame[:, :, 1] > 120) & (frame[:, :, 2] < 90))
        self.last_angles = [0.0] if len(xs) else []
        return [(int(xs.min()), int(ys.min()), int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1)] if len(xs) else []

    def close(self):
        pass


def square_x(index):
    """The square walks to the right for 2 s; then the shot changes and it stands at the far left."""
    return 100 + 6 * index if index < 50 else 60


@pytest.fixture
def clip(tmp_path):
    raw = b""
    for index in range(100):
        frame = np.full((360, 640, 3), 60 if index < 50 else 160, np.uint8)
        frame[150:210, square_x(index):square_x(index) + 60] = (0, 200, 0)
        raw += frame.tobytes()
    path = str(tmp_path / "in put.mp4")  # B-frames and sound, and a space in the name
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "640x360", "-r", str(FPS),
                    "-i", "pipe:0", "-f", "lavfi", "-i", "sine=duration=4", "-pix_fmt", "yuv420p", "-c:v", "libx264",
                    "-bf", "2", "-c:a", "aac", path], input=raw, capture_output=True, check=True)
    return path


@needs_ffmpeg
def test_search_and_export_keep_the_square_in_every_frame(app, clip, monkeypatch):
    monkeypatch.setattr(follow, "get_face_detector", SquareDetector)
    monkeypatch.setattr(workers, "check_cuda_support", lambda: False)
    search = workers.CropFaceSearchWorker(clip, 0.5, (100, 180), FRAME)
    search.run()
    assert search.done and not search.error and [round(run[0].time, 2) for run in search.runs] == [0, 2]
    camera = service.Camera(search.runs, SIZE, FRAME)
    export = workers.CropFollowWorker(clip, service.output_path(clip), camera, FRAME)
    results = []
    export.finished_signal.connect(lambda *result: results.append(result))
    export.run()
    assert results == [(True, export.output_path)]
    capture = cv2.VideoCapture(export.output_path)
    index = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        assert frame.shape[:2] == (360, 200)
        found = SquareDetector().detect_boxes(frame)
        assert found, f"frame {index}: no square"
        # Exactly where the preview had it, to a pixel or two of the encoder: the frame at the cut included
        assert found[0][0] == pytest.approx(square_x(index) - camera.corner_at(index / FPS)[0], abs=3), index
        assert found[0][2] >= 55
        index += 1
    assert index == 100


@needs_ffmpeg
def test_no_face_and_cancel(app, clip, monkeypatch):
    class Blind(SquareDetector):
        def detect_boxes(self, frame):
            self.last_angles = []
            return []
    monkeypatch.setattr(follow, "get_face_detector", Blind)
    search = workers.CropFaceSearchWorker(clip, 0, (0, 0), FRAME)
    search.run()
    assert search.error == "No face was found in the video."
    search = workers.CropFaceSearchWorker(clip, 0, (0, 0), FRAME)
    search.cancel()
    search.run()
    assert search.done and "Cancelled" in search.error and not search.runs


@needs_ffmpeg
@pytest.mark.parametrize("name", ["clip.ts", "clip.mp4"])
def test_the_box_moves_on_time_when_the_file_does_not_start_at_zero(tmp_path, name):
    """12272026 A .ts file starts at 1.4 s or so; that was added to the time of every move."""
    source, output = tmp_path / name, tmp_path / "out.mp4"
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=128x64:r=10:d=3",
                    "-vf", "drawbox=x=64:w=64:h=64:color=white:t=fill", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(source)], check=True)
    moves = [(0.0, 0, 0), (0.95, 64, 0)]
    offset = service.video_offset(str(source))
    assert offset == pytest.approx(0, abs=0.01)
    (tmp_path / service.COMMANDS_FILE).write_text(service.commands_text(moves, offset))
    command = service.build_command(str(source), str(output), (64, 64), (128, 64), (0, 0), False)
    subprocess.run(command, cwd=tmp_path, check=True, capture_output=True)
    capture, bright = cv2.VideoCapture(str(output)), []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        bright.append(bool(frame.mean() > 128))
    capture.release()
    assert len(bright) == 30 and bright.index(True) in (9, 10, 11) and all(bright[11:])
