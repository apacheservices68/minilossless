"""Chạy FFmpeg thật với đường dẫn kiểu Windows: có dấu, khoảng trắng, nháy đơn."""
import os
import shutil
import subprocess
from unittest.mock import MagicMock

import pytest

from app.core.constants import FACE_MODEL_PATH, SELFIE_MODEL_PATH
from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.core.helpers import get_media_info
from app.core.keyframes_helper import get_video_keyframes
from app.services import ffmpeg_service
from app.services.audio_worker import AudioWorker

pytestmark = pytest.mark.skipif(
    not (os.path.isfile(get_ffmpeg_path()) or shutil.which(get_ffmpeg_path())),
    reason="không có FFmpeg",
)

TITLE = "Tiêu đề tiếng Việt – Ảnh"


@pytest.fixture
def source(tmp_path):
    folder = tmp_path / "Thư mục của tôi (1)"
    folder.mkdir()
    path = folder / "video 'gốc' số 1.mp4"
    subprocess.run(
        [get_ffmpeg_path(), "-y",
         "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=3",
         "-f", "lavfi", "-i", "sine=duration=3",
         "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "10", "-c:a", "aac",
         "-metadata", f"title={TITLE}", "-shortest", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


def sibling(path, name):
    return os.path.join(os.path.dirname(path), name)


def test_probe_reads_unicode_metadata(source):
    info = ffmpeg_service.get_video_info(source)
    assert info["format"]["tags"]["title"] == TITLE
    assert get_media_info(source)["streams"]
    assert get_video_keyframes(source)


def test_cut_then_merge(source):
    first, second = sibling(source, "đoạn 1.mp4"), sibling(source, "đoạn 2.mp4")
    ffmpeg_service.cut_video(source, first, "00:00:00", "00:00:01", 1.0)
    ffmpeg_service.cut_video(source, second, "00:00:01", "00:00:02", 1.0)
    merged = sibling(source, "ghép lại.mp4")
    ffmpeg_service.merge_videos([first, second], merged)
    assert float(ffmpeg_service.get_video_info(merged)["format"]["duration"]) > 1.5


def test_smart_cut(source):
    output = sibling(source, "cắt chính xác.mp4")
    ffmpeg_service.cut_video(source, output, "00:00:00.500", "00:00:01.500", 1.0, is_smart_cut=True)
    assert os.path.getsize(output) > 0


def test_text_watermark(source):
    output = sibling(source, "đóng dấu.mp4")
    ffmpeg_service.watermark_video(source, output, "Bản quyền", "top_left")
    assert os.path.getsize(output) > 0


def test_audio_filter_script_export(source, tmp_path):
    output = sibling(source, "tắt tiếng.mp4")
    script = tmp_path / "filter.txt"
    script.write_text("[0:a]volume=0:enable='between(t,0,1)'[a]", encoding="utf-8")
    AudioWorker(source, output, {}).run_ffmpeg_export(str(script))
    assert os.path.getsize(output) > 0


def video_packets(path):
    result = subprocess.run(
        [get_ffprobe_path(), "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time",
         "-of", "csv=p=0", path],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return [float(line.strip(",")) for line in result.stdout.split()]


@pytest.mark.parametrize("start", ["00:00:00", "00:00:00.000"])
def test_lossless_cut_from_zero_keeps_first_gop(tmp_path, start):
    source, output = str(tmp_path / "gop.mp4"), str(tmp_path / "cut.mp4")
    subprocess.run(
        [get_ffmpeg_path(), "-y",
         "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=6",
         "-f", "lavfi", "-i", "sine=duration=6",
         "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "20", "-c:a", "aac", "-shortest", source],
        capture_output=True, check=True,
    )
    ffmpeg_service.cut_video(source, output, start, "00:00:05", 5.0)
    times = video_packets(output)
    assert min(times) < 0.5
    assert len(times) >= 50


@pytest.mark.skipif(
    not (os.path.isfile(FACE_MODEL_PATH) and os.path.isfile(SELFIE_MODEL_PATH)),
    reason="chưa tải model AI",
)
def test_ai_export_with_unicode_model_and_video_paths(source, mocker):
    for name, path in (("FACE_MODEL_PATH", FACE_MODEL_PATH), ("SELFIE_MODEL_PATH", SELFIE_MODEL_PATH)):
        copy = sibling(source, "mô hình " + os.path.basename(path))
        shutil.copyfile(path, copy)
        mocker.patch(f"app.ai.detectors.{name}", copy)
    output = sibling(source, "làm mờ.mp4")
    signals = MagicMock()

    ffmpeg_service.process_video_ai(
        input_video_path=source, output_video_path=output,
        face_blur_enabled=True, bg_blur_enabled=True, signals=signals,
    )

    success, message = signals.finished.emit.call_args[0]
    assert success, message
    assert os.path.getsize(output) > 0
