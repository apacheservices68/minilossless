# Author: Banh Vinh (@apacheservices68)
"""AV1 videos get an H.264 copy for the players; processing keeps the original."""
import subprocess

import pytest
from PyQt6.QtCore import QUrl

from app.core.media_info import first_stream, read
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import preview_service as pv
from app.ui.components.preview_dialog import prepare_preview
from app.ui.components.safe_media_player import SafeMediaPlayer


def make_video(path, codec):
    done = subprocess.run(
        [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=2",
         "-f", "lavfi", "-i", "sine=duration=2", "-shortest", "-pix_fmt", "yuv420p", "-c:v", codec, str(path)],
        capture_output=True)
    if done.returncode != 0:
        pytest.skip(f"this FFmpeg cannot encode {codec}")
    return str(path)


@pytest.fixture(autouse=True)
def no_registered_previews(monkeypatch):
    monkeypatch.setattr(pv, "_previews", {})


def test_only_av1_needs_a_preview(tmp_path):
    assert pv.needs_preview(make_video(tmp_path / "a.mp4", "libsvtav1"))
    assert not pv.needs_preview(make_video(tmp_path / "h.mp4", "libx264"))
    assert not pv.needs_preview(str(tmp_path / "missing.mp4"))


def test_preview_keeps_size_and_is_reused(tmp_path):
    source = make_video(tmp_path / "video có dấu.mp4", "libsvtav1")
    preview = pv.build_preview(source)
    video = first_stream(read(preview), "video")
    assert (video["codec_name"], video["width"], video["height"]) == ("h264", 160, 90)
    assert pv.build_preview(source) == preview
    assert pv.playback_path(source) == source  # not used until it is registered
    pv.use_preview(source, preview)
    assert pv.playback_path(source) == preview


def test_cancel_leaves_no_file(tmp_path):
    source = make_video(tmp_path / "a.mp4", "libsvtav1")
    with pytest.raises(pv.PreviewCancelled):
        pv.build_preview(source, is_cancelled=lambda: True)
    assert not list((tmp_path.parent).glob("**/*.part.mp4"))
    assert not pv.os.path.exists(pv.preview_file(source))


def test_dialog_makes_the_copy_and_the_player_opens_it(app, tmp_path):
    source = make_video(tmp_path / "a.mp4", "libsvtav1")
    messages = []
    prepare_preview(None, source, messages.append)
    assert pv.playback_path(source) != source and "original file" in messages[-1]
    player = SafeMediaPlayer()
    player.setSource(QUrl.fromLocalFile(source))
    app.processEvents()
    assert player.source().toLocalFile() == pv.playback_path(source).replace("\\", "/")
    player.setSource(QUrl())
    app.processEvents()


def test_preview_keeps_the_source_bitrate_and_copies_the_audio(tmp_path, monkeypatch):
    source = make_video(tmp_path / "a.mp4", "libsvtav1")
    commands, real = [], pv.subprocess.Popen
    monkeypatch.setattr(pv.subprocess, "Popen", lambda cmd, **kw: commands.append(cmd) or real(cmd, **kw))
    pv.build_preview(source)
    cmd = commands[-1]
    assert cmd[cmd.index("-b:v") + 1] == str(pv.get_source_streams(source)[0])
    assert cmd[cmd.index("-c:a") + 1] == "copy" and "-crf" not in cmd
