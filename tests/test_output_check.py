# Author: Banh Vinh (@apacheservices68)
import subprocess
from unittest.mock import patch

import pytest

from app.core import output_check
from app.core.ffmpeg_resolver import get_ffmpeg_path


def _make_video(path, seconds=2, audio=True):
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size=160x120:rate=10"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=duration={seconds}"]
    cmd += ["-pix_fmt", "yuv420p", "-shortest", str(path)]
    subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, check=True)


@pytest.fixture(autouse=True)
def _no_listener():
    output_check.set_listener(None)
    yield
    output_check.set_listener(None)


def test_truncation_markers_found():
    assert output_check.is_input_truncated("[mov] Premature EOF in file")
    assert output_check.is_input_truncated("Truncating packet of size 5000 to 120")
    assert not output_check.is_input_truncated("frame=  10 fps=0.0 q=-1.0 size=1kB")
    assert not output_check.is_input_truncated(None)


def test_missing_output_is_reported(tmp_path):
    problems = output_check.check_output(str(tmp_path / "nope.mp4"))
    assert len(problems) == 1


def test_good_file_has_no_problems(tmp_path):
    video = tmp_path / "ok.mp4"
    _make_video(video)
    assert output_check.check_output(str(video), expected_duration=2.0, source_path=str(video), check_audio=True) == []


def test_short_file_is_reported(tmp_path):
    video = tmp_path / "short.mp4"
    _make_video(video, seconds=2)
    problems = output_check.check_output(str(video), expected_duration=10.0)
    assert len(problems) == 1 and "expected" in problems[0]


def test_longer_file_is_fine(tmp_path):
    video = tmp_path / "long.mp4"
    _make_video(video, seconds=3)
    assert output_check.check_output(str(video), expected_duration=2.0) == []


def test_missing_audio_is_reported_only_when_source_has_audio(tmp_path):
    with_audio = tmp_path / "a.mp4"
    silent = tmp_path / "s.mp4"
    _make_video(with_audio)
    _make_video(silent, audio=False)
    assert len(output_check.check_output(str(silent), source_path=str(with_audio), check_audio=True)) == 1
    assert output_check.check_output(str(silent), source_path=str(silent), check_audio=True) == []


def test_report_sends_to_listener_and_truncation_is_flagged(tmp_path):
    video = tmp_path / "ok.mp4"
    _make_video(video)
    seen = []
    output_check.set_listener(seen.append)
    problems = output_check.report_output(str(video), stderr="Truncating packet of size 5 to 1")
    assert len(problems) == 1 and len(seen) == 1 and seen[0].startswith("[Warning]")


def test_report_never_raises():
    with patch.object(output_check, "check_output", side_effect=RuntimeError("boom")):
        assert output_check.report_output("x.mp4") == []
