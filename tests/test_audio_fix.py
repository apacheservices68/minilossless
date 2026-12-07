# Author: Banh Vinh (@apacheservices68)
"""Audio Fix: a silent video gets an audio track so Telegram does not make it a GIF."""
import json
import subprocess

import pytest
from app.ui.components.safe_media_player import SafeMediaPlayer

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.services import audio_fix_service as svc
from tests.helpers import needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg


def run_ffmpeg(*args):
    subprocess.run([get_ffmpeg_path(), "-y", *args], capture_output=True, check=True)


@pytest.fixture
def silent_video(tmp_path):
    path = tmp_path / "clip.mp4"
    run_ffmpeg("-f", "lavfi", "-i", "testsrc=size=320x180:rate=10:duration=4", "-pix_fmt", "yuv420p",
               "-c:v", "libx264", "-g", "5", str(path))
    return str(path)


def make_audio(tmp_path, seconds, name="a.wav"):
    path = tmp_path / name
    run_ffmpeg("-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", str(path))
    return str(path)


def streams(path):
    out = subprocess.run([get_ffprobe_path(), "-v", "quiet", "-print_format", "json", "-show_streams",
                          "-show_format", path], capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    kinds = [s["codec_type"] for s in data["streams"]]
    return kinds, float(data["format"]["duration"])


def run_worker(app, worker):
    done = []
    worker.finished_signal.connect(lambda ok, msg: done.append((ok, msg)))
    worker.start()
    wait_until(lambda: done, timeout=30)
    worker.wait()
    return done[0]


def test_unique_output_path(tmp_path):
    video = str(tmp_path / "clip.mp4")
    assert svc.unique_output_path(video, svc.MODE_PREVENT_GIF).endswith("clip_nogif.mp4")
    assert svc.unique_output_path(video, svc.MODE_REPLACE_AUDIO).endswith("clip_audio.mp4")
    (tmp_path / "clip_nogif.mp4").write_text("x")
    assert svc.unique_output_path(video, svc.MODE_PREVENT_GIF).endswith("clip_nogif_2.mp4")


def test_prevent_gif_command_uses_silence_source():
    cmd = svc.build_command("in.mp4", "out.mp4", svc.MODE_PREVENT_GIF)
    assert svc.SILENCE_SOURCE in cmd and "copy" in cmd


def test_replace_requires_audio():
    with pytest.raises(ValueError):
        svc.build_command("in.mp4", "out.mp4", svc.MODE_REPLACE_AUDIO)


def test_prevent_gif_adds_audio(app, silent_video):
    ok, output = run_worker(app, svc.AudioFixWorker(silent_video, svc.MODE_PREVENT_GIF))
    assert ok
    kinds, duration = streams(output)
    assert "audio" in kinds and "video" in kinds
    assert abs(duration - 4) < 0.5


def test_short_audio_is_looped(app, tmp_path, silent_video):
    audio = make_audio(tmp_path, 1)
    ok, output = run_worker(app, svc.AudioFixWorker(silent_video, svc.MODE_REPLACE_AUDIO, audio))
    assert ok
    kinds, duration = streams(output)
    assert "audio" in kinds and abs(duration - 4) < 0.5


def test_long_audio_is_cut_to_video(app, tmp_path, silent_video):
    audio = make_audio(tmp_path, 10)
    ok, output = run_worker(app, svc.AudioFixWorker(silent_video, svc.MODE_REPLACE_AUDIO, audio))
    assert ok and abs(streams(output)[1] - 4) < 0.5


def test_cancel_removes_partial_output(app, silent_video):
    worker = svc.AudioFixWorker(silent_video, svc.MODE_PREVENT_GIF)
    worker.cancel()
    ok, _message = run_worker(app, worker)
    assert not ok


def test_tab_runs_fix_and_keeps_job_tracked(app, tmp_path, silent_video, monkeypatch):
    from app.ui.main_window import MainWindow
    from app.core import user_cache
    monkeypatch.setattr(SafeMediaPlayer, "setSource", lambda player, url: None)
    user_cache.save_delete_choice(False, False)
    window = MainWindow()
    try:
        window.audio_tab.video_path = silent_video
        window.audio_tab.start_audio_fix()
        assert window.audio_tab.audio_fix_worker in window.running_jobs()
        assert not window.audio_tab.audio_fix.btn_run.isEnabled()
        wait_until(lambda: window.audio_tab.audio_fix.btn_run.isEnabled(), timeout=30)
        assert (tmp_path / "clip_nogif.mp4").exists()
    finally:
        window.reset_workspace()
        user_cache.clear_delete_choice()
