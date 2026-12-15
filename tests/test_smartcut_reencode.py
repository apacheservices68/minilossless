# Author: Banh Vinh (@apacheservices68)
"""SmartCut: a webm part is re-encoded with the source codec (webm cannot hold H.264); every other output keeps the
exact command it always had (iPhone .mov, Android .mp4, mkv...)."""
import pytest

from app.core import keyframes_helper as kh


@pytest.mark.parametrize("codec, encoder", [("vp9", "libvpx-vp9"), ("vp8", "libvpx"), ("av1", "libsvtav1")])
def test_webm_reencode_uses_the_source_codec_at_the_source_bitrate(codec, encoder):
    args = kh.reencode_video_args(codec, "4000k")
    assert args[args.index("-c:v") + 1] == encoder
    assert args[args.index("-b:v") + 1] == "4000k" and "-profile:v" not in args


@pytest.mark.parametrize("codec", ["h264", "hevc", "unknown", ""])
def test_webm_reencode_falls_back_to_vp9_for_codecs_webm_cannot_hold(codec):
    args = kh.reencode_video_args(codec, "4000k")
    assert args[args.index("-c:v") + 1] == "libvpx-vp9"


def _encode(monkeypatch, source_codec, output):
    calls = []
    monkeypatch.setattr(kh, "get_ffmpeg_path", lambda: "/fake/ffmpeg")
    monkeypatch.setattr(kh, "get_origin_bitrate", lambda p: "4000k")
    monkeypatch.setattr(kh, "get_origin_tbn_fps", lambda p: ["30/1", "1000"])
    monkeypatch.setattr(kh, "get_video_codec", lambda p: source_codec)
    monkeypatch.setattr(kh.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    kh.encode_subpart("in" + output[output.rindex("."):], 1.5, 2.25, output)
    return calls[0]


# 15122026 The command as it was before webm support, written out literally: it must not change for any other output
_LEGACY = ["/fake/ffmpeg", "-hide_banner", "-y", "-ss", "1.50000", "-i", "{input}", "-ss", "0", "-t", "2.25000",
           "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-b:v", "4000k", "-c:a", "copy", "-profile:v", "high",
           "-avoid_negative_ts", "make_zero", "-ignore_unknown", "-video_track_timescale", "1000", "-r", "30/1",
           "{output}"]


@pytest.mark.parametrize("output", ["out.mp4", "out.mov", "out.m4v", "out.mkv", "OUT.MOV"])
@pytest.mark.parametrize("source_codec", ["h264", "hevc", "av1", "vp9", "prores", "mpeg4", "unknown"])
def test_non_webm_outputs_keep_the_exact_legacy_command(monkeypatch, output, source_codec):
    cmd = _encode(monkeypatch, source_codec, output)
    ext = output[output.rindex("."):]
    assert cmd == [a.format(input="in" + ext, output=output) for a in _LEGACY]


def test_webm_output_does_not_use_h264(monkeypatch):
    cmd = _encode(monkeypatch, "av1", "out.webm")
    assert cmd[cmd.index("-c:v") + 1] == "libsvtav1" and "libx264" not in cmd and "-profile:v" not in cmd
    assert cmd[cmd.index("-c:a") + 1] == "copy" and cmd[-1] == "out.webm"
