# Author: Banh Vinh (@apacheservices68)
"""Self-test of the packaged build: `minilossless --smoke-test report.txt` (exit code 0 means pass)."""
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

import cv2
import numpy as np
from PyQt6.QtCore import qVersion
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QApplication

from app.ai.onnx_faces import OnnxFaceDetector
from app.ai.detectors import get_face_detector, get_selfie_segmenter, prepare_ai_input_frame, detect_faces
from app.ai.vad_detector import VADDetector
from app.core import i18n
from app.core.asset_manager import ASSETS, MODELS_DIR
from app.core.constants import DEFAULT_FONT_PATH
from app.core.ffmpeg_resolver import get_base_dir, get_ffmpeg_path, get_ffprobe_path
from app.core.platform_setup import HW_DECODE_VARIABLE
from app.services import denoise_service, ffmpeg_service, fps_service, model_download_service, preview_service, stabilize_service, transcribe_service
from app.services.color_service import ColorOptions, ColorWorker
from app.services.loudness_service import LoudnessWorker
from app.services.silence_worker import speech_segments
from app.services.stabilize_worker import StabilizeWorker
from app.services.transcribe_worker import TranscribeWorker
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


def _check_media_tools():
    """14122026 Loudness and stabilization run the bundled FFmpeg filters (loudnorm, vidstab), in a folder with accents."""
    with tempfile.TemporaryDirectory(prefix="kiểm thử ") as folder:
        source = os.path.join(folder, "rung lắc.mp4")
        subprocess.run(
            [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=10:duration=2",
             "-f", "lavfi", "-i", "sine=duration=2", "-vf", "crop=w=iw-16:h=ih-16:x=8+6*sin(n/2):y=8+4*cos(n/3)",
             "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", "-shortest", source],
            capture_output=True, check=True,
        )
        workers = [LoudnessWorker(source, "video"),
                   ColorWorker(source, ColorOptions(warmth=20, contrast=10, fade_in=0.5, fade_out=0.5))]
        if stabilize_service.available():  # 12282026 not on macOS, where its button is off
            workers.append(StabilizeWorker(source, "light", 5))
        for worker in workers:
            results = []
            worker.finished_signal.connect(lambda ok, result, results=results: results.append((ok, result)))
            worker.run()
            assert results and results[0][0], f"{type(worker).__name__}: {results}"
            assert os.path.getsize(results[0][1]) > 0
        # 12222026 A steady tone has no noise to remove; the filter itself must be in the bundled FFmpeg
        cleaned = os.path.join(folder, "lọc ồn.mp4")
        subprocess.run(denoise_service.build_command(source, cleaned, "medium", -40, 128000),
                       capture_output=True, check=True)
    assert speech_segments([{"start": 1.0, "end": 2.0}]) == [{"start": 1.0, "end": 2.0}]


def _check_models():
    for name in ASSETS:
        assert os.path.isfile(os.path.join(MODELS_DIR, name)), f"thiếu model {name}"


def _check_face_follow():
    """12222026 The Keyframes tab reads a video and looks for faces in it; a gray clip has none."""
    from app.services.face_follow_worker import FaceFollowWorker
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "gray.avi")
        writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 25, (320, 240))
        for _index in range(10):
            writer.write(np.full((240, 320, 3), 128, dtype=np.uint8))
        writer.release()
        worker = FaceFollowWorker(path, "", 0.0, 1.0, (0, 0), (320, 240))
        worker.run()
        assert worker.done and worker.error == i18n._("No face was found from the playhead on."), worker.error
        # The crop box that follows a face: the same search, then FFmpeg reads its moves from a file
        from app.services import crop_follow_service, face_follow_service
        from app.services.crop_follow_worker import CropFaceSearchWorker, CropFollowWorker
        search = CropFaceSearchWorker(path, 0.0, (0, 0), (320, 240))
        search.run()
        assert search.error == i18n._("No face was found in the video."), search.error
        run = [face_follow_service.Sample(i / 25, 60 + 20 * i, 120, 40, 40, 0) for i in range(10)]
        camera = crop_follow_service.Camera([run], (100, 200), (320, 240))
        export = CropFollowWorker(path, crop_follow_service.output_path(path), camera, (320, 240))
        results = []
        export.finished_signal.connect(lambda ok, result: results.append((ok, result)))
        export.run()
        assert results and results[0][0], f"crop follow: {results}"


def _check_mediapipe():
    image, _, _ = prepare_ai_input_frame(np.zeros((240, 320, 3), dtype=np.uint8))
    detector = get_face_detector()
    # 12232026 The faster ONNX models must work in the packaged app too, not silently fall back
    assert isinstance(detector.blaze, OnnxFaceDetector), "không nạp được model khuôn mặt ONNX"
    # 14122026 Both face models must load inside the packaged app, not silently fall back to BlazeFace only
    assert detector.yunet is not None, "không nạp được model YuNet"
    assert detector.face_meter is not None, "không nạp được model face landmarker"
    assert detect_faces(detector, np.zeros((240, 320, 3), dtype=np.uint8)) == []
    detector.close()
    _check_face_follow()
    segmenter = get_selfie_segmenter()
    segmenter.segment(image)
    segmenter.close()


def _check_qt_runtime():
    """12102026 The build must ship the pinned Qt, and on Windows the players must not decode on the GPU."""
    assert qVersion().startswith("6.11."), f"sai phiên bản Qt: {qVersion()}"
    if sys.platform == "win32":
        assert os.environ.get(HW_DECODE_VARIABLE), "chưa tắt giải mã GPU của trình phát"


def _check_app_icon():
    """12262026 The icon files are in the build and Qt can read the one of this system."""
    from app.core.app_icon import install_app_icon
    app = QApplication.instance()
    install_app_icon(app)
    if sys.platform != "darwin":  # 12262026 macOS takes the icon from the bundle
        assert not app.windowIcon().pixmap(32, 32).isNull(), "app icon not readable"


def _check_render():
    """12262026 Project > Render: blur, texts, subtitles, cut and speed in one FFmpeg run, in a folder with accents."""
    from PyQt6.QtGui import QImage
    from app.services import keyframe_service as kf, render_service, render_worker, speed_service, subtitle_service
    with tempfile.TemporaryDirectory(prefix="kiểm thử ") as folder:
        source, output = os.path.join(folder, "nguồn.mp4"), os.path.join(folder, "kết quả.mp4")
        subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=10:duration=3",
                        "-f", "lavfi", "-i", "sine=duration=3", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", source],
                       capture_output=True, check=True)
        geometry = render_service.Geometry((320, 180), (40, 20, 200, 120), (640, 360), "Rotate 90°")
        mark = QImage(*geometry.output, QImage.Format.Format_ARGB32_Premultiplied)
        mark.fill(0x40FF0000)
        text = kf.new_text_layer(0, 60, 60, dict(kf.TEXT_STATIC_DEFAULTS))
        plan = render_service.RenderPlan(
            source, output, geometry, watermark=mark, layers=[text, kf.new_pixelate_layer(0, (50, 30, 40, 40))],
            filters=dict(face_blur_enabled=True, face_blur_pct=0.0, face_blur_type="Square", face_blur_image_path=None,
                         face_blur_style="Gaussian", face_blur_strength=15, bg_blur_enabled=True, bg_blur_strength=15),
            subtitles=subtitle_service.SubtitleOptions([subtitle_service.SubtitleLine(0, 3, "Xin chào")]),
            segments=[(0, 1), (2, 3)], speed=speed_service.SpeedOptions(2.0))
        worker, results = render_worker.RenderWorker(plan), []
        worker.finished_signal.connect(lambda ok, result: results.append((ok, result)))
        worker.run()
        assert results and results[0][0], f"render: {results}"
        size = subtitle_service.probe(output)
        assert (size.width, size.height) == (240, 400) and abs(size.duration - 1) < 0.2, size


def _check_ui():
    assert QFontDatabase.addApplicationFont(DEFAULT_FONT_PATH) != -1, "không nạp được font"
    window = MainWindow()
    window.show()
    QApplication.processEvents()
    window.close()


def _check_ui_v2():
    """12212026 The v2 window (menu bar, page bar, shared player) must build and switch pages in the packaged app."""
    from app.ui_v2.main_window_v2 import MainWindowV2
    window = MainWindowV2()
    window.show()
    QApplication.processEvents()
    for index in range(window.tabs.count()):
        window.page_buttons[index].click()
        QApplication.processEvents()
    assert window.engine.player is not None
    # 12222026 All seven pages are v2 pages: a missing module in the package would leave a v1 page behind
    for index in range(window.tabs.count()):
        assert type(window.tabs.widget(index)).__module__.startswith("app.ui_v2"), index
    window.close()


def _check_auto_caption():
    """
    12102026 The speech libraries must work inside the packaged app. With MINILOSSLESS_SMOKE_MODEL set to a
    faster-whisper model folder, a real recognition runs too, from a model path with accented characters.
    """
    import ctranslate2
    from faster_whisper import WhisperModel
    from faster_whisper.audio import decode_audio
    from faster_whisper.vad import get_speech_timestamps

    assert ctranslate2.get_supported_compute_types("cpu")
    with tempfile.TemporaryDirectory(prefix="phụ đề ") as folder:
        source = os.path.join(folder, "âm thanh.mp4")
        subprocess.run(
            [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "sine=frequency=300:duration=3", "-c:a", "aac", source],
            capture_output=True, check=True,
        )
        audio = decode_audio(source, sampling_rate=transcribe_service.SAMPLE_RATE)
        assert len(audio) > 0
        get_speech_timestamps(audio)  # loads the VAD model shipped inside faster_whisper

        model_source = os.environ.get("MINILOSSLESS_SMOKE_MODEL")
        if not model_source:
            return
        # 12102026 HTTPS to the release from inside the packaged app (every file but the big model.bin)
        model_download_service.download_model(
            os.path.join(folder, "tải về"), files=model_download_service.FILES[:-1])

        model_dir = os.path.join(folder, "mô hình")
        shutil.copytree(model_source, model_dir)
        assert transcribe_service.is_model_ready(model_dir), "model folder is incomplete"

        # 12102026 The VAD filter would drop the tone, so one direct run makes sure the model really decodes
        model = WhisperModel(model_dir, device="cpu", compute_type="int8")
        segments, _info = model.transcribe(audio, language="vi", word_timestamps=True, vad_filter=False)
        list(segments)
        del model

        # 12102026 The same way the app does it: in the worker thread, with the UI libraries already loaded
        results = []
        worker = TranscribeWorker(source, model_dir)
        worker.finished_signal.connect(lambda ok, result: results.append((ok, result)))
        worker.start()
        assert worker.wait(240000), "speech recognition did not finish"
        QApplication.processEvents()
        assert results, "the worker reported nothing"
        ok, result = results[0]
        assert ok or result == transcribe_service.no_speech_message(), result


def _check_av1_preview():
    """12102026 An AV1 video gets an H.264 copy for the players, made with the bundled FFmpeg."""
    with tempfile.TemporaryDirectory(prefix="xem trước ") as folder:
        source = os.path.join(folder, "nguồn av1.mp4")
        subprocess.run(
            [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=1",
             "-pix_fmt", "yuv420p", "-c:v", "libsvtav1", source],
            capture_output=True, check=True,
        )
        assert preview_service.needs_preview(source)
        preview = preview_service.build_preview(source)
        assert not preview_service.needs_preview(preview)
        os.remove(preview)


CHECKS = [
    ("ffmpeg", _check_bundled_ffmpeg),
    ("qt runtime", _check_qt_runtime),
    ("app icon", _check_app_icon),
    ("cut+probe", _check_cut_and_probe),
    ("loudness+stabilize", _check_media_tools),
    ("models", _check_models),
    ("mediapipe", _check_mediapipe),
    ("vad", VADDetector),
    ("render gộp nhiều tab", _check_render),
    ("ui", _check_ui),
    ("ui v2", _check_ui_v2),
    ("av1 preview", _check_av1_preview),
    ("auto caption", _check_auto_caption),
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
