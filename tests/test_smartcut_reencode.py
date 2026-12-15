# Author: Banh Vinh (@apacheservices68)
"""SmartCut re-encodes the part next to a keyframe with the same codec as the source (a webm cannot hold H.264)."""
import pytest

from app.core import keyframes_helper as kh


@pytest.mark.parametrize("codec, encoder", [
    ("h264", "libx264"), ("hevc", "libx265"), ("vp9", "libvpx-vp9"), ("vp8", "libvpx"), ("av1", "libsvtav1"),
])
def test_reencode_uses_the_source_codec_at_the_source_bitrate(codec, encoder):
    args = kh.reencode_video_args(codec, "4000k")
    assert args[args.index("-c:v") + 1] == encoder
    assert args[args.index("-b:v") + 1] == "4000k"


def test_only_h264_gets_the_h264_profile():
    assert "-profile:v" in kh.reencode_video_args("h264", "4000k")
    for codec in ("av1", "vp9", "vp8", "hevc"):
        assert "-profile:v" not in kh.reencode_video_args(codec, "4000k")


@pytest.mark.parametrize("codec", ["mpeg4", "prores", "unknown", ""])
def test_other_codecs_keep_the_old_h264_behaviour(codec):
    args = kh.reencode_video_args(codec, "4000k")
    assert args[args.index("-c:v") + 1] == "libx264" and "-profile:v" in args


def test_encode_subpart_of_an_av1_webm_does_not_use_h264(monkeypatch):
    calls = []
    monkeypatch.setattr(kh, "get_ffmpeg_path", lambda: "/fake/ffmpeg")
    monkeypatch.setattr(kh, "get_origin_bitrate", lambda p: "1717k")
    monkeypatch.setattr(kh, "get_origin_tbn_fps", lambda p: ["30/1", "1000"])
    monkeypatch.setattr(kh, "get_video_codec", lambda p: "av1")
    monkeypatch.setattr(kh.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    kh.encode_subpart("in.webm", 0.0, 1.967, "out.webm")
    cmd = calls[0]
    assert cmd[cmd.index("-c:v") + 1] == "libsvtav1" and "libx264" not in cmd and "-profile:v" not in cmd
    assert cmd[cmd.index("-c:a") + 1] == "copy" and cmd[-1] == "out.webm"
