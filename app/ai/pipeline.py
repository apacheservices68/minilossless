import math

import cv2
import numpy as np
import os
from app.ai.detectors import CombinedFaceDetector, prepare_ai_input_frame, detect_faces
from app.ai.processors import (
    apply_pixelate,
    apply_box_blur,
    apply_gaussian_blur,
    apply_solid_color,
    apply_replace_image,
    blur_background
)
from app.core.i18n import _
from app.core.constants import AI_FACE_FLAGS, AI_FACE_HOLD_FRAMES, AI_FACE_TRACK_HOLD_FRAMES

def _small_gray(frame: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(cv2.resize(frame, None, fx=0.25, fy=0.25), cv2.COLOR_BGR2GRAY)

def _track_boxes(prev_small, small, boxes):
    """
    14122026 Move boxes by the median optical-flow shift of the features inside each box.
    Returns None when there are too few features to trust the result.
    """
    if prev_small is None or small is None or prev_small.shape != small.shape or not boxes:
        return None
    moved = []
    for (x, y, w, h) in boxes:
        mask = np.zeros(prev_small.shape, dtype=np.uint8)
        x0, y0 = max(0, x // 4), max(0, y // 4)
        mask[y0:max(y0 + 1, (y + h) // 4), x0:max(x0 + 1, (x + w) // 4)] = 255
        pts = cv2.goodFeaturesToTrack(prev_small, 40, 0.01, 3, mask=mask)
        if pts is None or len(pts) < 6:
            return None
        nxt, status, _errors = cv2.calcOpticalFlowPyrLK(prev_small, small, pts, None)
        good = status.ravel() == 1
        if good.sum() < 6:
            return None
        shift = np.median((nxt[good] - pts[good]).reshape(-1, 2), axis=0) * 4.0
        moved.append((int(x + shift[0]), int(y + shift[1]), w, h))
    return moved

TILT_MIN = 3.0  # degrees; a smaller tilt keeps the plain upright shape


def tilted_shape_mask(shape, rect, pivot, angle, frame_size):
    """
    21122026 Mask of a blur shape turned with the head. `rect` is (x, y, w, h) of the upright shape, `pivot` the centre of
    the face, `angle` the tilt in degrees (clockwise on screen). Returns (mask, (x0, y0, x1, y1)): a uint8 mask the
    size of the bounding box of the tilted shape, clipped to the frame, and that box. The edge is anti-aliased.
    """
    x, y, w, h = rect
    height, width = frame_size
    theta = math.radians(angle)
    cos_t, sin_t = math.cos(theta), math.sin(theta)

    def turn(px, py):
        dx, dy = px - pivot[0], py - pivot[1]
        return pivot[0] + dx * cos_t - dy * sin_t, pivot[1] + dx * sin_t + dy * cos_t

    corners = [turn(x, y), turn(x + w, y), turn(x + w, y + h), turn(x, y + h)]
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    x0, y0 = max(0, int(math.floor(min(xs)))), max(0, int(math.floor(min(ys))))
    x1, y1 = min(width, int(math.ceil(max(xs)))), min(height, int(math.ceil(max(ys))))
    if x1 <= x0 or y1 <= y0:
        return None, (0, 0, 0, 0)
    mask = np.zeros((y1 - y0, x1 - x0), dtype=np.uint8)
    scale = 8  # sub-pixel precision for the polygon edge
    if shape == "Ellipse":
        cx, cy = turn(x + w / 2, y + h / 2)
        cv2.ellipse(mask, (int(round((cx - x0) * scale)), int(round((cy - y0) * scale))),
                    (int(round(w / 2 * scale)), int(round(h / 2 * scale))), angle, 0, 360, 255, -1,
                    cv2.LINE_AA, shift=3)
        ksize = max(5, int(min(w, h) * 0.20) | 1)
        mask = cv2.GaussianBlur(mask, (ksize, ksize), 0)
    else:
        points = np.array([[(cx - x0) * scale, (cy - y0) * scale] for cx, cy in corners], dtype=np.int32)
        cv2.fillConvexPoly(mask, points, 255, cv2.LINE_AA, shift=3)
    return mask, (x0, y0, x1, y1)


def blend(over, under, mask):
    """
    `over` where the mask is 255, `under` where it is 0, a mix between: (over * mask + under * (255 - mask)) // 255.
    12272026 In whole numbers of 16 bits, more than ten times as fast as with fractions. Those lost a level (of 255)
    now and then by rounding; everything else is the same.
    """
    mask = cv2.merge((mask, mask, mask)).astype(np.uint16)
    mixed = over * mask
    mixed += under * (255 - mask)
    # Division by 255, exact for every value that can occur; nothing here grows over 65535
    mixed += 1
    mixed += mixed >> 8
    mixed >>= 8
    return mixed.astype(np.uint8)


class AIPipeline:
    """
    A wrapper class that connects detectors and processors to process individual frames.
    """
    def __init__(self, detector=None, segmenter=None):
        self.detector = detector
        self.segmenter = segmenter
        # 14122026 Last detected face boxes and how many frames they may still be reused
        self._last_faces = []
        self._last_angles = []  # 21122026 Tilt of each of those faces
        self._hold_left = 0
        self._streak = 0
        self._prev_small = None  # previous frame, gray and downscaled, for motion tracking

    def check_models(self, face_blur_enabled: bool, bg_blur_enabled: bool):
        """12272026 Without its model a blur did nothing, and the video was exported with every face to be seen."""
        if face_blur_enabled and self.detector is None:
            raise RuntimeError(_("The face model is missing, so no face can be blurred. Start the app again with the network on."))
        if bg_blur_enabled and self.segmenter is None:
            raise RuntimeError(_("The background model is missing, so nothing can be blurred. Start the app again with the network on."))

    def process_frame(
        self,
        frame: np.ndarray,
        face_blur_enabled: bool,
        face_blur_pct: float,
        face_blur_type: str,
        face_blur_image_path: str,
        face_blur_style: str,
        face_blur_strength: int,
        bg_blur_enabled: bool,
        bg_blur_strength: int
    ) -> np.ndarray:
        """
        Process a single frame with background blur and face blur options.
        12272026 The three steps can also be called by themselves, each in its own thread: see process_video_ai.
        """
        seen = self.look(frame, face_blur_enabled, bg_blur_enabled)
        return self.draw(frame, seen, self.find(frame, seen, face_blur_enabled), face_blur_pct, face_blur_type,
                         face_blur_image_path, face_blur_style, face_blur_strength, bg_blur_strength)

    def look(self, frame, face_blur_enabled, bg_blur_enabled):
        """Step 1, which needs no other frame: (mask of the person, what the face models see); None for what is off."""
        category_mask = faces = None
        if bg_blur_enabled and self.segmenter is not None:
            mp_image, _sx, _sy = prepare_ai_input_frame(frame)
            # A copy: the view dies with the answer of the model, and another thread uses the mask later
            category_mask = np.squeeze(self.segmenter.segment(mp_image).category_mask.numpy_view()).copy()
        if face_blur_enabled and isinstance(self.detector, CombinedFaceDetector):
            faces = self.detector.look(frame)
        return category_mask, faces

    def find(self, frame, seen, face_blur_enabled):
        """Step 2, the frames in order: (boxes, tilts) of the faces to blur."""
        faces, angles = [], []
        if face_blur_enabled and self.detector is not None:
            faces = detect_faces(self.detector, frame) if seen[1] is None else self.detector.detect_boxes(frame, seen[1])
            angles = list(getattr(self.detector, "last_angles", None) or [])
            if len(angles) != len(faces):
                angles = [0.0] * len(faces)
            small = _small_gray(frame)
            if faces:
                # 14122026 Only a face seen in 2+ consecutive frames is worth holding; a lone hit is likely noise
                self._streak += 1
                if self._streak >= 2:
                    self._last_faces, self._last_angles, self._hold_left = faces, angles, AI_FACE_TRACK_HOLD_FRAMES
                else:
                    self._last_faces, self._last_angles, self._hold_left = [], [], 0
            elif self._hold_left > 0:
                self._streak = 0
                # 14122026 Face dropped out for a moment (turned away, covered): keep the previous boxes
                moved = _track_boxes(self._prev_small, small, self._last_faces)
                if moved is None:
                    # Tracking failed: fall back to a short static hold
                    self._hold_left = min(self._hold_left, AI_FACE_HOLD_FRAMES)
                else:
                    self._last_faces = moved
                faces = self._last_faces
                angles = self._last_angles
                self._hold_left -= 1
            else:
                self._streak = 0
            self._prev_small = small
        return faces, angles

    def draw(self, frame, seen, found, face_blur_pct, face_blur_type, face_blur_image_path, face_blur_style,
             face_blur_strength, bg_blur_strength) -> np.ndarray:
        """Step 3, which needs no other frame: a new picture with the blur."""
        processed_frame = frame.copy()
        height, width = frame.shape[:2]
        if seen[0] is not None:
            processed_frame = blur_background(processed_frame, seen[0], bg_blur_strength)
        faces, angles = found
        if faces:
            for (fx, fy, ow, oh), tilt in zip(faces, angles):
                # Alignment and scaling shift adjustments (verbatim from the legacy codebase)
                shift_up = int(oh * AI_FACE_FLAGS.FACE_SHIFT_UP)
                shift_left = int(ow * AI_FACE_FLAGS.FACE_SHIFT_LEFT)

                h_adjusted = int(oh * AI_FACE_FLAGS.FACE_HEIGHT_ADJUST)
                w_adjusted = int(ow * AI_FACE_FLAGS.FACE_WIDTH_ADJUST)

                xmin = max(0, fx - shift_left)
                ymin = max(0, fy - shift_up)
                w = min(width - xmin, w_adjusted)
                h = min(height - ymin, h_adjusted)
                
                if w > 0 and h > 0:
                    if face_blur_pct <= 0.0:
                        blur_h = h
                    else:
                        blur_h = int(h * (face_blur_pct / 100.0))
                        blur_h = max(1, min(h, blur_h))
                        
                    blur_h = min(height - ymin, blur_h)
                    
                    if blur_h > 0 and w > 0 and abs(tilt) >= TILT_MIN and face_blur_type in ("Square", "Ellipse"):
                        # 21122026 A tilted head: the shape turns with it, so no corner of the face shows
                        # 12222026 It turns around the middle of the detected face, so the part added above the face
                        # leans with the head. The shape is not cut at the frame edge first: that would move it.
                        pivot = (fx + ow / 2.0, fy + oh / 2.0)
                        full_h = h_adjusted if face_blur_pct <= 0.0 else min(
                            h_adjusted, max(1, int(h_adjusted * (face_blur_pct / 100.0))))
                        mask, (x0, y0, x1, y1) = tilted_shape_mask(
                            face_blur_type, (fx - shift_left, fy - shift_up, w_adjusted, full_h), pivot, tilt,
                            (height, width))
                        if mask is not None:
                            region = processed_frame[y0:y1, x0:x1]
                            style = face_blur_style.lower() if isinstance(face_blur_style, str) else "gaussian"
                            strength = max(1, int(face_blur_strength))
                            effect = {"pixel": apply_pixelate, "box": apply_box_blur}.get(style, apply_gaussian_blur)
                            blurred = apply_solid_color(region) if style == "blackout" else effect(region, strength)
                            processed_frame[y0:y1, x0:x1] = blend(blurred, region, mask)
                    elif blur_h > 0 and w > 0:
                        face_roi = processed_frame[ymin:ymin + blur_h, xmin:xmin + w]
                        style = face_blur_style.lower() if isinstance(face_blur_style, str) else "gaussian"
                        strength = max(1, int(face_blur_strength))
                        
                        # Apply effect style
                        if style == "pixel":
                            blurred_roi = apply_pixelate(face_roi, strength)
                        elif style == "box":
                            blurred_roi = apply_box_blur(face_roi, strength)
                        elif style == "blackout":
                            blurred_roi = apply_solid_color(face_roi)
                        else:  # gaussian
                            blurred_roi = apply_gaussian_blur(face_roi, strength)
                        
                        # Apply shape / mask type
                        if face_blur_type == "Ellipse":
                            mask = np.zeros((blur_h, w), dtype=np.uint8)
                            center = (w // 2, blur_h // 2)
                            axes = (w // 2, blur_h // 2)
                            cv2.ellipse(mask, center, axes, 0, 0, 360, 255, -1)
                            
                            mask_ksize = max(5, int(min(w, blur_h) * 0.20) | 1)
                            mask = cv2.GaussianBlur(mask, (mask_ksize, mask_ksize), 0)
                            blended_roi = blend(blurred_roi, face_roi, mask)
                            processed_frame[ymin:ymin + blur_h, xmin:xmin + w] = blended_roi
                            
                        elif face_blur_type == "Image" and face_blur_image_path and os.path.exists(face_blur_image_path):
                            covered = apply_replace_image(face_roi, face_blur_image_path)
                            # 12272026 It gives the face back when the picture cannot be read: blur the face then
                            processed_frame[ymin:ymin + blur_h, xmin:xmin + w] = blurred_roi if covered is face_roi else covered
                        else:
                            # Square blur (Default)
                            processed_frame[ymin:ymin + blur_h, xmin:xmin + w] = blurred_roi
        return processed_frame
