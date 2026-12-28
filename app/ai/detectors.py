# Author: Banh Vinh (@apacheservices68)
import math
import os
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from app.ai import onnx_faces
from app.core import problems
from app.core.i18n import _
from app.core.constants import (
    FACE_MODEL_PATH, SELFIE_MODEL_PATH, AI_IMAGE_SIZE,
    AI_FACE_DETECT_SIZE, AI_FACE_MIN_CONFIDENCE,
    YUNET_MODEL_PATH, AI_YUNET_SCALE, AI_YUNET_MIN_CONFIDENCE,
    AI_BLAZE_STRONG_SCORE, AI_YUNET_STRONG_SCORE, AI_PAIR_MIN_SUM, AI_PAIR_STRONG_SUM, AI_BLAZE_FAIR_SCORE,
    AI_TRACK_MIN_TRUST, AI_TRACK_MAX_TRUST, AI_TRACK_MISSED_FRAMES, AI_TRACK_WEAK_COST,
    AI_SMALL_FACE_RATIO, AI_SMALL_FACE_MIN_SCORE, AI_FACE_FLAGS, FACE_LANDMARKER_PATH,
)

def _cpu_base_options(model_path: str):
    """Load the model from memory: MediaPipe on Windows cannot open paths with non-ASCII characters."""
    with open(model_path, "rb") as model_file:
        model_data = model_file.read()
    return python.BaseOptions(
        model_asset_buffer=model_data,
        delegate=python.BaseOptions.Delegate.CPU
    )

FACE_METER_CONFIDENCE = 0.3
MIN_EYE_MOUTH = 0.2  # of the face width: a shorter eyes-to-mouth distance says nothing about the tilt
ANGLE_SMOOTHING = 0.5  # weight of the previous tilt of a followed face
MAX_REACH = 1.3     # 12222026 widths of the box; the area never reaches further from its middle than this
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


def _yunet_tilt(row):
    """Tilt of a YuNet row (landmarks: right eye, left eye, nose tip, right and left corner of the mouth), or None."""
    mouth = ((float(row[10]) + float(row[12])) / 2, (float(row[11]) + float(row[13])) / 2)
    return roll_degrees((float(row[4]), float(row[5])), (float(row[6]), float(row[7])), mouth, float(row[2]))


class FaceMeter:
    """
    12222026 Measures the tilt of a face that was found, and how far its ears reach, with the 478 points of MediaPipe's
    face landmarker. The five points of YuNet give the box, not the tilt: they are placed as if a face were more
    upright than it is (one that leans by 30 degrees reads about half). This model reads the same tilt, within one
    or two degrees, however the picture is turned.
    """
    SIDE = 256  # pixels of the picture looked at
    AREA = 2.0  # its width, in face sizes
    OTHER_TURNS = (-45.0, 45.0)  # degrees tried when no face is seen at first
    # Numbers of the points used
    EYES, MOUTH, FOREHEAD, CHIN, SIDES = (33, 263), (61, 291), 10, 152, (234, 454)
    # From the edge of the points back to behind the ear, in heights of the face; measured on video
    EAR = 0.45
    EAR_SIDE = 0.14  # ... and how far an ear sticks out sideways

    def __init__(self, landmarker):
        self.landmarker = landmarker

    def _points(self, frame, center, size, turn):
        """The points (x, y, z) in pixels of the frame, seen with the picture turned back by `turn`, or None."""
        half = self.SIDE / 2
        scale = self.SIDE / (size * self.AREA)
        matrix = cv2.getRotationMatrix2D(center, turn, scale)
        matrix[:, 2] += (half - center[0], half - center[1])
        picture = cv2.cvtColor(cv2.warpAffine(frame, matrix, (self.SIDE, self.SIDE)), cv2.COLOR_BGR2RGB)
        faces = self.landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=picture)).face_landmarks
        if not faces:
            return None
        seen = np.array([(point.x, point.y, point.z) for point in faces[0]]) * self.SIDE
        middle = seen[:, :2].mean(axis=0)
        if math.hypot(middle[0] - half, middle[1] - half) > 0.3 * self.SIDE:  # another face
            return None
        flat = np.column_stack([seen[:, :2], np.ones(len(seen))]) @ cv2.invertAffineTransform(matrix).T
        return np.column_stack([flat, seen[:, 2] / scale])

    def measure(self, frame, box, near=0.0):
        """
        (tilt, left, right) of the face in `box` (x, y, w, h), or None. Tilt in degrees, clockwise on screen. Left and
        right: how far the face with its ears reaches from the middle of the box, along the tilted width, in pixels.
        `near` is about the tilt that is expected.
        """
        size = max(1.0, float(max(box[2], box[3])) / 1.2)  # the boxes are 1.2 times what YuNet calls the face
        center = (box[0] + box[2] / 2.0, box[1] + box[3] / 2.0)
        points = None
        for turn in (near, *(near + other for other in self.OTHER_TURNS)):
            points = self._points(frame, center, size, turn)
            if points is not None:
                break
        if points is None:
            return None

        def direction(first, last):
            return points[last, :2] - points[first, :2]
        # The line of the eyes, the line of the mouth and the height of the face part on a head that is turned and
        # bowed; the tilt one sees is between them
        across = sum(vector / max(1e-6, np.hypot(*vector)) for vector in (direction(*self.EYES), direction(*self.MOUTH)))
        down = direction(self.FOREHEAD, self.CHIN)
        down = down / max(1e-6, np.hypot(*down))
        across = across / max(1e-6, np.hypot(*across)) + np.array([down[1], -down[0]])
        tilt = math.degrees(math.atan2(across[1], across[0]))

        # Backwards out of the face, in the picture: it points to the ear that shows when the head is turned
        width = points[self.SIDES[1]] - points[self.SIDES[0]]
        height = points[self.CHIN] - points[self.FOREHEAD]
        back = np.cross(width, height)
        ear = back[:2] / max(1e-6, np.linalg.norm(back)) * np.linalg.norm(height) * self.EAR
        axis = np.array([math.cos(math.radians(tilt)), math.sin(math.radians(tilt))])
        sides = [float((points[side, :2] + offset - center) @ axis) for side in self.SIDES for offset in (0.0, ear)]
        margin = float(np.linalg.norm(height)) * self.EAR_SIDE
        return tilt, min(sides) - margin, max(sides) + margin

    def close(self):
        self.landmarker.close()


class CombinedFaceDetector:
    """
    14122026 BlazeFace (frontal, near) plus YuNet (profile, distant, tilted). Boxes are
    returned as (x, y, w, h) in original pixels, YuNet boxes converted to BlazeFace's convention
    so the pipeline can apply the same expansion to both.
    """
    def __init__(self, blaze, yunet=None, face_meter=None):
        self.blaze = blaze
        self.yunet = yunet
        self.face_meter = face_meter
        self.angle_smoothing = ANGLE_SMOOTHING  # 12222026 0 gives the tilt as measured in each frame
        self._tracks = []  # {box, trust, missed, angle}: faces followed from frame to frame
        self.last_angles = []  # 21122026 Tilt in degrees of each box that detect_boxes returned last, same order

    def _yunet_boxes(self, frame):
        scale = AI_YUNET_SCALE
        small = cv2.resize(frame, None, fx=scale, fy=scale)
        self.yunet.setInputSize((small.shape[1], small.shape[0]))
        rows = self.yunet.detect(small)[1]
        boxes = []
        for row in (rows if rows is not None else []):
            x, y, w, h = [float(v) / scale for v in row[:4]]
            angle = _yunet_tilt(row)
            # Median offset between the two models measured on real videos
            cx, cy = x + w / 2 + 0.02 * w, y + h / 2 + 0.12 * h
            w, h = w * 1.2, h * 1.2
            boxes.append(((int(cx - w / 2), int(cy - h / 2), int(w), int(h)), float(row[14]), angle))
        return boxes

    def look(self, frame):
        """12272026 What the two models see in this frame alone. It may run in another thread, ahead of detect_boxes."""
        return _blaze_scored(self.blaze, frame), self._yunet_boxes(frame) if self.yunet is not None else []

    def detect_boxes(self, frame, seen=None):
        """
        `seen` is what `look` gave for this frame. The frames must come in order: faces are followed through them.

        14122026 Each box gets a level. Strong: one model is sure of it, or both see it and the scores add up to
        a lot. Fair: a middling score, or two middling scores that add up to enough. A fair box counts only when
        the frame has no strong box (a second "face" next to a sure one is usually a chest or a pattern).
        A weak box is kept only when it continues a trusted track: a face that was solid in several recent
        frames (turned or bowed heads drop to a weak score). A wrong box never stays solid for long, so it
        never earns trust and cannot keep itself alive.
        """
        blaze, yunet = seen if seen is not None else self.look(frame)
        short_side = float(min(frame.shape[:2]))

        def partner_score(box, others):
            """Score of the best box in others that overlaps this one, or None."""
            best = None
            for other, other_score, *_rest in others:
                if _iou(box, other) > 0.3 and (best is None or other_score > best):
                    best = other_score
            return best

        def partner_angle(box, others):
            """Tilt from the YuNet box that overlaps this one (its landmarks are the steadier ones), or None."""
            for other, _score, angle in others:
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
            if too_weak_small(box, score) or any(_iou(box, other) >= 0.3 for other, *_rest in candidates):
                continue
            candidates.append((box, level(score, AI_YUNET_STRONG_SCORE, 2.0, partner_score(box, blaze)), angle))
        has_strong = any(lvl == 2 for _box, lvl, _angle in candidates)

        accepted = []  # (box, solid, angle); 12222026 an angle of None means the landmarks did not tell
        for box, lvl, angle in candidates:
            if lvl == 2 or (lvl == 1 and not has_strong):
                accepted.append((box, True, angle))
            elif continues_trusted_track(box):
                accepted.append((box, False, angle))
        reaches = [None] * len(accepted)
        if self.face_meter is not None:
            for index, (box, solid, rough) in enumerate(accepted):
                angle, reaches[index] = self._measured(frame, box, rough)
                accepted[index] = (box, solid, angle)
        self.last_angles = self._update_tracks(accepted, reaches)
        return [self._with_ears(box, angle) for (box, *_rest), angle in zip(accepted, self.last_angles)]

    def _track_of(self, box):
        """The followed face at `box`, or None."""
        track = max(self._tracks, key=lambda t: _iou(box, t["box"]), default=None)
        return track if track is not None and _iou(box, track["box"]) > 0.3 else None

    def _measured(self, frame, box, rough):
        """
        12222026 (tilt, (left, right)) of an accepted box from the face meter; left and right in widths of the box.
        `rough` is what the landmarks of the box say. A tilt of None means the face keeps the one it had.
        """
        track = self._track_of(box)
        before = track.get("angle") if track is not None else None
        found = self.face_meter.measure(frame, box, before if before is not None else (rough or 0.0))
        if found is None:
            return (rough if before is None else None), None
        tilt, left, right = found
        return tilt, (left / max(1, box[2]), right / max(1, box[2]))

    def _with_ears(self, box, angle):
        """
        12222026 The box made wider towards an ear that lies outside the blurred area. Its middle moves along the
        tilted width, because the area is later turned by `angle` around that middle.
        """
        track = self._track_of(box)
        reach = track.get("reach") if track is not None else None
        if reach is None:
            return box
        x, y, w, h = box
        half = AI_FACE_FLAGS.FACE_WIDTH_ADJUST / 2
        left, right = max(-MAX_REACH, min(-half, reach[0])), min(MAX_REACH, max(half, reach[1]))
        width, shift = w * (right - left) / (2 * half), w * (left + right) / 2
        middle_x = x + w / 2 + shift * math.cos(math.radians(angle))
        middle_y = y + h / 2 + shift * math.sin(math.radians(angle))
        return int(round(middle_x - width / 2)), int(round(middle_y - h / 2)), int(round(width)), h

    def _update_tracks(self, accepted, reaches):
        """Follow the accepted boxes from frame to frame; trust grows on solid frames and shrinks on weak ones."""
        for track in self._tracks:
            track["missed"] += 1
        angles = []  # 21122026 Tilt of each accepted box, smoothed along its track so the shape does not jitter
        for (box, is_solid, angle), reach in zip(accepted, reaches):
            match = max((t for t in self._tracks if _iou(box, t["box"]) > 0.3),
                        key=lambda t: _iou(box, t["box"]), default=None)
            if match is None:
                if is_solid:
                    self._tracks.append({"box": box, "trust": 1.0, "missed": 0, "angle": angle, "reach": reach})
                angles.append(angle or 0.0)
                continue
            # 12222026 No tilt measured in this frame: the face keeps the one it had instead of springing upright
            previous = match.get("angle")
            if previous is None:
                match["angle"] = angle
            elif angle is not None:
                match["angle"] = self.angle_smoothing * previous + (1 - self.angle_smoothing) * angle
            angles.append(match["angle"] or 0.0)
            earlier = match.get("reach")
            if reach is not None:
                match["reach"] = reach if earlier is None else tuple(
                    self.angle_smoothing * old + (1 - self.angle_smoothing) * new for old, new in zip(earlier, reach))
            match["box"], match["missed"] = box, 0
            match["trust"] = (min(AI_TRACK_MAX_TRUST, match["trust"] + 1) if is_solid
                              else max(0.0, match["trust"] - AI_TRACK_WEAK_COST))
        self._tracks = [t for t in self._tracks if t["missed"] <= AI_TRACK_MISSED_FRAMES]
        return angles

    def close(self):
        if self.blaze is not None:
            self.blaze.close()
        self.yunet = None
        if self.face_meter is not None:
            self.face_meter.close()
            self.face_meter = None

def _iou(a, b):
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = min(ax2, bx2) - max(a[0], b[0])
    ih = min(ay2, by2) - max(a[1], b[1])
    if iw <= 0 or ih <= 0:
        return 0.0
    inter = iw * ih
    return inter / float(a[2] * a[3] + b[2] * b[3] - inter)

def _onnx_face_detector():
    """12232026 The detector on onnxruntime, about a third faster with the same result, or None when it cannot be used."""
    try:
        models = onnx_faces.load(AI_FACE_MIN_CONFIDENCE, AI_YUNET_MIN_CONFIDENCE, FACE_METER_CONFIDENCE)
        if models is None:
            return None
        blaze, yunet, landmarker = models
        detector = CombinedFaceDetector(blaze, yunet, FaceMeter(landmarker))
        # One empty picture through the models: a runtime that does not work shows here, not in the middle of a video
        picture = np.zeros((FaceMeter.SIDE, FaceMeter.SIDE, 3), np.uint8)
        detector.detect_boxes(picture)
        landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=picture))
        return detector
    except Exception as e:
        problems.note("ONNX face models unavailable, using MediaPipe and OpenCV (same result, slower)", e)
        return None

def get_face_detector():
    """
    Initialize and return the face detector: the ONNX models, else MediaPipe BlazeFace (CPU) plus YuNet when its
    model exists. None when there is no model at all.
    """
    detector = _onnx_face_detector()
    if detector is not None:
        return detector
    if os.path.exists(FACE_MODEL_PATH):
        base_options = _cpu_base_options(FACE_MODEL_PATH)
        options = vision.FaceDetectorOptions(
            base_options=base_options,
            min_detection_confidence=AI_FACE_MIN_CONFIDENCE
        )
        blaze = vision.FaceDetector.create_from_options(options)
        yunet = face_meter = None
        if os.path.exists(YUNET_MODEL_PATH):
            try:
                # 14122026 Read bytes: cv2 cannot open non-ASCII paths on Windows
                with open(YUNET_MODEL_PATH, "rb") as model_file:
                    buffer = np.frombuffer(model_file.read(), dtype=np.uint8)
                yunet = cv2.FaceDetectorYN.create(
                    "onnx", buffer, np.empty(0, dtype=np.uint8), (320, 320), AI_YUNET_MIN_CONFIDENCE, 0.3, 5000
                )
            except Exception as e:
                problems.warn(_("One of the two face models does not work: faces seen from the side or far away may not be "
                                "blurred. Check the exported video."), e)
        else:
            problems.warn(_("A face model is missing: faces seen from the side or far away may not be blurred. "
                            "Check the exported video."))
        if os.path.exists(FACE_LANDMARKER_PATH):
            try:
                face_meter = FaceMeter(vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                    base_options=_cpu_base_options(FACE_LANDMARKER_PATH), num_faces=1,
                    min_face_detection_confidence=FACE_METER_CONFIDENCE,
                    min_face_presence_confidence=FACE_METER_CONFIDENCE)))
            except Exception as e:
                problems.note("Face landmarker unavailable, the tilt of a face is less exact", e)
        return CombinedFaceDetector(blaze, yunet, face_meter)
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
    return [box for box, *_rest in _blaze_scored(detector, frame)]

def detect_faces(detector, frame: np.ndarray) -> list[tuple[int, int, int, int]]:
    """14122026 Detect faces on a letterboxed frame, returns (x, y, w, h) boxes in original pixels."""
    if isinstance(detector, CombinedFaceDetector):
        return detector.detect_boxes(frame)
    return _blaze_boxes(detector, frame)
