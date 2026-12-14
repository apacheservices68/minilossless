import cv2
import numpy as np
import os
from app.ai.detectors import prepare_ai_input_frame, detect_faces
from app.ai.processors import (
    apply_pixelate,
    apply_box_blur,
    apply_gaussian_blur,
    apply_solid_color,
    apply_replace_image,
    blur_background
)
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
        nxt, status, _ = cv2.calcOpticalFlowPyrLK(prev_small, small, pts, None)
        good = status.ravel() == 1
        if good.sum() < 6:
            return None
        shift = np.median((nxt[good] - pts[good]).reshape(-1, 2), axis=0) * 4.0
        moved.append((int(x + shift[0]), int(y + shift[1]), w, h))
    return moved

class AIPipeline:
    """
    A wrapper class that connects detectors and processors to process individual frames.
    """
    def __init__(self, detector=None, segmenter=None):
        self.detector = detector
        self.segmenter = segmenter
        # 14122026 Last detected face boxes and how many frames they may still be reused
        self._last_faces = []
        self._hold_left = 0
        self._streak = 0
        self._prev_small = None  # previous frame, gray and downscaled, for motion tracking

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
        """
        processed_frame = frame.copy()
        height, width = frame.shape[:2]

        # 1. Background Blur
        if bg_blur_enabled and self.segmenter is not None:
            mp_image, sx, sy = prepare_ai_input_frame(processed_frame)
            segmentation_result = self.segmenter.segment(mp_image)
            category_mask = segmentation_result.category_mask.numpy_view()
            category_mask = np.squeeze(category_mask)
            processed_frame = blur_background(processed_frame, category_mask, bg_blur_strength)

        # 2. Face Blur
        if face_blur_enabled and self.detector is not None:
            faces = detect_faces(self.detector, frame)
            small = _small_gray(frame)
            if faces:
                # 14122026 Only a face seen in 2+ consecutive frames is worth holding; a lone hit is likely noise
                self._streak += 1
                if self._streak >= 2:
                    self._last_faces, self._hold_left = faces, AI_FACE_TRACK_HOLD_FRAMES
                else:
                    self._last_faces, self._hold_left = [], 0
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
                self._hold_left -= 1
            else:
                self._streak = 0
            self._prev_small = small

            for (fx, fy, ow, oh) in faces:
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
                    
                    if blur_h > 0 and w > 0:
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
                            mask_blurred = cv2.GaussianBlur(mask, (mask_ksize, mask_ksize), 0) / 255.0
                            mask_3d = np.atleast_3d(mask_blurred)
                            
                            blended_roi = (blurred_roi * mask_3d + face_roi * (1.0 - mask_3d)).astype(np.uint8)
                            processed_frame[ymin:ymin + blur_h, xmin:xmin + w] = blended_roi
                            
                        elif face_blur_type == "Image" and face_blur_image_path and os.path.exists(face_blur_image_path):
                            processed_frame[ymin:ymin + blur_h, xmin:xmin + w] = apply_replace_image(face_roi, face_blur_image_path)
                        else:
                            # Square blur (Default)
                            processed_frame[ymin:ymin + blur_h, xmin:xmin + w] = blurred_roi
        return processed_frame
