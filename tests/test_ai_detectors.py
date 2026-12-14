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
    mocker.patch("os.path.exists", return_value=True)
    opened = mocker.patch("app.ai.detectors.open", mock_open(read_data=b"model"), create=True)
    
    # Mock python BaseOptions and vision.FaceDetector.create_from_options
    mock_base_options_cls = mocker.patch("app.ai.detectors.python.BaseOptions")
    mock_face_detector_options_cls = mocker.patch("app.ai.detectors.vision.FaceDetectorOptions")
    mock_create_from_options = mocker.patch("app.ai.detectors.vision.FaceDetector.create_from_options")
    
    detector = get_face_detector()
    
    # Assert that BaseOptions was initialized with the correct model path and CPU delegate
    mock_base_options_cls.assert_called_once()
    kwargs = mock_base_options_cls.call_args[1]
    opened.assert_any_call(FACE_MODEL_PATH, "rb")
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

def test_combined_detector_weak_box_kept_when_tracked(mocker):
    from app.ai.detectors import CombinedFaceDetector
    scored = mocker.patch("app.ai.detectors._blaze_scored", return_value=[((100, 100, 120, 120), 0.9)])
    det = CombinedFaceDetector(MagicMock(), None)
    frame = np.zeros((1000, 800, 3), np.uint8)
    assert det.detect_boxes(frame) == [(100, 100, 120, 120)]
    scored.return_value = [((104, 102, 120, 120), 0.5)]
    assert det.detect_boxes(frame) == [(104, 102, 120, 120)]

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
