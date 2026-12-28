# Author: Banh Vinh (@apacheservices68)
"""12272026 Every tool reads a file through app.core.media_info and gets the same answer."""
import re
import subprocess
from pathlib import Path

import pytest

from app.core import media_info, output_check
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.helpers import get_media_info, get_origin_bitrate, get_origin_tbn_fps, get_source_streams
from app.services import ffmpeg_service, track_metadata_service
from app.services.util_service import UtilService
from tests.helpers import needs_ffmpeg

APP = Path(media_info.__file__).parents[1]


@pytest.fixture(scope="module")
def videos(tmp_path_factory):
    folder = tmp_path_factory.mktemp("media")
    first = folder / "a.mp4"
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:r=25:d=2",
                    "-f", "lavfi", "-i", "sine=d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-b:a", "192k", str(first)], check=True)
    for name in ("a.mkv", "a.ts"):
        subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-i", str(first), "-c", "copy", str(folder / name)], check=True)
    return folder


@needs_ffmpeg
@pytest.mark.parametrize("name", ["a.mp4", "a.mkv", "a.ts"])
def test_all_readers_agree(videos, name):
    path = str(videos / name)
    info = media_info.read(path)
    assert get_media_info(path) == ffmpeg_service.get_video_info(path) == track_metadata_service.get_streams(path) == info
    assert output_check._probe(path) == info and float(info["format"]["duration"]) == pytest.approx(2, abs=0.2)
    bitrate, codecs = get_source_streams(path)
    assert bitrate > 0 and codecs == ["aac"]
    assert int(media_info.first_stream(info, "video")["bit_rate"]) == bitrate
    assert get_origin_bitrate(path) == f"{bitrate // 1000}k"


@needs_ffmpeg
def test_rotate_takes_the_bitrate_of_the_picture_not_of_the_whole_file(videos):
    path = str(videos / "a.mp4")
    service = UtilService.__new__(UtilService)
    service.use_gpu = False
    command = service.build_rotate_command(path, "out.mp4", "Rotate 90°")
    assert command[command.index("-b:v") + 1] == get_origin_bitrate(path)


def test_a_file_that_cannot_be_read(tmp_path):
    path = tmp_path / "bad.mp4"
    path.write_bytes(b"not a video")
    with pytest.raises(media_info.READ_ERRORS):
        media_info.read(str(path))
    assert get_media_info(str(path)) == {"streams": []} and ffmpeg_service.get_video_info(str(path)) == {}
    assert get_source_streams(str(path)) == (0, [])


def test_no_other_module_reads_streams_with_ffprobe():
    """keyframes_helper asks for packets, which is another question; fps_service only checks ffprobe on the PATH."""
    found = [path.name for path in APP.rglob("*.py") if re.search(r"-show_streams|ffmpeg\.probe\(", path.read_text("utf-8"))]
    assert sorted(found) == ["fps_service.py", "media_info.py"]


@pytest.mark.parametrize("average,real,wanted", [
    ("30000/1001", "30/1", "30000/1001"), ("0/0", "25/1", "25/1"), ("0/0", "0/0", "60/1"), (None, None, "60/1"),
    ("0/1", "24/1", "24/1"), ("100/1", "0/0", "100/1")])
def test_a_rate_ffprobe_does_not_know_is_never_passed_on(monkeypatch, average, real, wanted):
    stream = {"codec_type": "video", "avg_frame_rate": average, "r_frame_rate": real, "time_base": "1/90000"}
    monkeypatch.setattr("app.core.helpers.get_media_info", lambda _path: {"streams": [stream]})
    assert get_origin_tbn_fps("in.mp4") == [wanted, "90000"]
