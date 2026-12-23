# Author: Banh Vinh (@apacheservices68)
"""
12232026 The three face models on onnxruntime, which runs them faster than MediaPipe and OpenCV do. The classes answer
like the ones they stand in for (vision.FaceDetector, cv2.FaceDetectorYN, vision.FaceLandmarker) and give the same
faces, so the code that uses them does not change. The steps around the models follow MediaPipe and OpenCV closely.
"""
import math
import os
from types import SimpleNamespace

import cv2
import numpy as np

from app.core.constants import ONNX_FACE_DIR

THREADS = 3  # 12232026 more threads cost processor time and gain next to nothing on models this small
FILES = ("face_detector.onnx", "yunet.onnx", "face_landmarks.onnx")

BLAZE_SIDE = 128
BLAZE_OVERLAP = 0.3
MESH_SIDE = 256
MESH_MARGIN = 1.5  # the area looked at, in sizes of the detected face
YUNET_STRIDES = (8, 16, 32)
YUNET_TOP = 5000


def _session(name):
    import onnxruntime

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = min(THREADS, os.cpu_count() or 1)
    options.log_severity_level = 3
    # 12232026 Waiting threads sleep instead of keeping the processor busy between two frames
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    # Read here: a path with non-ASCII characters is a problem on Windows
    with open(os.path.join(ONNX_FACE_DIR, name), "rb") as model:
        return onnxruntime.InferenceSession(model.read(), options, providers=["CPUExecutionProvider"])


def load(blaze_confidence, yunet_confidence, mesh_confidence):
    """(face detector, YuNet, face landmarker), or None when a model file is missing."""
    if not all(os.path.exists(os.path.join(ONNX_FACE_DIR, name)) for name in FILES):
        return None
    blaze, yunet, mesh = (_session(name) for name in FILES)
    return (OnnxFaceDetector(blaze, blaze_confidence), OnnxYuNet(yunet, yunet_confidence),
            OnnxFaceLandmarker(mesh, OnnxFaceDetector(blaze, mesh_confidence), mesh_confidence))


def _sample(picture, matrix, side):
    """`side` x `side` pixels of the picture; the matrix leads from them to the picture."""
    return cv2.warpAffine(picture, matrix, (side, side), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REPLICATE).astype(np.float32)[None]


def _blaze_anchors():
    """Middle of every anchor, 0..1: two per cell of the 16 x 16 grid, six per cell of the 8 x 8 grid."""
    anchors = []
    for cells, count in ((16, 2), (8, 6)):
        for y in range(cells):
            for x in range(cells):
                anchors += [((x + 0.5) / cells, (y + 0.5) / cells)] * count
    return np.array(anchors, np.float32)


def _merge_overlapping(faces, scores):
    """Faces that overlap become one, their mean weighted by the score, with the best score (as in MediaPipe)."""
    areas = (faces[:, 2] - faces[:, 0]) * (faces[:, 3] - faces[:, 1])
    left, merged = np.argsort(-scores, kind="stable"), []
    while len(left):
        best = left[0]
        size = (np.minimum(faces[left, 2:4], faces[best, 2:4]) - np.maximum(faces[left, :2], faces[best, :2])).clip(0)
        shared = size[:, 0] * size[:, 1]
        same = shared / np.maximum(areas[left] + areas[best] - shared, 1e-9) > BLAZE_OVERLAP
        same[0] = True
        group = left[same]
        merged.append((np.average(faces[group], axis=0, weights=scores[group]), float(scores[best])))
        left = left[~same]
    return merged


class OnnxFaceDetector:
    """BlazeFace, in place of MediaPipe's FaceDetector."""
    ANCHORS = _blaze_anchors()

    def __init__(self, session, confidence):
        self.session = session
        self.confidence = confidence

    def find(self, picture):
        """[(x0, y0, x1, y1 and six points (x, y), all 0..1), score] of every face of an RGB picture, best first."""
        height, width = picture.shape[:2]
        matrix = np.array([[width / BLAZE_SIDE, 0, 0], [0, height / BLAZE_SIDE, 0]], np.float32)
        values, scores = self.session.run(["regressors", "classificators"],
                                          {"input": _sample(picture, matrix, BLAZE_SIDE) / 127.5 - 1})
        scores = 1 / (1 + np.exp(-np.clip(scores[0, :, 0], -80, 80)))
        kept = np.flatnonzero(scores >= self.confidence)
        if not len(kept):
            return []
        values, anchors = values[0, kept] / BLAZE_SIDE, self.ANCHORS[kept]
        middle, half = values[:, :2] + anchors, values[:, 2:4] / 2
        points = (values[:, 4:].reshape(-1, 6, 2) + anchors[:, None]).reshape(-1, 12)
        return _merge_overlapping(np.concatenate([middle - half, middle + half, points], axis=1), scores[kept])

    def detect(self, image):
        picture = image.numpy_view()
        height, width = picture.shape[:2]
        detections = []
        for face, score in self.find(picture):
            # MediaPipe never starts a box outside the picture, and leaves its size as it is
            box = SimpleNamespace(origin_x=max(0, int(face[0] * width)), origin_y=max(0, int(face[1] * height)),
                                  width=int((face[2] - face[0]) * width), height=int((face[3] - face[1]) * height))
            points = [SimpleNamespace(x=float(x), y=float(y)) for x, y in face[4:].reshape(-1, 2)]
            detections.append(SimpleNamespace(bounding_box=box, categories=[SimpleNamespace(score=score)],
                                              keypoints=points))
        return SimpleNamespace(detections=detections)

    def close(self):
        self.session = None


class OnnxYuNet:
    """In place of cv2.FaceDetectorYN; takes a picture of any size."""
    OUTPUTS = [f"{kind}_{stride}" for kind in ("cls", "obj", "bbox", "kps") for stride in YUNET_STRIDES]

    def __init__(self, session, confidence, overlap=0.3):
        self.session = session
        self.confidence = confidence
        self.overlap = overlap

    def setInputSize(self, size):
        """Only here because cv2.FaceDetectorYN has it: the size is read from the picture."""

    def detect(self, picture):
        """(1, rows) as OpenCV gives them: x, y, w, h, five points (x, y), score; rows is None without a face."""
        height, width = picture.shape[:2]
        full = cv2.copyMakeBorder(picture, 0, -height % 32, 0, -width % 32, cv2.BORDER_CONSTANT)
        found = dict(zip(self.OUTPUTS, self.session.run(
            self.OUTPUTS, {"input": full.transpose(2, 0, 1)[None].astype(np.float32)})))
        rows = []
        for stride in YUNET_STRIDES:
            scores = np.sqrt(found[f"cls_{stride}"][0, :, 0].clip(0, 1) * found[f"obj_{stride}"][0, :, 0].clip(0, 1))
            kept = np.flatnonzero(scores >= self.confidence)
            columns = full.shape[1] // stride
            cells = np.stack([kept % columns, kept // columns], axis=1).astype(np.float32)
            boxes = found[f"bbox_{stride}"][0, kept]
            points = found[f"kps_{stride}"][0, kept].reshape(-1, 5, 2)
            size = np.exp(boxes[:, 2:]) * stride
            rows.append(np.concatenate([(cells + boxes[:, :2]) * stride - size / 2, size,
                                        ((points + cells[:, None]) * stride).reshape(-1, 10), scores[kept, None]], axis=1))
        rows = np.concatenate(rows)
        if not len(rows):
            return 1, None
        kept = cv2.dnn.NMSBoxes(rows[:, :4].astype(int).tolist(), rows[:, 14].tolist(), self.confidence, self.overlap,
                                top_k=YUNET_TOP)
        return 1, rows[np.array(kept, dtype=int).ravel()]


class OnnxFaceLandmarker:
    """The 478 points of the best face, in place of MediaPipe's FaceLandmarker for single pictures."""

    def __init__(self, session, detector, confidence):
        self.session = session
        self.detector = detector
        self.confidence = confidence

    def detect(self, image):
        picture = image.numpy_view()
        nothing = SimpleNamespace(face_landmarks=[])
        faces = self.detector.find(picture)
        if not faces:
            return nothing
        size = np.array(picture.shape[1::-1], np.float64)
        corners = faces[0][0][:4].reshape(2, 2) * size
        eyes = faces[0][0][4:8].reshape(2, 2) * size
        # The model wants the eyes level: the area is turned with them
        angle = math.atan2(eyes[1, 1] - eyes[0, 1], eyes[1, 0] - eyes[0, 0])
        scale = float((corners[1] - corners[0]).max()) * MESH_MARGIN / MESH_SIDE
        turn = scale * np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
        matrix = np.column_stack([turn, corners.mean(axis=0) - turn @ [MESH_SIDE / 2, MESH_SIDE / 2]])
        points, presence = self.session.run(["Identity", "Identity_1"],
                                            {"input_12": _sample(picture, matrix, MESH_SIDE) / 255})
        if float(presence.ravel()[0]) < self.confidence:
            return nothing
        points = points.reshape(-1, 3)
        flat, depth = (points[:, :2] @ turn.T + matrix[:, 2]) / size, points[:, 2] * scale / size[0]
        return SimpleNamespace(face_landmarks=[[SimpleNamespace(x=float(x), y=float(y), z=float(z))
                                                for (x, y), z in zip(flat, depth)]])

    def close(self):
        self.session = None
