# Author: Banh Vinh (@apacheservices68)
"""Exact cut into a webm: VP8/VP9/AV1 video and Opus audio, never H.264/AAC (webm cannot hold them)."""
import pytest

from app.services import exact_cut_service as ecs


@pytest.fixture
def run(monkeypatch):
    calls = []
    monkeypatch.setattr(ecs, "get_ffmpeg_path", lambda: "/fake/ffmpeg")
    monkeypatch.setattr(ecs.subprocess, "run", lambda cmd, **kw: calls.append(cmd))

    def go(output, codec="av1", bitrate="1717k", tracks=None):
        monkeypatch.setattr(ecs, "get_video_codec", lambda p: codec)
        monkeypatch.setattr(ecs, "get_origin_bitrate", lambda p: bitrate)
        calls.clear()
        ecs.exact_cut("in.webm", output, "0", 2.0, tracks)
        return calls[0]
    return go


def test_webm_keeps_the_source_codec_and_bitrate_with_opus_audio(run):
    cmd = run("out.webm")
    assert cmd[cmd.index("-c:v") + 1] == "libsvtav1" and cmd[cmd.index("-c:a") + 1] == "libopus"
    assert cmd[cmd.index("-b:v") + 1] == "1717k"
    assert "libx264" not in cmd and "aac" not in cmd


@pytest.mark.parametrize("source, encoder", [("vp9", "libvpx-vp9"), ("vp8", "libvpx"), ("h264", "libvpx-vp9")])
def test_webm_encoder_follows_the_source_or_falls_back_to_vp9(run, source, encoder):
    cmd = run("out.webm", codec=source)
    assert cmd[cmd.index("-c:v") + 1] == encoder


def test_webm_with_selected_tracks_uses_per_stream_codecs(run):
    tracks = [{"index": 0, "codec_type": "video", "enabled": True}, {"index": 1, "codec_type": "audio", "enabled": True}]
    cmd = run("out.webm", tracks=tracks)
    assert cmd[cmd.index("-c:v:0") + 1] == "libsvtav1" and cmd[cmd.index("-c:a:1") + 1] == "libopus"
    assert "libx264" not in cmd and "aac" not in cmd


def test_webm_without_a_readable_bitrate_uses_a_quality_target(run):
    cmd = run("out.webm", codec="vp9", bitrate=None)
    assert cmd[cmd.index("-crf") + 1] == "26" and cmd[cmd.index("-b:v") + 1] == "0"


def test_other_containers_keep_the_old_h264_aac_command(run):
    cmd = run("out.mp4", codec="h264")
    assert cmd[cmd.index("-c:v") + 1] == "libx264" and cmd[cmd.index("-c:a") + 1] == "aac"
    assert "-b:v" not in cmd
