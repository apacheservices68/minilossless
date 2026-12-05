# Author: Banh Vinh (@apacheservices68)
"""Self-test of the packaged build: `minilossless --smoke-test report.txt` (exit code 0 means pass)."""
import os
import subprocess
import tempfile
import traceback

import numpy as np
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QApplication

from app.ai.detectors import get_face_detector, get_selfie_segmenter, prepare_ai_input_frame
from app.ai.vad_detector import VADDetector
from app.core.asset_manager import ASSETS, MODELS_DIR
from app.core.constants import DEFAULT_FONT_PATH
from app.core.ffmpeg_resolver import get_base_dir, get_ffmpeg_path, get_ffprobe_path
from app.services import ffmpeg_service, fps_service
from app.ui.main_window import MainWindow


def _check_bundled_ffmpeg():
    for path in (get_ffmpeg_path(), get_ffprobe_path()):
        assert path.startswith(str(get_base_dir())), f"không dùng FFmpeg đi kèm: {path}"
        subprocess.run([path, "-version"], capture_output=True, check=True)


def _check_cut_and_probe():
    with tempfile.TemporaryDirectory(prefix="kiểm thử ") as folder:
        source = os.path.join(folder, "nguồn có dấu.mp4")
        output = os.path.join(folder, "kết quả.mp4")
        subprocess.run(
            [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=2",
             "-pix_fmt", "yuv420p", "-c:v", "libx264", source],
            capture_output=True, check=True,
        )
        ffmpeg_service.cut_video(source, output, "00:00:00", "00:00:02", 2.0)
        assert ffmpeg_service.get_video_fps(output) > 0
        assert fps_service.get_fps(output) > 0  # bare "ffprobe" call


def _check_models():
    for name in ASSETS:
        assert os.path.isfile(os.path.join(MODELS_DIR, name)), f"thiếu model {name}"


def _check_mediapipe():
    image, _, _ = prepare_ai_input_frame(np.zeros((240, 320, 3), dtype=np.uint8))
    detector = get_face_detector()
    detector.detect(image)
    detector.close()
    segmenter = get_selfie_segmenter()
    segmenter.segment(image)
    segmenter.close()


def _check_ui():
    assert QFontDatabase.addApplicationFont(DEFAULT_FONT_PATH) != -1, "không nạp được font"
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    window.close()


CHECKS = [
    ("ffmpeg", _check_bundled_ffmpeg),
    ("cut+probe", _check_cut_and_probe),
    ("models", _check_models),
    ("mediapipe", _check_mediapipe),
    ("vad", VADDetector),
    ("ui", _check_ui),
]


def run_smoke_test(report_path: str = None) -> int:
    app = QApplication.instance() or QApplication([])
    lines, failed = [], False
    for name, check in CHECKS:
        try:
            check()
            lines.append(f"OK   {name}")
        except Exception:
            failed = True
            lines.append(f"FAIL {name}\n{traceback.format_exc()}")
        # Write after every step so there is a trace if the process crashes midway
        if report_path:
            with open(report_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    app.processEvents()
    return 1 if failed else 0
