# Author: Banh Vinh (@apacheservices68)
import math
import os
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from app.core.constants import (
    FACE_MODEL_PATH, SELFIE_MODEL_PATH, AI_IMAGE_SIZE,
    AI_FACE_DETECT_SIZE, AI_FACE_MIN_CONFIDENCE,
    YUNET_MODEL_PATH, AI_YUNET_SCALE, AI_YUNET_MIN_CONFIDENCE,
    AI_BLAZE_STRONG_SCORE, AI_YUNET_STRONG_SCORE, AI_PAIR_MIN_SUM, AI_PAIR_STRONG_SUM, AI_BLAZE_FAIR_SCORE,
    AI_TRACK_MIN_TRUST, AI_TRACK_MAX_TRUST, AI_TRACK_MISSED_FRAMES, AI_TRACK_WEAK_COST,
    AI_SMALL_FACE_RATIO, AI_SMALL_FACE_MIN_SCORE,
)

def _cpu_base_options(model_path: str):
    """Load the model from memory: MediaPipe on Windows cannot open paths with non-ASCII characters."""
    with open(model_path, "rb") as model_file:
        model_data = model_file.read()
    return python.BaseOptions(
        model_asset_buffer=model_data,
        delegate=python.BaseOptions.Delegate.CPU
    )

MIN_EYE_MOUTH = 0.2  # of the face width: a shorter eyes-to-mouth distance says nothing about the tilt
ANGLE_SMOOTHING = 0.5  # weight of the previous tilt of a followed face
MAX_ROLL = 80.0     # degrees; beyond this the landmarks are not trusted


def roll_degrees(right_eye, left_eye, mouth, face_width):
    """
    12222026 Tilt of the face in the picture, from the line between the middle of the eyes and the middle of the mouth.
    The eye line is not used: on a face turned to the side it reads far from the tilt one sees, and on a profile the
    eyes fall together. Positive = clockwise on screen. None when the landmarks do not tell.
    """
    dx = mouth[0] - (right_eye[0] + left_eye[0]) / 2
    dy = mouth[1] - (right_eye[1] + left_eye[1]) / 2
    if face_width <= 0 or math.hypot(dx, dy) < MIN_EYE_MOUTH * face_width:
        return None
    angle = math.degrees(math.atan2(-dx, dy))
    return angle if abs(angle) <= MAX_ROLL else None


class CombinedFaceDetector:
    """
    14122026 BlazeFace (frontal, near) plus YuNet (profile, distant, tilted). Boxes are
    returned as (x, y, w, h) in original pixels, YuNet boxes converted to BlazeFace's convention
    so the pipeline can apply the same expansion to both.
    """
    def __init__(self, blaze, yunet=None):
        self.blaze = blaze
        self.yunet = yunet
        self.angle_smoothing = ANGLE_SMOOTHING  # 12222026 0 gives the tilt as measured in each frame
        self._tracks = []  # {box, trust, missed, angle}: faces followed from frame to frame
        self.last_angles = []  # 21122026 Tilt in degrees of each box that detect_boxes returned last, same order

    def _yunet_boxes(self, frame):
        scale = AI_YUNET_SCALE
        small = cv2.resize(frame, None, fx=scale, fy=scale)
        self.yunet.setInputSize((small.shape[1], small.shape[0]))
        _, rows = self.yunet.detect(small)
        boxes = []
        for row in (rows if rows is not None else []):
            x, y, w, h = [float(v) / scale for v in row[:4]]
            # Landmarks: right eye, left eye, nose tip, right and left corner of the mouth
            mouth = ((float(row[10]) + float(row[12])) / 2, (float(row[11]) + float(row[13])) / 2)
            angle = roll_degrees((float(row[4]), float(row[5])), (float(row[6]), float(row[7])), mouth, float(row[2]))
            # Median offset between the two models measured on real videos
            cx, cy = x + w / 2 + 0.02 * w, y + h / 2 + 0.12 * h
            w, h = w * 1.2, h * 1.2
            boxes.append(((int(cx - w / 2), int(cy - h / 2), int(w), int(h)), float(row[14]), angle))
        return boxes

    def detect_boxes(self, frame):
        """
        14122026 Each box gets a level. Strong: one model is sure of it, or both see it and the scores add up to
        a lot. Fair: a middling score, or two middling scores that add up to enough. A fair box counts only when
        the frame has no strong box (a second "face" next to a sure one is usually a chest or a pattern).
        A weak box is kept only when it continues a trusted track: a face that was solid in several recent
        frames (turned or bowed heads drop to a weak score). A wrong box never stays solid for long, so it
        never earns trust and cannot keep itself alive.
        """
        blaze = _blaze_scored(self.blaze, frame)
        yunet = self._yunet_boxes(frame) if self.yunet is not None else []
        short_side = float(min(frame.shape[:2]))

        def partner_score(box, others):
            """Score of the best box in others that overlaps this one, or None."""
            best = None
            for other, other_score, *_ in others:
                if _iou(box, other) > 0.3 and (best is None or other_score > best):
                    best = other_score
            return best

        def partner_angle(box, others):
            """Tilt from the YuNet box that overlaps this one (its landmarks are the steadier ones), or None."""
            for other, _, angle in others:
                if _iou(box, other) > 0.3 and angle is not None:
                    return angle
            return None

        def too_weak_small(box, score):
            return min(box[2], box[3]) < AI_SMALL_FACE_RATIO * short_side and score < AI_SMALL_FACE_MIN_SCORE

        def level(score, strong, fair, other):
            total = score + other if other is not None else 0.0
            if score >= strong or total >= AI_PAIR_STRONG_SUM:
                return 2
            if score >= fair or total >= AI_PAIR_MIN_SUM:
                return 1
            return 0

        def continues_trusted_track(box):
            return any(t["trust"] >= AI_TRACK_MIN_TRUST and _iou(box, t["box"]) > 0.3 for t in self._tracks)

        candidates = []  # (box, level, angle)
        for box, score, *rest in blaze:
            if not too_weak_small(box, score):
                angle = partner_angle(box, yunet)
                if angle is None:
                    angle = rest[0] if rest else None
                candidates.append((box, level(score, AI_BLAZE_STRONG_SCORE, AI_BLAZE_FAIR_SCORE, partner_score(box, yunet)), angle))
        for box, score, angle in yunet:
            if too_weak_small(box, score) or any(_iou(box, other) >= 0.3 for other, _, _ in candidates):
                continue
            candidates.append((box, level(score, AI_YUNET_STRONG_SCORE, 2.0, partner_score(box, blaze)), angle))
        has_strong = any(lvl == 2 for _, lvl, _ in candidates)

        accepted = []  # (box, solid, angle); 12222026 an angle of None means the landmarks did not tell
        for box, lvl, angle in candidates:
            if lvl == 2 or (lvl == 1 and not has_strong):
                accepted.append((box, True, angle))
            elif continues_trusted_track(box):
                accepted.append((box, False, angle))
        self.last_angles = self._update_tracks(accepted)
        return [box for box, _, _ in accepted]

    def _update_tracks(self, accepted):
        """Follow the accepted boxes from frame to frame; trust grows on solid frames and shrinks on weak ones."""
        for track in self._tracks:
            track["missed"] += 1
        angles = []  # 21122026 Tilt of each accepted box, smoothed along its track so the shape does not jitter
        for box, is_solid, angle in accepted:
            match = max((t for t in self._tracks if _iou(box, t["box"]) > 0.3),
                        key=lambda t: _iou(box, t["box"]), default=None)
            if match is None:
                if is_solid:
                    self._tracks.append({"box": box, "trust": 1.0, "missed": 0, "angle": angle})
                angles.append(angle or 0.0)
                continue
            # 12222026 No tilt measured in this frame: the face keeps the one it had instead of springing upright
            previous = match.get("angle")
            if previous is None:
                match["angle"] = angle
            elif angle is not None:
                match["angle"] = self.angle_smoothing * previous + (1 - self.angle_smoothing) * angle
            angles.append(match["angle"] or 0.0)
            match["box"], match["missed"] = box, 0
            match["trust"] = (min(AI_TRACK_MAX_TRUST, match["trust"] + 1) if is_solid
                              else max(0.0, match["trust"] - AI_TRACK_WEAK_COST))
        self._tracks = [t for t in self._tracks if t["missed"] <= AI_TRACK_MISSED_FRAMES]
        return angles

    def close(self):
        if self.blaze is not None:
            self.blaze.close()
        self.yunet = None

def _iou(a, b):
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = min(ax2, bx2) - max(a[0], b[0])
    ih = min(ay2, by2) - max(a[1], b[1])
    if iw <= 0 or ih <= 0:
        return 0.0
    inter = iw * ih
    return inter / float(a[2] * a[3] + b[2] * b[3] - inter)

def get_face_detector():
    """
    Initialize and return the face detector: MediaPipe BlazeFace (CPU) plus YuNet when its model exists.
    """
    if os.path.exists(FACE_MODEL_PATH):
        base_options = _cpu_base_options(FACE_MODEL_PATH)
        options = vision.FaceDetectorOptions(
            base_options=base_options,
            min_detection_confidence=AI_FACE_MIN_CONFIDENCE
        )
        blaze = vision.FaceDetector.create_from_options(options)
        yunet = None
        if os.path.exists(YUNET_MODEL_PATH):
            try:
                # 14122026 Read bytes: cv2 cannot open non-ASCII paths on Windows
                with open(YUNET_MODEL_PATH, "rb") as model_file:
                    buffer = np.frombuffer(model_file.read(), dtype=np.uint8)
                yunet = cv2.FaceDetectorYN.create(
                    "onnx", buffer, np.empty(0, dtype=np.uint8), (320, 320), AI_YUNET_MIN_CONFIDENCE, 0.3, 5000
                )
            except Exception as e:
                print(f"YuNet unavailable, using BlazeFace only: {e}")
        return CombinedFaceDetector(blaze, yunet)
    return None

def get_selfie_segmenter():
    """
    Initialize and return MediaPipe ImageSegmenter (Selfie) using CPU delegate.
    """
    if os.path.exists(SELFIE_MODEL_PATH):
        base_options = _cpu_base_options(SELFIE_MODEL_PATH)
        options = vision.ImageSegmenterOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            output_category_mask=True
        )
        return vision.ImageSegmenter.create_from_options(options)
    return None

def prepare_ai_input_frame(frame: np.ndarray) -> tuple[mp.Image, float, float]:
    """
    Resize BGR frame to 320x320, convert to RGB, create mp.Image.
    Returns (mp_image, sx, sy) where sx, sy are scale factors to map back coordinates.
    """
    height, width = frame.shape[:2]
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    resized_rgb = cv2.resize(rgb_frame, (AI_IMAGE_SIZE, AI_IMAGE_SIZE))
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=resized_rgb)
    sx = width / float(AI_IMAGE_SIZE)
    sy = height / float(AI_IMAGE_SIZE)
    return mp_image, sx, sy

def prepare_face_input_frame(frame: np.ndarray, size: int = AI_FACE_DETECT_SIZE) -> tuple[mp.Image, float]:
    """
    14122026 Keep the aspect ratio: scale the longest side to `size` and pad to a square at the top-left.
    Returns (mp_image, scale); divide detected coordinates by scale to get original pixels.
    """
    height, width = frame.shape[:2]
    scale = size / float(max(height, width))
    new_w, new_h = max(1, int(width * scale)), max(1, int(height * scale))
    canvas = np.zeros((size, size, 3), dtype=np.uint8)
    canvas[:new_h, :new_w] = cv2.resize(frame, (new_w, new_h))
    rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), scale

def _blaze_scored(detector, frame: np.ndarray) -> list[tuple[tuple[int, int, int, int], float]]:
    mp_image, scale = prepare_face_input_frame(frame)
    result = detector.detect(mp_image)
    boxes = []
    for detection in result.detections:
        b = detection.bounding_box
        score = detection.categories[0].score if detection.categories else 1.0
        angle = None
        keypoints = getattr(detection, "keypoints", None)
        if isinstance(keypoints, (list, tuple)) and len(keypoints) >= 4:
            size = float(AI_FACE_DETECT_SIZE)  # keypoints are normalised to the square canvas
            # Order: right eye, left eye, nose tip, middle of the mouth
            try:
                angle = roll_degrees((keypoints[0].x * size, keypoints[0].y * size),
                                     (keypoints[1].x * size, keypoints[1].y * size),
                                     (keypoints[3].x * size, keypoints[3].y * size), float(b.width))
            except (AttributeError, TypeError):
                angle = None
        boxes.append(((int(b.origin_x / scale), int(b.origin_y / scale),
                       int(b.width / scale), int(b.height / scale)), float(score), angle))
    return boxes

def _blaze_boxes(detector, frame: np.ndarray) -> list[tuple[int, int, int, int]]:
    return [box for box, *_ in _blaze_scored(detector, frame)]

def detect_faces(detector, frame: np.ndarray) -> list[tuple[int, int, int, int]]:
    """14122026 Detect faces on a letterboxed frame, returns (x, y, w, h) boxes in original pixels."""
    if isinstance(detector, CombinedFaceDetector):
        return detector.detect_boxes(frame)
    return _blaze_boxes(detector, frame)
