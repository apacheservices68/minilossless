# Author: Banh Vinh (@apacheservices68)
"""12222026 Makes a pixelate area follow a face: finds the face frame by frame and turns its path into keyframes."""
import math
from dataclasses import dataclass, field

import cv2
import numpy as np

from app.ai.detectors import get_face_detector
from app.core.constants import AI_FACE_FLAGS
from app.core.i18n import _
from app.services import keyframe_service as kf

MAX_FPS = 30.0  # frames looked at per second; more gives no better path
SEEK_MARGIN = 1.0  # seconds; seeking may land late, so it aims earlier and reads on
NEAR = 0.6  # a face whose centre is within this many face sizes of the last one is the same face
NEAR_GROWTH = 0.1  # ... plus this for every frame without the face
CONFIRM_FRAMES = 5  # a face elsewhere takes over after this many frames in a row (a cut, or a jump)
# Sigma of the smoothing of x, y, w, h and the tilt, in frames: the size and the tilt jitter more than the position
SMOOTH_FRAMES = (2.0, 2.0, 6.0, 6.0, 4.0)
# How far the keyframes may stray from the path
POSITION_TOLERANCE = 0.02  # of the face size
SIZE_TOLERANCE = 0.03
ANGLE_TOLERANCE = 1.5  # degrees


class NoFaceFound(Exception):
    pass


@dataclass
class Sample:
    time: float
    x: float  # centre of the face
    y: float
    w: float
    h: float
    angle: float


@dataclass
class Path:
    runs: list = field(default_factory=list)  # lists of Sample; the face moves within a run and jumps between runs
    longest_gap: float = 0.0  # seconds without the face
    gap_at: float = 0.0


def _distance(sample: Sample, x: float, y: float) -> float:
    return math.hypot(sample.x - x, sample.y - y)


class FaceFollower:
    """Picks, frame by frame, the face that is being followed out of all the faces found."""

    def __init__(self, x: float, y: float, start: float):
        self.start_at = (x, y)  # the middle of the area: the face nearest to it is the one to follow
        self.start = start
        self.runs = []
        self._pending = []  # a face seen elsewhere, not trusted yet
        self._missed = 0
        self._pending_missed = 0

    def add(self, time: float, faces: list) -> None:
        """`faces`: a Sample per face of the frame at `time`."""
        last = self.runs[-1][-1] if self.runs else None
        if last is not None:
            reach = (NEAR + NEAR_GROWTH * self._missed) * max(last.w, last.h)
            near = min(faces, key=lambda face: _distance(face, last.x, last.y), default=None)
            # The reach stops growing: far away it must prove itself like any other face
            if near is not None and _distance(near, last.x, last.y) <= min(reach, 1.5 * max(last.w, last.h)):
                self.runs[-1].append(near)
                self._missed, self._pending = 0, []
                return
        self._missed += 1
        self._add_pending(faces, (last.x, last.y) if last is not None else self.start_at)

    def _add_pending(self, faces, towards):
        if self._pending:
            previous = self._pending[-1]
            follow = min(faces, key=lambda face: _distance(face, previous.x, previous.y), default=None)
            if follow is None or _distance(follow, previous.x, previous.y) > NEAR * max(previous.w, previous.h):
                self._pending = []
            else:
                self._pending.append(follow)
        if not self._pending and faces:
            self._pending = [min(faces, key=lambda face: _distance(face, *towards))]
        if len(self._pending) >= CONFIRM_FRAMES:
            self.runs.append(self._pending)  # from its first frame, so nothing after a cut stays uncovered
            self._pending, self._missed = [], 0

    def path(self, end: float) -> Path:
        result = Path(self.runs)
        times = [self.start] + [sample.time for run in self.runs for sample in run] + [end]
        for before, after in zip(times, times[1:]):
            if after - before > result.longest_gap:
                result.longest_gap, result.gap_at = after - before, before
        return result


def _faces_of(detector, frame, time, scale_x, scale_y) -> list:
    boxes = detector.detect_boxes(frame)
    return [Sample(time, (x + w / 2) * scale_x, (y + h / 2) * scale_y, w * scale_x, h * scale_y, angle)
            for (x, y, w, h), angle in zip(boxes, detector.last_angles)]


def _open_at(video_path: str, start: float):
    """The capture and its first frame at or before `start` (or the first frame of the video)."""
    capture = cv2.VideoCapture(video_path)
    if not capture.isOpened():
        raise ValueError(_("Cannot open input video: {input_video_path}").format(input_video_path=video_path))
    if start > SEEK_MARGIN:
        capture.set(cv2.CAP_PROP_POS_MSEC, (start - SEEK_MARGIN) * 1000)
        if not capture.grab() or capture.get(cv2.CAP_PROP_POS_MSEC) / 1000 > start:
            capture.release()
            capture = cv2.VideoCapture(video_path)  # the seek went past it: read from the beginning
            capture.grab()
    else:
        capture.grab()
    return capture


def scan_faces(video_path: str, start: float, end: float, frame_size: tuple,
               on_progress=lambda percent: None, check=lambda: None, tilt: bool = True, max_fps: float = MAX_FPS):
    """
    12222026 Yields (time, faces) for the frames from `start` to `end` (seconds), the faces in the coordinates of
    `frame_size`. Without `tilt` the angle of the heads is not measured, which takes less than half the time.
    """
    detector = get_face_detector()
    if detector is None:
        raise FileNotFoundError(_("The face detection model is missing."))
    detector.angle_smoothing = 0.0  # it would trail behind the head; the whole path is smoothed afterwards
    capture = None
    meter = getattr(detector, "face_meter", None)
    try:
        if not tilt and meter is not None:
            detector.face_meter = None
        capture = _open_at(video_path, start)
        fps = capture.get(cv2.CAP_PROP_FPS)
        half_frame = 0.5 / fps if fps and fps > 0 else 0.02
        next_time, grabbed = start - half_frame, True
        while grabbed:
            check()
            time = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if time >= end:
                break
            if time >= next_time:
                ok, frame = capture.retrieve()
                if ok:
                    height, width = frame.shape[:2]
                    yield time, _faces_of(detector, frame, time, frame_size[0] / width, frame_size[1] / height)
                    next_time = max(next_time + 1 / max_fps, time + half_frame)
                on_progress(max(0, min(99, int((time - start) * 100 / max(0.001, end - start)))))
            grabbed = capture.grab()
    finally:
        if capture is not None:
            capture.release()
        if not tilt and meter is not None:
            detector.face_meter = meter  # close() releases it too
        detector.close()


def find_path(video_path: str, start: float, end: float, center: tuple, frame_size: tuple,
              on_progress=lambda percent: None, check=lambda: None) -> Path:
    """
    Follow the face nearest to `center` from `start` to `end` (seconds). `center` and the result are in the
    coordinates of `frame_size` (width, height). `check` may raise to stop.
    """
    follower = FaceFollower(center[0], center[1], start)
    for time, faces in scan_faces(video_path, start, end, frame_size, on_progress, check):
        follower.add(time, faces)
    if not follower.runs:
        raise NoFaceFound(_("No face was found from the playhead on."))
    return follower.path(end)


# ---- the path as keyframes ----
def _smooth(column: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian smoothing that looks both ways, so the area does not trail behind the face."""
    radius = min(int(math.ceil(sigma * 3)), len(column) - 1)
    if radius < 1:
        return column
    kernel = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    kernel /= kernel.sum()
    # Mirrored through the end points, so the first and last value stay and a steady move is not slowed there
    before = 2 * column[0] - column[radius:0:-1]
    after = 2 * column[-1] - column[-2:-radius - 2:-1]
    return np.convolve(np.concatenate([before, column, after]), kernel, mode="valid")


def _area(x, y, w, h, angle) -> dict:
    """The area for a face: as large as the face blur makes it, leaning with the head around the middle of the face."""
    area_w, area_h = w * AI_FACE_FLAGS.FACE_WIDTH_ADJUST, h * AI_FACE_FLAGS.FACE_HEIGHT_ADJUST
    dx = area_w / 2 - w * (0.5 + AI_FACE_FLAGS.FACE_SHIFT_LEFT)
    dy = area_h / 2 - h * (0.5 + AI_FACE_FLAGS.FACE_SHIFT_UP)
    theta = math.radians(angle)
    center_x = x + dx * math.cos(theta) - dy * math.sin(theta)
    center_y = y + dx * math.sin(theta) + dy * math.cos(theta)
    return {"x": center_x - area_w / 2, "y": center_y - area_h / 2,
            "w": max(kf.MIN_BOX, area_w), "h": max(kf.MIN_BOX, area_h), "angle": angle}


def _needed(times: np.ndarray, columns: np.ndarray) -> list:
    """Indexes to keep so that straight lines between them stay within 1 of every column (Douglas-Peucker)."""
    keep, stack = {0, len(times) - 1}, [(0, len(times) - 1)]
    while stack:
        first, last = stack.pop()
        if last - first < 2:
            continue
        amount = ((times[first + 1:last] - times[first]) / (times[last] - times[first]))[:, None]
        line = columns[first] + (columns[last] - columns[first]) * amount
        errors = np.abs(columns[first + 1:last] - line).max(axis=1)
        worst = int(errors.argmax())
        if errors[worst] > 1.0:
            middle = first + 1 + worst
            keep.add(middle)
            stack += [(first, middle), (middle, last)]
    return sorted(keep)


def keyframes_from(path: Path) -> list:
    """As few keyframes as describe the path. Between two runs the area waits where it was, then jumps."""
    result = []
    for run in path.runs:
        times = np.array([sample.time for sample in run])
        raw = np.array([(s.x, s.y, s.w, s.h, s.angle) for s in run], dtype=float)
        smooth = np.column_stack([_smooth(raw[:, i], sigma) for i, sigma in enumerate(SMOOTH_FRAMES)])
        size = float(np.median(raw[:, 2:4]))
        limits = np.array([POSITION_TOLERANCE * size] * 2 + [SIZE_TOLERANCE * size] * 2 + [ANGLE_TOLERANCE])
        if result:
            step = min(0.001, (times[0] - result[-1].time) / 2)
            result.append(kf.Keyframe(float(times[0] - step), dict(result[-1].values)))
        result += [kf.Keyframe(float(times[i]), _area(*(float(v) for v in smooth[i])))
                   for i in _needed(times, smooth / limits)]
    return result


def apply_to_layer(layer: kf.Layer, start: float, keyframes: list) -> None:
    """Put the keyframes on the layer in place of the ones it had from `start` on; the earlier ones stay."""
    earlier = [key for key in layer.keyframes if key.time < start - kf.SAME_TIME]
    if earlier and keyframes[0].time > start + kf.SAME_TIME:
        # The face shows up later: until then the area waits where it is
        waiting = kf.values_at(layer, start)
        earlier += [kf.Keyframe(start, waiting), kf.Keyframe(keyframes[0].time - 0.001, dict(waiting))]
    layer.keyframes = earlier + keyframes
    layer.interp = kf.INTERP_LINEAR  # the keyframes are made for straight lines between them
