# Author: Banh Vinh (@apacheservices68)
"""12272026 Exports keep the bitrate of the source: the picture of MKV files, and the sound of the audio tools."""
import subprocess
from unittest.mock import MagicMock

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.helpers import get_media_info, get_origin_bitrate
from app.services import audio_fix_service, audio_worker, volume_service
from app.services.loudness_service import source_audio_params
from app.services.util_service import UtilService
from tests.helpers import needs_ffmpeg

pytestmark = needs_ffmpeg


def make(path, *codec):
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=3",
                    "-f", "lavfi", "-i", "anoisesrc=duration=3:sample_rate=48000", "-ac", "2", "-pix_fmt", "yuv420p",
                    "-c:v", "libx264", "-preset", "ultrafast", "-b:v", "1500k", *codec, str(path)],
                   capture_output=True, check=True)
    return str(path)


def test_the_picture_of_an_mkv(tmp_path):
    path = make(tmp_path / "clip.mkv", "-c:a", "aac", "-b:a", "128k")
    bitrate = int(get_origin_bitrate(path).rstrip("k"))
    assert 700 < bitrate < 2500
    assert int(get_media_info(path)["streams"][0]["bit_rate"]) // 1000 == bitrate
    command = [str(part) for part in UtilService().build_rotate_command(path, "out.mkv", "Rotate 90°")]
    assert f"{bitrate}k" in command and "0k" not in command


def test_a_file_without_a_picture_has_no_bitrate(tmp_path):
    assert get_origin_bitrate(str(tmp_path / "missing.mp4")) is None


@pytest.mark.parametrize("tool", ["volume", "mute", "replace"])
def test_the_sound_keeps_its_bitrate(app, tmp_path, tool):
    path = make(tmp_path / "clip.mp4", "-c:a", "aac", "-b:a", "256k")
    if tool == "volume":
        worker = volume_service.VolumeWorker(path, 3)
        worker.run()
    elif tool == "mute":
        worker = audio_worker.AudioWorker(path, str(tmp_path / "out.mp4"), {"segments": [{"start": 0.1, "end": 0.2}]})
        worker.audio_service = MagicMock()
        worker.audio_service.generate_mute_filter_from_segments.return_value = "volume=0:enable='between(t,0.1,0.2)'"
        worker.run()
    else:
        worker = audio_fix_service.AudioFixWorker(path, audio_fix_service.MODE_REPLACE_AUDIO, path)
        worker.run()
    source, result = source_audio_params(path)[1], source_audio_params(worker.output_path)[1]
    assert result == pytest.approx(source, rel=0.12)
