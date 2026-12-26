# Author: Banh Vinh (@apacheservices68)
import os
import shutil
import time
import urllib.request
from app.core.audio_constants import VAD_MODEL_PATH, VAD_MODEL_URL, YAMNET_MODEL_PATH, YAMNET_MODEL_URL
from app.core.constants import BASE_DIR, FACE_LANDMARKER_PATH, FACE_LANDMARKER_URL, YUNET_MODEL_PATH, YUNET_MODEL_URL

MODELS_DIR = os.path.join(BASE_DIR, "assets", "models")

ASSETS = {
    "face_detector.tflite": "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/latest/blaze_face_short_range.tflite",
    "selfie_segmenter.tflite": "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite",
    os.path.basename(YUNET_MODEL_PATH): YUNET_MODEL_URL,
    os.path.basename(FACE_LANDMARKER_PATH): FACE_LANDMARKER_URL,
    os.path.basename(VAD_MODEL_PATH): VAD_MODEL_URL,
    os.path.basename(YAMNET_MODEL_PATH): YAMNET_MODEL_URL,
}

ATTEMPTS = 5
TIMEOUT_SECONDS = 30


def download(url: str, file_path: str):
    """12262026 Tries again after a network error (one failed try once broke a release build). The file appears under
    its name only when it is complete: half a model would be taken for a good one at the next start."""
    part_path = file_path + ".part"
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response, open(part_path, "wb") as f:
                shutil.copyfileobj(response, f)
                expected = response.headers.get("Content-Length")
                if expected and f.tell() != int(expected):
                    raise OSError(f"got {f.tell()} of {expected} bytes")
            os.replace(part_path, file_path)
            return
        except Exception as e:
            if os.path.exists(part_path):
                os.remove(part_path)
            if attempt == ATTEMPTS:
                raise
            print(f"[Asset Manager] Try {attempt} of {ATTEMPTS} failed: {e}")
            time.sleep(2 ** attempt)


def ensure_assets_exist():
    """
    Ensure required AI models exist in assets/models/.
    If they do not exist, download them from official sources.
    If they exist, bypass download immediately for quick startup.
    """
    os.makedirs(MODELS_DIR, exist_ok=True)
    
    for filename, url in ASSETS.items():
        file_path = os.path.join(MODELS_DIR, filename)
        if not os.path.exists(file_path):
            print(f"[Asset Manager] Downloading {filename} to {file_path}...")
            try:
                download(url, file_path)
                print(f"[Asset Manager] Successfully downloaded {filename}")
            except Exception as e:
                print(f"[Asset Manager] Error downloading {filename}: {e}")
                raise e
