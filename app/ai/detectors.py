# Author: Banh Vinh (@apacheservices68)
import os
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from app.core.constants import FACE_MODEL_PATH, SELFIE_MODEL_PATH, AI_IMAGE_SIZE

def _cpu_base_options(model_path: str):
    """Load the model from memory: MediaPipe on Windows cannot open paths with non-ASCII characters."""
    with open(model_path, "rb") as model_file:
        model_data = model_file.read()
    return python.BaseOptions(
        model_asset_buffer=model_data,
        delegate=python.BaseOptions.Delegate.CPU
    )

def get_face_detector():
    """
    Initialize and return MediaPipe FaceDetector using CPU delegate.
    """
    if os.path.exists(FACE_MODEL_PATH):
        base_options = _cpu_base_options(FACE_MODEL_PATH)
        options = vision.FaceDetectorOptions(base_options=base_options)
        return vision.FaceDetector.create_from_options(options)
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
