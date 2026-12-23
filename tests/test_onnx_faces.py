# Author: Banh Vinh (@apacheservices68)
"""The face models on onnxruntime give what MediaPipe and OpenCV give. Noise with a very low threshold stands in for faces."""
import cv2
import mediapipe as mp
import numpy as np
import pytest
from mediapipe.tasks.python import vision

from app.ai import detectors, onnx_faces
from app.core.constants import FACE_LANDMARKER_PATH, FACE_MODEL_PATH, YUNET_MODEL_PATH


def _noise(width, height, seed=1):
    small = np.random.default_rng(seed).integers(0, 255, (height // 16 + 1, width // 16 + 1, 3), dtype=np.uint8)
    return cv2.resize(small, (width, height), interpolation=cv2.INTER_CUBIC)


def _image(picture):
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=picture)


def test_the_onnx_models_are_the_ones_used():
    detector = detectors.get_face_detector()
    assert isinstance(detector.blaze, onnx_faces.OnnxFaceDetector)
    assert isinstance(detector.yunet, onnx_faces.OnnxYuNet)
    assert isinstance(detector.face_meter.landmarker, onnx_faces.OnnxFaceLandmarker)
    assert detector.detect_boxes(np.zeros((240, 320, 3), np.uint8)) == []
    detector.close()


@pytest.mark.parametrize("load", [lambda *a: None, lambda *a: 1 / 0])
def test_without_them_the_old_way_is_used(monkeypatch, load):
    monkeypatch.setattr(onnx_faces, "load", load)
    detector = detectors.get_face_detector()
    assert isinstance(detector.blaze, vision.FaceDetector) and detector.yunet is not None
    assert detector.face_meter is not None
    detector.close()


def test_a_missing_file_means_no_onnx(monkeypatch, tmp_path):
    monkeypatch.setattr(onnx_faces, "ONNX_FACE_DIR", str(tmp_path))
    assert onnx_faces.load(0.3, 0.4, 0.3) is None


def test_models_load_from_a_folder_with_accents(monkeypatch, tmp_path):
    import shutil
    folder = tmp_path / "Thử nghiệm"
    shutil.copytree(onnx_faces.ONNX_FACE_DIR, folder)
    monkeypatch.setattr(onnx_faces, "ONNX_FACE_DIR", str(folder))
    assert onnx_faces.load(0.3, 0.4, 0.3) is not None


@pytest.mark.parametrize("size", [(320, 256), (333, 270), (640, 360)])
def test_yunet_rows_are_those_of_opencv(size):
    picture, confidence = _noise(*size), 0.02
    _, ours, _ = onnx_faces.load(0.3, confidence, 0.3)
    theirs = cv2.FaceDetectorYN.create(YUNET_MODEL_PATH, "", size, confidence, 0.3, 5000)
    expected, rows = theirs.detect(picture)[1], ours.detect(picture)[1]
    assert expected is not None and len(rows) == len(expected)
    order = lambda r: r[np.lexsort(np.round(r[:, :2]).T)]
    np.testing.assert_allclose(order(rows), order(expected), atol=0.05)


def test_blaze_faces_are_those_of_mediapipe():
    confidence, seen = 0.02, 0
    ours = onnx_faces.load(confidence, 0.4, 0.3)[0]
    with vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
        base_options=detectors._cpu_base_options(FACE_MODEL_PATH), min_detection_confidence=confidence)) as theirs:
        for seed in range(12):
            image = _image(_noise(640, 640, seed))
            expected, found = theirs.detect(image).detections, ours.detect(image).detections
            assert len(found) == len(expected)
            for a, b in zip(sorted(expected, key=lambda d: -d.categories[0].score), found):
                seen += 1
                assert b.categories[0].score == pytest.approx(a.categories[0].score, abs=0.01)
                for side in ("origin_x", "origin_y", "width", "height"):
                    assert getattr(b.bounding_box, side) == pytest.approx(getattr(a.bounding_box, side), abs=6)
                assert [p.x for p in b.keypoints] == pytest.approx([p.x for p in a.keypoints], abs=0.01)
    assert seen


def _drawn_face(angle):
    """A simple face, turned by `angle` degrees (clockwise)."""
    picture = np.full((256, 256, 3), (90, 110, 130), np.uint8)
    cv2.ellipse(picture, (128, 118), (62, 82), 0, 0, 360, (60, 40, 30), -1, cv2.LINE_AA)  # hair
    cv2.ellipse(picture, (128, 132), (52, 70), 0, 0, 360, (225, 180, 150), -1, cv2.LINE_AA)
    for x in (106, 150):
        cv2.ellipse(picture, (x, 118), (11, 6), 0, 0, 360, (250, 250, 250), -1, cv2.LINE_AA)
        cv2.circle(picture, (x, 118), 5, (40, 25, 20), -1, cv2.LINE_AA)
        cv2.line(picture, (x - 13, 104), (x + 13, 104), (70, 45, 35), 4, cv2.LINE_AA)
    cv2.line(picture, (128, 120), (123, 148), (190, 140, 115), 3, cv2.LINE_AA)
    cv2.line(picture, (123, 148), (135, 149), (180, 130, 105), 3, cv2.LINE_AA)
    cv2.ellipse(picture, (128, 170), (19, 7), 0, 0, 360, (185, 80, 80), -1, cv2.LINE_AA)
    turn = cv2.getRotationMatrix2D((128, 128), -angle, 1.0)
    return cv2.GaussianBlur(cv2.warpAffine(picture, turn, (256, 256), borderMode=cv2.BORDER_REPLICATE), (5, 5), 0)


@pytest.mark.parametrize("angle", [-25, 0, 25])
def test_the_points_of_the_face_are_those_of_mediapipe(angle):
    confidence = 0.1
    ours = onnx_faces.load(0.3, 0.4, confidence)[2]
    with vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=detectors._cpu_base_options(FACE_LANDMARKER_PATH), num_faces=1,
        min_face_detection_confidence=confidence, min_face_presence_confidence=confidence)) as theirs:
        image = _image(_drawn_face(angle))
        expected, found = theirs.detect(image).face_landmarks, ours.detect(image).face_landmarks
    assert len(expected) == len(found) == 1
    expected, found = (np.array([(p.x, p.y, p.z) for p in face[0]]) for face in (expected, found))
    assert found.shape == (478, 3)
    assert np.abs(expected - found).max() < 0.02
