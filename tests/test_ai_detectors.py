# Author: Banh Vinh (@apacheservices68)
import os
import numpy as np
import pytest
from unittest.mock import patch, MagicMock, mock_open
from app.ai.detectors import (
    get_face_detector,
    get_selfie_segmenter,
    prepare_ai_input_frame,
)
from app.core.constants import FACE_MODEL_PATH, SELFIE_MODEL_PATH, AI_IMAGE_SIZE

def test_get_face_detector_not_exist(mocker):
    """
    Test get_face_detector when the model file does not exist.
    """
    mocker.patch("os.path.exists", return_value=False)
    assert get_face_detector() is None

def test_get_face_detector_exists_cpu_delegate(mocker):
    """
    Test get_face_detector when the model file exists, verifying it uses CPU delegate.
    """
    mocker.patch("app.ai.detectors._onnx_face_detector", return_value=None)  # 12232026 the way without ONNX
    mocker.patch("os.path.exists", return_value=True)
    opened = mocker.patch("app.ai.detectors.open", mock_open(read_data=b"model"), create=True)
    
    # Mock python BaseOptions and vision.FaceDetector.create_from_options
    mock_base_options_cls = mocker.patch("app.ai.detectors.python.BaseOptions")
    mock_face_detector_options_cls = mocker.patch("app.ai.detectors.vision.FaceDetectorOptions")
    mock_create_from_options = mocker.patch("app.ai.detectors.vision.FaceDetector.create_from_options")
    
    mocker.patch("app.ai.detectors.vision.FaceLandmarkerOptions")
    landmarker = mocker.patch("app.ai.detectors.vision.FaceLandmarker.create_from_options")
    detector = get_face_detector()
    
    # Assert that BaseOptions was initialized with the correct model path and CPU delegate
    # 12222026 Twice: the face detector and the face landmarker
    assert mock_base_options_cls.call_count == 2 and landmarker.called
    kwargs = mock_base_options_cls.call_args_list[0][1]
    opened.assert_any_call(FACE_MODEL_PATH, "rb")
    assert all(call[1] == kwargs for call in mock_base_options_cls.call_args_list)
    assert kwargs["model_asset_buffer"] == b"model"
    
    # Check that delegate is CPU
    from mediapipe.tasks.python import BaseOptions
    assert kwargs["delegate"] == BaseOptions.Delegate.CPU
    
    mock_face_detector_options_cls.assert_called_once()
    mock_create_from_options.assert_called_once()

def test_get_selfie_segmenter_not_exist(mocker):
    """
    Test get_selfie_segmenter when the model file does not exist.
    """
    mocker.patch("os.path.exists", return_value=False)
    assert get_selfie_segmenter() is None

def test_get_selfie_segmenter_exists_cpu_delegate(mocker):
    """
    Test get_selfie_segmenter when the model file exists, verifying CPU delegate.
    """
    mocker.patch("os.path.exists", return_value=True)
    opened = mocker.patch("app.ai.detectors.open", mock_open(read_data=b"model"), create=True)
    
    # Mock base options, options, and create_from_options
    mock_base_options_cls = mocker.patch("app.ai.detectors.python.BaseOptions")
    mock_segmenter_options_cls = mocker.patch("app.ai.detectors.vision.ImageSegmenterOptions")
    mock_create_from_options = mocker.patch("app.ai.detectors.vision.ImageSegmenter.create_from_options")
    
    segmenter = get_selfie_segmenter()
    
    # Assert BaseOptions configuration
    mock_base_options_cls.assert_called_once()
    kwargs = mock_base_options_cls.call_args[1]
    opened.assert_called_once_with(SELFIE_MODEL_PATH, "rb")
    assert kwargs["model_asset_buffer"] == b"model"
    
    from mediapipe.tasks.python import BaseOptions
    assert kwargs["delegate"] == BaseOptions.Delegate.CPU
    
    mock_segmenter_options_cls.assert_called_once()
    mock_create_from_options.assert_called_once()

def test_prepare_ai_input_frame():
    """
    Test resize BGR frame to 320x320, convert to RGB, and return mp.Image with proper scale factors.
    """
    # Create a dummy high-resolution frame (1080x1920x3)
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    # Fill with a specific value so we can verify RGB conversion mock or actual call
    frame[:, :, 0] = 255  # Pure Blue in BGR
    
    mp_image, sx, sy = prepare_ai_input_frame(frame)
    
    # Scale factors: 1920 / 320 = 6.0, 1080 / 320 = 3.375
    assert sx == 1920 / float(AI_IMAGE_SIZE)
    assert sy == 1080 / float(AI_IMAGE_SIZE)
    
    # Verify the output image dimensions are AI_IMAGE_SIZE (320)
    assert mp_image.width == AI_IMAGE_SIZE
    assert mp_image.height == AI_IMAGE_SIZE
    
    # Verify that the color channels got swapped from BGR (255, 0, 0) to RGB (0, 0, 255)
    pixel = mp_image.numpy_view()[0, 0]
    assert pixel[0] == 0    # Red
    assert pixel[1] == 0    # Green
    assert pixel[2] == 255  # Blue

def test_prepare_face_input_frame_keeps_aspect_ratio():
    # 14122026 Portrait 1080x1920 must be scaled uniformly and padded, not squashed
    from app.ai.detectors import prepare_face_input_frame
    from app.core.constants import AI_FACE_DETECT_SIZE
    frame = np.full((1920, 1080, 3), 255, dtype=np.uint8)
    mp_image, scale = prepare_face_input_frame(frame)
    assert scale == pytest.approx(AI_FACE_DETECT_SIZE / 1920)
    data = mp_image.numpy_view()
    assert data.shape[:2] == (AI_FACE_DETECT_SIZE, AI_FACE_DETECT_SIZE)
    assert data[0, 0, 0] == 255 and data[0, -1, 0] == 0  # padding on the right

def test_detect_faces_maps_back_to_original_pixels():
    from app.ai.detectors import detect_faces
    box = MagicMock(origin_x=64, origin_y=32, width=32, height=64)
    detector = MagicMock()
    detector.detect.return_value = MagicMock(detections=[MagicMock(bounding_box=box)])
    frame = np.zeros((1280, 640, 3), dtype=np.uint8)  # scale = 0.5
    assert detect_faces(detector, frame) == [(128, 64, 64, 128)]

def test_pipeline_holds_last_face_when_detection_drops(mocker):
    from app.ai.pipeline import AIPipeline
    from app.core.constants import AI_FACE_HOLD_FRAMES
    results = [[(100, 100, 50, 50)]] * 2 + [[]] * (AI_FACE_HOLD_FRAMES + 1)
    mocker.patch("app.ai.pipeline.detect_faces", side_effect=results)
    pipe = AIPipeline(detector=object())
    frame = np.full((400, 400, 3), 200, dtype=np.uint8)
    frame[::2] = 50  # stripes so that a blur changes the pixels
    changed = []
    for _ in results:
        out = pipe.process_frame(frame, True, 0.0, "Square", "", "blackout", 10, False, 0)
        changed.append(not np.array_equal(out, frame))
    assert changed[:AI_FACE_HOLD_FRAMES + 2] == [True] * (AI_FACE_HOLD_FRAMES + 2)
    assert changed[-1] is False

def test_combined_detector_merges_and_dedupes(mocker):
    # 14122026 YuNet box overlapping a BlazeFace box is dropped, a separate one is kept
    from app.ai.detectors import CombinedFaceDetector
    mocker.patch("app.ai.detectors._blaze_scored", return_value=[((100, 100, 120, 120), 0.9)])
    yunet = MagicMock()
    yunet.detect.return_value = (1, np.array([[45, 45, 50, 50, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.9],
                                              [300, 400, 40, 40, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.9]], dtype=np.float32))
    boxes = CombinedFaceDetector(MagicMock(), yunet).detect_boxes(np.zeros((1000, 800, 3), np.uint8))
    assert len(boxes) == 2 and boxes[0] == (100, 100, 120, 120)
    assert boxes[1][0] > 500  # second box mapped back from the 0.5x input

def test_combined_detector_weak_box_needs_confirmation(mocker):
    # 14122026 A weak lone box (e.g. hips taken for a face) is dropped, kept once it repeats in the next frame
    from app.ai.detectors import CombinedFaceDetector
    mocker.patch("app.ai.detectors._blaze_scored", return_value=[((100, 100, 120, 120), 0.59)])
    det = CombinedFaceDetector(MagicMock(), None)
    frame = np.zeros((1000, 800, 3), np.uint8)
    assert det.detect_boxes(frame) == []
    assert det.detect_boxes(frame) == []  # a lone weak box never confirms itself

def _combined(mocker, blaze, yunet_rows=None):
    """14122026 A CombinedFaceDetector fed by hand: blaze is a list of (box, score); yunet rows are x, y, w, h, score."""
    from app.ai.detectors import CombinedFaceDetector
    scored = mocker.patch("app.ai.detectors._blaze_scored", return_value=blaze)
    yunet = None
    if yunet_rows is not None:
        yunet = MagicMock()
        yunet.detect.return_value = (1, _yunet_array(yunet_rows))
    return CombinedFaceDetector(MagicMock(), yunet), scored, yunet

def _yunet_array(rows):
    if not rows:
        return None
    # 12222026 A row is (x, y, w, h, score), or the same plus eyes and mouth corners: right x, y and left x, y of each
    def landmarks(r):
        return (*r[5:9], 0, 0, *r[9:13]) if len(r) == 13 else (0,) * 10
    return np.array([[*r[:4], *landmarks(r), r[4]] for r in rows], dtype=np.float32)

FRAME = np.zeros((1000, 800, 3), np.uint8)

def test_combined_detector_weak_box_kept_when_tracked(mocker):
    # 14122026 A face that was solid in several frames keeps its box when the score drops (head turned or bowed)
    det, scored, _ = _combined(mocker, [((100, 100, 120, 120), 0.9)])
    for _frame in range(3):
        assert det.detect_boxes(FRAME) == [(100, 100, 120, 120)]
    scored.return_value = [((104, 102, 120, 120), 0.5)]
    assert det.detect_boxes(FRAME) == [(104, 102, 120, 120)]

def test_combined_detector_new_face_is_not_trusted_after_one_frame(mocker):
    det, scored, _ = _combined(mocker, [((100, 100, 120, 120), 0.9)])
    assert det.detect_boxes(FRAME) == [(100, 100, 120, 120)]
    scored.return_value = [((104, 102, 120, 120), 0.5)]
    assert det.detect_boxes(FRAME) == []

def test_combined_detector_weak_track_runs_out_of_trust(mocker):
    # 14122026 Weak frames cost trust, so a box that is never confirmed again cannot live forever
    from app.core.constants import AI_TRACK_MAX_TRUST, AI_TRACK_WEAK_COST
    det, scored, _ = _combined(mocker, [((100, 100, 120, 120), 0.9)])
    for _frame in range(int(AI_TRACK_MAX_TRUST) + 2):
        det.detect_boxes(FRAME)
    scored.return_value = [((100, 100, 120, 120), 0.5)]
    frames_kept = sum(1 for _frame in range(int(AI_TRACK_MAX_TRUST / AI_TRACK_WEAK_COST) + 20) if det.detect_boxes(FRAME))
    assert 0 < frames_kept < AI_TRACK_MAX_TRUST / AI_TRACK_WEAK_COST + 20

def test_combined_detector_two_weak_scores_that_add_up_to_little_are_dropped(mocker):
    # 14122026 A chest taken for a face by both models: 0.35 + 0.55 is not enough
    det, _, _ = _combined(mocker, [((100, 400, 300, 300), 0.35)], [(60, 200, 150, 190, 0.55)])
    assert det.detect_boxes(FRAME) == [] and det.detect_boxes(FRAME) == []

def test_combined_detector_two_middling_scores_count_when_alone(mocker):
    # 14122026 A real face with a cap: both models are unsure (0.5 + 0.55), and nothing else is in the frame
    det, _, _ = _combined(mocker, [((100, 400, 300, 300), 0.5)], [(60, 200, 150, 190, 0.55)])
    assert det.detect_boxes(FRAME) == [(100, 400, 300, 300)]

def test_combined_detector_fair_box_ignored_next_to_a_strong_one(mocker):
    # 14122026 A second "face" (a chest, 0.63) beside a sure face (0.9) is not blurred
    det, _, _ = _combined(mocker, [((100, 100, 200, 200), 0.9), ((100, 400, 220, 220), 0.63)])
    assert det.detect_boxes(FRAME) == [(100, 100, 200, 200)]

def test_combined_detector_fair_box_kept_when_alone(mocker):
    det, _, _ = _combined(mocker, [((100, 400, 220, 220), 0.63)])
    assert det.detect_boxes(FRAME) == [(100, 400, 220, 220)]

def test_combined_detector_yunet_alone_needs_a_high_score(mocker):
    # 14122026 A flower pattern scores 0.7 to 0.8 on YuNet: only 0.85 and more is trusted without BlazeFace
    det, _, yunet = _combined(mocker, [], [(200, 200, 100, 100, 0.78)])
    assert det.detect_boxes(FRAME) == []
    yunet.detect.return_value = (1, _yunet_array([(200, 200, 100, 100, 0.9)]))
    assert len(det.detect_boxes(FRAME)) == 1

def test_combined_detector_drops_small_low_score_box(mocker):
    # 14122026 A tiny box with a middling score (bedsheet pattern) is dropped even when it repeats
    from app.ai.detectors import CombinedFaceDetector
    mocker.patch("app.ai.detectors._blaze_scored", return_value=[((100, 100, 30, 30), 0.6)])
    det = CombinedFaceDetector(MagicMock(), None)
    frame = np.zeros((1000, 800, 3), np.uint8)
    assert det.detect_boxes(frame) == [] and det.detect_boxes(frame) == []

def test_pipeline_does_not_hold_single_frame_hit(mocker):
    from app.ai.pipeline import AIPipeline
    mocker.patch("app.ai.pipeline.detect_faces", side_effect=[[(100, 100, 50, 50)], [], []])
    pipe = AIPipeline(detector=object())
    frame = np.full((400, 400, 3), 200, dtype=np.uint8)
    frame[::2] = 50
    changed = [not np.array_equal(pipe.process_frame(frame, True, 0.0, "Square", "", "blackout", 10, False, 0), frame) for _ in range(3)]
    assert changed == [True, False, False]

def test_track_boxes_follows_image_shift():
    # 14122026 A textured image moved 16 px right moves the box about 16 px right
    from app.ai.pipeline import _track_boxes
    rng = np.random.default_rng(0)
    base = cv2_blur(rng.integers(0, 255, (200, 300), dtype=np.uint8))
    shifted = np.roll(base, 4, axis=1)  # 4 px at 1/4 scale = 16 px
    moved = _track_boxes(base, shifted, [(120, 80, 160, 160)])
    assert moved is not None and abs(moved[0][0] - 136) <= 4

def test_track_boxes_none_without_features():
    from app.ai.pipeline import _track_boxes
    flat = np.zeros((200, 300), np.uint8)
    assert _track_boxes(flat, flat, [(120, 80, 160, 160)]) is None

def cv2_blur(img):
    import cv2
    return cv2.GaussianBlur(img, (5, 5), 0)


# ---- 21122026 Tilted heads: the blur shape turns with the head ----
def test_roll_degrees_from_the_eyes_and_the_mouth():
    from app.ai.detectors import roll_degrees
    assert roll_degrees((100, 100), (200, 100), (150, 200), 150) == pytest.approx(0.0)
    assert roll_degrees((100, 100), (170, 170), (65, 205), 150) == pytest.approx(45.0, abs=0.1)  # clockwise on screen
    # 12222026 A profile: the eyes fall together but the face still leans
    assert roll_degrees((100, 100), (104, 100), (52, 150), 150) == pytest.approx(45.0, abs=0.1)
    # a face turned to the side: the eye line is slanted, the face is upright
    assert roll_degrees((100, 100), (150, 110), (125, 190), 150) == pytest.approx(0.0, abs=0.1)
    assert roll_degrees((100, 100), (200, 100), (150, 105), 150) is None  # mouth on the eyes: no telling
    assert roll_degrees((100, 100), (100, 200), (10, 150), 150) is None  # implausible (90 degrees)


# rows of (box, score, eyes, mouth corners) in the 0.5x input
TILTED_45 = (100, 100, 100, 100, 0.95, 100, 100, 150, 150, 65, 135, 115, 185)
UPRIGHT = (100, 100, 100, 100, 0.95, 110, 120, 160, 120, 115, 170, 155, 170)
NO_TILT = (100, 100, 100, 100, 0.95)  # all landmarks on one point


def test_yunet_landmarks_give_the_tilt(mocker):
    det, _, _ = _combined(mocker, [], [TILTED_45])
    boxes = det.detect_boxes(np.zeros((1000, 800, 3), np.uint8))
    assert len(boxes) == 1
    assert det.last_angles[0] == pytest.approx(45.0, abs=0.5)


def test_the_tilt_is_smoothed_along_a_track(mocker):
    det, _, yunet = _combined(mocker, [], [TILTED_45])
    frame = np.zeros((1000, 800, 3), np.uint8)
    det.detect_boxes(frame)
    yunet.detect.return_value = (1, _yunet_array([UPRIGHT]))
    det.detect_boxes(frame)
    assert 15 < det.last_angles[0] < 35  # between 45 and 0, not a jump


def test_a_face_keeps_its_tilt_while_the_landmarks_do_not_tell(mocker):
    det, _, yunet = _combined(mocker, [], [NO_TILT])
    frame = np.zeros((1000, 800, 3), np.uint8)
    det.detect_boxes(frame)
    assert det.last_angles == [0.0]
    yunet.detect.return_value = (1, _yunet_array([TILTED_45]))
    det.detect_boxes(frame)
    assert det.last_angles[0] == pytest.approx(45.0, abs=0.5)  # the first measured tilt counts in full
    yunet.detect.return_value = (1, _yunet_array([NO_TILT]))
    det.detect_boxes(frame)
    assert det.last_angles[0] == pytest.approx(45.0, abs=0.5)


def test_tilted_shape_mask_turns_with_the_head():
    from app.ai.pipeline import tilted_shape_mask
    mask, (x0, y0, x1, y1) = tilted_shape_mask("Square", (100, 100, 100, 100), (150, 150), 45.0, (400, 400))
    # a square turned 45 degrees is a diamond: its tip is covered, the corner of the upright square is not
    assert mask[150 - y0, 150 - x0] == 255
    assert mask[100 - y0 + 1, 100 - x0 + 1] == 0
    assert mask[150 - y0, 80 - x0 + 1] > 0  # the left tip sticks out of the upright square (x < 100)


def _striped(size=400):
    frame = np.full((size, size, 3), 200, dtype=np.uint8)
    frame[::2] = 50
    return frame


def test_pipeline_blurs_a_tilted_face_with_a_turned_shape(mocker):
    from app.ai.pipeline import AIPipeline
    detector = MagicMock()
    detector.last_angles = [45.0]
    mocker.patch("app.ai.pipeline.detect_faces", return_value=[(150, 150, 100, 100)])
    pipe = AIPipeline(detector=detector)
    frame = _striped()
    out = pipe.process_frame(frame, True, 0.0, "Square", "", "blackout", 10, False, 0)
    out = pipe.process_frame(frame, True, 0.0, "Square", "", "blackout", 10, False, 0)
    # the upright box would start at x = 150 - 0.175*100; its top-left corner is outside the turned square
    assert np.array_equal(out[133, 133], frame[133, 133])
    assert out[200, 200].sum() == 0  # the centre is blacked out


def test_pipeline_keeps_the_upright_shape_without_tilt(mocker):
    from app.ai.pipeline import AIPipeline
    detector = MagicMock()
    detector.last_angles = [0.0]
    mocker.patch("app.ai.pipeline.detect_faces", return_value=[(150, 150, 100, 100)])
    pipe = AIPipeline(detector=detector)
    frame = _striped()
    for _ in range(2):
        out = pipe.process_frame(frame, True, 0.0, "Square", "", "blackout", 10, False, 0)
    assert out[133 + 2, 133 + 2].sum() == 0  # corner of the upright square is covered


@pytest.mark.parametrize("box", [(150, 150, 100, 100), (0, 0, 100, 100)])
def test_the_shape_turns_by_the_measured_tilt_around_the_face(mocker, box):
    # 12222026 Also at the edge of the frame, where the shape sticks out
    from app.ai import pipeline
    seen = []
    real = pipeline.tilted_shape_mask
    mocker.patch("app.ai.pipeline.tilted_shape_mask", side_effect=lambda *a: seen.append(a) or real(*a))
    detector = MagicMock()
    detector.last_angles = [30.0]
    mocker.patch("app.ai.pipeline.detect_faces", return_value=[box])
    pipe = pipeline.AIPipeline(detector=detector)
    for _ in range(2):
        pipe.process_frame(_striped(), True, 0.0, "Square", "", "blackout", 10, False, 0)
    _shape, rect, pivot, angle, _size = seen[-1]
    assert angle == 30.0 and pivot == (box[0] + 50, box[1] + 50)
    assert rect == (box[0] - 17, box[1] - 20, 135, 125)


# ---- 12222026 The tilt and the ears, from the points of the face landmarker ----
class MeshFace:
    """Stands in for the landmarker: a flat face that leans by `tilt` and looks to the side by `yaw` degrees."""

    def __init__(self, tilt, yaw=0.0, blind_below=None):
        self.tilt, self.yaw, self.blind_below, self.turned, self.closed = tilt, yaw, blind_below, 0.0, False

    def detect(self, _picture):
        import math
        from types import SimpleNamespace
        from app.ai.detectors import FaceMeter
        if self.blind_below is not None and self.turned < self.blind_below:
            return SimpleNamespace(face_landmarks=[])
        face = np.zeros((478, 3))
        for index, x, y in ((33, -20, -15), (263, 20, -15), (61, -12, 20), (291, 12, 20), (10, 0, -50), (152, 0, 50),
                            (234, -35, 0), (454, 35, 0)):
            face[index] = x, y, 0
        yaw, lean = math.radians(self.yaw), math.radians(self.tilt - self.turned)
        x, y, z = face[:, 0] * math.cos(yaw), face[:, 1], face[:, 0] * math.sin(yaw)
        x, y = x * math.cos(lean) - y * math.sin(lean), x * math.sin(lean) + y * math.cos(lean)
        side = FaceMeter.SIDE
        points = [SimpleNamespace(x=0.5 + a / side, y=0.5 + b / side, z=c / side) for a, b, c in zip(x, y, z)]
        return SimpleNamespace(face_landmarks=[points])

    def close(self):
        self.closed = True


def _meter(mocker, face):
    import cv2
    from app.ai.detectors import FaceMeter
    real = cv2.getRotationMatrix2D

    def turn(center, angle, scale):
        face.turned = angle
        return real(center, angle, scale)
    mocker.patch("app.ai.detectors.cv2.getRotationMatrix2D", side_effect=turn)
    return FaceMeter(face)


@pytest.mark.parametrize("tilt,near", [(-45.0, 0.0), (0.0, 20.0), (30.0, 30.0), (100.0, 60.0)])
def test_the_face_meter_reads_the_tilt_however_the_picture_is_turned(mocker, tilt, near):
    found, left, right = _meter(mocker, MeshFace(tilt)).measure(FRAME, (300, 300, 120, 120), near)
    assert found == pytest.approx(tilt, abs=0.1)
    assert -left == pytest.approx(right, abs=1)  # it looks straight ahead: both ears are as far


def test_the_face_meter_reaches_for_the_ear_that_shows(mocker):
    _tilt, left, right = _meter(mocker, MeshFace(20, yaw=40)).measure(FRAME, (300, 300, 120, 120))
    _tilt, other_left, other_right = _meter(mocker, MeshFace(20, yaw=-40)).measure(FRAME, (300, 300, 120, 120))
    assert abs(abs(left) - right) > 20
    assert (-left, right) == pytest.approx((other_right, -other_left), abs=1)


def test_the_face_meter_turns_the_picture_when_it_sees_no_face(mocker):
    face = MeshFace(70, blind_below=40)
    assert _meter(mocker, face).measure(FRAME, (300, 300, 120, 120), 0.0)[0] == pytest.approx(70, abs=0.1)
    assert _meter(mocker, MeshFace(0, blind_below=999)).measure(FRAME, (300, 300, 120, 120)) is None


def test_the_detector_uses_the_measured_tilt_and_covers_the_ear(mocker):
    det, _, _ = _combined(mocker, [], [TILTED_45])
    plain = det.detect_boxes(FRAME)[0]
    det, _, _ = _combined(mocker, [], [TILTED_45])
    meter = det.face_meter = MagicMock()
    meter.measure.side_effect = [(90.0, -0.5 * plain[2], 1.0 * plain[2]), None]
    x, y, w, h = det.detect_boxes(FRAME)[0]
    assert meter.measure.call_args[0][2] == pytest.approx(45, abs=0.5)  # searched from the rough tilt
    assert det.last_angles == [90.0]
    # wider on the right of the face, which points down in the picture
    assert w == pytest.approx(plain[2] * (0.675 + 1.0) / 1.35, abs=1) and h == plain[3]
    assert x + w / 2 == pytest.approx(plain[0] + plain[2] / 2, abs=1)
    assert y + h / 2 == pytest.approx(plain[1] + plain[3] / 2 + plain[2] * (1.0 - 0.675) / 2, abs=1)
    assert det.detect_boxes(FRAME)[0] == (x, y, w, h)  # not measured in this frame: tilt and reach stay
    assert meter.measure.call_args[0][2] == 90.0 and det.last_angles == [90.0]
    det.close()
    assert meter.close.called
