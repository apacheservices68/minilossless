# Author: Banh Vinh (@apacheservices68)
"""12272026 Nothing that changes the result may fail in silence."""
import ast
from pathlib import Path

import cv2
import numpy as np
import pytest

import app.core.keyframes_helper as keyframes_helper
from app.ai import detectors, pipeline
from app.ai.vad_detector import VADDetector
from app.core import output_check, problems
from app.core.process_control import Job, JobCancelled
from app.services import ffmpeg_service, util_service
from app.services.crop_service import CropService
from app.ui import main_window
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import wait_until

APP = Path(problems.__file__).parents[1]


@pytest.fixture
def said(monkeypatch):
    messages = []
    monkeypatch.setattr(output_check, "warn", messages.append)
    return messages


@pytest.mark.parametrize("blur", ["face_blur_enabled", "bg_blur_enabled"])
def test_no_model_is_an_error_and_not_a_video_without_blur(tmp_path, monkeypatch, blur):
    monkeypatch.setattr(ffmpeg_service, "get_face_detector", lambda: None)
    monkeypatch.setattr(ffmpeg_service, "get_selfie_segmenter", lambda: None)
    with pytest.raises(RuntimeError, match="model is missing"):
        ffmpeg_service.process_video_ai("in.mp4", str(tmp_path / "out.mp4"), **{blur: True})


def test_a_face_is_blurred_when_the_picture_over_it_cannot_be_read(tmp_path, monkeypatch):
    picture = tmp_path / "cat.png"
    picture.write_bytes(b"not a picture")
    monkeypatch.setattr(pipeline, "detect_faces", lambda detector, frame: [(40, 40, 60, 60)])
    frame = np.random.default_rng(1).integers(0, 255, (160, 160, 3), np.uint8)
    options = dict(face_blur_enabled=True, face_blur_pct=0.0, face_blur_style="Gaussian", face_blur_strength=31,
                   bg_blur_enabled=False, bg_blur_strength=0)
    shown = pipeline.AIPipeline(detector=object()).process_frame(
        frame, face_blur_type="Image", face_blur_image_path=str(picture), **options)
    square = pipeline.AIPipeline(detector=object()).process_frame(
        frame, face_blur_type="Square", face_blur_image_path="", **options)
    assert np.array_equal(shown, square) and not np.array_equal(shown[45:95, 45:95], frame[45:95, 45:95])
    cv2.imwrite(str(picture), np.full((20, 20, 3), 77, np.uint8))
    shown = pipeline.AIPipeline(detector=object()).process_frame(
        frame, face_blur_type="Image", face_blur_image_path=str(picture), **options)
    assert (shown[45:95, 45:95] == 77).all()


def test_a_missing_second_face_model_is_told(said, monkeypatch):
    monkeypatch.setattr(detectors, "_onnx_face_detector", lambda: None)
    monkeypatch.setattr(detectors, "YUNET_MODEL_PATH", "/nowhere")
    detector = detectors.get_face_detector()
    if detector is None:
        pytest.skip("the models are not downloaded")
    detector.close()
    assert len(said) == 1 and "may not be blurred" in said[0]


def test_sound_that_cannot_be_read_is_not_silence(tmp_path):
    path = tmp_path / "a.wav"
    path.write_bytes(b"not a sound")
    with pytest.raises(RuntimeError, match="Cannot read the sound"):
        VADDetector.__new__(VADDetector).find_speech_intervals(str(path), 0.5)


def test_keyframes_that_cannot_be_read_are_told_unless_the_job_was_cancelled(tmp_path, said):
    path = tmp_path / "bad.mp4"
    path.write_bytes(b"not a video")
    assert keyframes_helper.get_video_keyframes(str(path)) == [] and len(said) == 1
    job = Job()
    with pytest.raises(JobCancelled), job.running():
        job.cancel()
        keyframes_helper.get_video_keyframes(str(path))
    assert len(said) == 1


def test_an_unknown_bitrate_is_told(tmp_path, said):
    path = tmp_path / "bad.mp4"
    path.write_bytes(b"not a video")
    tool = util_service.UtilService.__new__(util_service.UtilService)
    crop = CropService.__new__(CropService)
    tool.use_gpu = crop.use_gpu = False
    assert tool.build_rotate_command(str(path), "o.mp4", "Rotate 90°") and tool.build_resize_command(str(path), "o.mp4", 64, 64)
    assert crop.build_crop_command(str(path), "o.mp4", 0, 0, 10, 10)
    assert len(said) == 3 and all("bitrate" in text for text in said)


def test_a_warning_opens_the_log(app, monkeypatch):
    window = MainWindowV2()
    # Another test may have taken the listener away
    monkeypatch.setattr(output_check, "_listener", main_window._output_warning_relay().message.emit)
    assert not window.log_header.isChecked()
    problems.warn("Look at this")
    wait_until(lambda: window.log_header.isChecked())
    assert "[Warning] Look at this" in window.log_output.toPlainText()
    window.close_video()
    window.close()


def test_no_broad_handler_is_silent():
    """`except Exception` with nothing but `pass`, or a bare return: narrow it, or use app.core.problems."""
    silent = []
    for path in APP.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if isinstance(node, ast.ExceptHandler) and (node.type is None or getattr(node.type, "id", "") == "Exception"):
                if all(isinstance(line, (ast.Pass, ast.Return, ast.Continue, ast.Break)) for line in node.body):
                    silent.append(f"{path.name}:{node.lineno}")
    assert not silent
