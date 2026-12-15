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


# 15122026 The commands as they were before webm support (taken from the original code), written out literally:
# they must not change for any other output, whatever the source codec is
_LEGACY_PLAIN = ["/fake/ffmpeg", "-y", "-ss", "00:00:01.000", "-i", "{input}", "-t", "3.000",
                 "-vf", "setpts=PTS-STARTPTS", "-af", "asetpts=PTS-STARTPTS", "-pix_fmt", "yuv420p",
                 "-c:v", "libx264", "-c:a", "aac", "{output}"]
_LEGACY_TRACKS = ["/fake/ffmpeg", "-y", "-ss", "00:00:01.000", "-i", "{input}", "-t", "3.000",
                  "-vf", "setpts=PTS-STARTPTS", "-af", "asetpts=PTS-STARTPTS", "-pix_fmt", "yuv420p",
                  "-c:v:0", "libx264", "-c:a:1", "aac", "-map", "0:0", "-map", "0:1", "{output}"]


@pytest.mark.parametrize("ext", [".mp4", ".mov", ".m4v", ".mkv"])
@pytest.mark.parametrize("codec", ["h264", "hevc", "av1", "vp9", "prores"])
def test_non_webm_outputs_keep_the_exact_legacy_command(monkeypatch, ext, codec):
    calls = []
    monkeypatch.setattr(ecs, "get_ffmpeg_path", lambda: "/fake/ffmpeg")
    monkeypatch.setattr(ecs.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    monkeypatch.setattr(ecs, "get_video_codec", lambda p: codec)
    monkeypatch.setattr(ecs, "get_origin_bitrate", lambda p: "4000k")
    ecs.exact_cut("in" + ext, "out" + ext, "00:00:01.000", 3.0)
    assert calls[0] == [a.format(input="in" + ext, output="out" + ext) for a in _LEGACY_PLAIN]
    tracks = [{"index": 0, "codec_type": "video", "enabled": True}, {"index": 1, "codec_type": "audio", "enabled": True}]
    ecs.exact_cut("in" + ext, "out" + ext, "00:00:01.000", 3.0, tracks)
    assert calls[1] == [a.format(input="in" + ext, output="out" + ext) for a in _LEGACY_TRACKS]
