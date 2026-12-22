# Author: Banh Vinh (@apacheservices68)
"""12222026 A pixelate area that follows a face: which face is followed, and the keyframes made from its path."""
import cv2
import numpy as np
import pytest

from app.core.process_control import JobCancelled
from app.services import face_follow_service as follow
from app.services import keyframe_service as kf
from app.services.face_follow_worker import FaceFollowWorker

FPS = 25


def face(time, x, y=200.0, size=100.0, angle=0.0):
    return follow.Sample(time, x, y, size, size, angle)


def followed(frames, start_at=(100, 200)):
    """`frames`: a list of face lists, one per frame."""
    follower = follow.FaceFollower(*start_at, 0.0)
    for index, faces in enumerate(frames):
        follower.add(index / FPS, [face(index / FPS, *values) for values in faces])
    return follower.path(len(frames) / FPS)


def test_the_face_nearest_to_the_area_is_followed():
    path = followed([[(600 - i,), (120 + i,)] for i in range(50)])
    assert len(path.runs) == 1 and [s.x for s in path.runs[0]] == [120 + i for i in range(50)]


def test_a_short_loss_does_not_move_the_area_to_another_face():
    frames = [[(120,), (600,)]] * 10 + [[(600,)]] * 3 + [[(130,), (600,)]] * 10
    path = followed(frames)
    assert len(path.runs) == 1 and max(s.x for s in path.runs[0]) == 130


def test_after_a_cut_the_new_place_counts_from_its_first_frame():
    path = followed([[(120,)]] * 10 + [[(500,)]] * 10)
    assert [len(run) for run in path.runs] == [10, 10] and path.runs[1][0].time == pytest.approx(10 / FPS)
    layer = kf.new_pixelate_layer(0, (0, 0, 50, 50))
    follow.apply_to_layer(layer, 0, follow.keyframes_from(path))
    center = [kf.values_at(layer, t)["x"] + kf.values_at(layer, t)["w"] / 2 for t in (9 / FPS, 9.9 / FPS, 10 / FPS)]
    assert center == pytest.approx([120, 120, 500], abs=1)  # it jumps, it does not glide


def test_a_flash_of_a_wrong_face_is_ignored():
    path = followed([[(120,)]] * 10 + [[(500,)]] * (follow.CONFIRM_FRAMES - 1) + [[]] + [[(120,)]] * 5)
    assert len(path.runs) == 1


def test_the_longest_gap_is_reported():
    path = followed([[(120,)]] * 25 + [[]] * 50 + [[(120,)]] * 25)
    assert path.longest_gap == pytest.approx(51 / FPS) and path.gap_at == pytest.approx(24 / FPS)


def test_few_keyframes_describe_the_path_and_the_tilt():
    samples = [face(i / FPS, 100 + 4 * i, angle=0.4 * i) for i in range(100)]
    keys = follow.keyframes_from(follow.Path([samples]))
    assert len(keys) <= 4
    layer = kf.new_pixelate_layer(0, (0, 0, 50, 50))
    layer.interp = kf.INTERP_DISCRETE
    follow.apply_to_layer(layer, 0, keys)
    assert layer.interp == kf.INTERP_LINEAR
    for sample in samples[::10]:
        values, wanted = kf.values_at(layer, sample.time), follow._area(sample.x, 200, 100, 100, sample.angle)
        for name in ("x", "y", "w", "h", "angle"):
            assert values[name] == pytest.approx(wanted[name], abs=4)
    kf.from_data(kf.to_data([layer]))  # plain numbers: it can be saved


def test_the_area_matches_the_face_blur_and_leans_around_the_face():
    upright = follow._area(200, 200, 100, 100, 0)
    assert (upright["x"], upright["y"], upright["w"], upright["h"]) == pytest.approx((132.5, 130, 135, 125))
    turned = follow._area(200, 200, 100, 100, 90)  # the part above the face now points to the right
    assert (turned["x"] + 67.5, turned["y"] + 62.5) == pytest.approx((207.5, 200))


def test_earlier_keyframes_stay_and_a_late_face_is_waited_for():
    layer = kf.new_pixelate_layer(0, (0, 0, 50, 50))
    kf.set_keyframe(layer, 1, {"x": 10})
    kf.set_keyframe(layer, 9, {"x": 900})
    before = kf.values_at(layer, 2)["x"]
    follow.apply_to_layer(layer, 2, [kf.Keyframe(4, follow._area(500, 200, 100, 100, 0))])
    assert kf.values_at(layer, 1)["x"] == 10
    assert kf.values_at(layer, 3.9)["x"] == pytest.approx(before)
    assert kf.values_at(layer, 4)["x"] == pytest.approx(432.5) and layer.keyframes[-1].time == 4


# ---- reading a video ----
class SquareDetector:
    """Finds the white square of the test clip."""

    closed = False

    def detect_boxes(self, frame):
        ys, xs = np.nonzero(frame[:, :, 1] > 128)
        self.last_angles = [10.0] if len(xs) else []
        return [(int(xs.min()), int(ys.min()), int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1)] if len(xs) else []

    def close(self):
        self.closed = True


@pytest.fixture
def clip(tmp_path):
    """Three seconds: a white square goes from x = 20 to the right, 2 px per frame."""
    path = str(tmp_path / "in.avi")
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), FPS, (320, 180))
    for index in range(75):
        frame = np.zeros((180, 320, 3), np.uint8)
        frame[60:100, 20 + 2 * index:60 + 2 * index] = 255
        writer.write(frame)
    writer.release()
    return path


@pytest.fixture
def detector(monkeypatch):
    made = SquareDetector()
    monkeypatch.setattr(follow, "get_face_detector", lambda: made)
    return made


@pytest.mark.parametrize("start", [0.0, 2.0])
def test_the_path_has_the_times_and_the_scale_of_the_video(clip, detector, start):
    percents = []
    path = follow.find_path(clip, start, 2.6, (0, 0), (640, 360), percents.append)
    samples = path.runs[0]
    assert samples[0].time == pytest.approx(start, abs=0.021) and samples[-1].time < 2.6
    for sample in samples:
        assert sample.x == pytest.approx(2 * (40 + 2 * round(sample.time * FPS)), abs=5)
    assert samples[0].w == pytest.approx(80, abs=6) and samples[0].angle == 10
    assert detector.closed and detector.angle_smoothing == 0 and percents == sorted(percents)


def test_no_face_no_model_and_cancel(clip, detector, monkeypatch):
    def stop():
        raise JobCancelled("stop")
    with pytest.raises(JobCancelled):
        follow.find_path(clip, 0, 2, (0, 0), (320, 180), check=stop)
    assert detector.closed
    monkeypatch.setattr(detector, "detect_boxes", lambda frame: setattr(detector, "last_angles", []) or [])
    with pytest.raises(follow.NoFaceFound):
        follow.find_path(clip, 0, 2, (0, 0), (320, 180))
    monkeypatch.setattr(follow, "get_face_detector", lambda: None)
    worker = FaceFollowWorker(clip, "id", 0, 2, (0, 0), (320, 180))
    worker.run()
    assert worker.done and "missing" in worker.error and not worker.keyframes


def test_the_worker_gives_keyframes(clip, detector):
    worker = FaceFollowWorker(clip, "id", 0, 2, (0, 0), (320, 180))
    worker.run()
    assert worker.done and not worker.error and worker.keyframes[0].values["angle"] == pytest.approx(10)
