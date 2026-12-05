# Author: Banh Vinh (@apacheservices68)
from app.core.ffmpeg_config import build_track_args, get_ffmpeg_cut_cmd, get_ffmpeg_merge_cmd
from app.core.keyframes_helper import select_smart_cut_tracks

TRACKS = [
    {"index": 0, "codec_type": "video", "enabled": True},
    {"index": 1, "codec_type": "audio", "enabled": False},
    {"index": 2, "codec_type": "data", "enabled": True},
]


def test_disabled_audio_is_not_mapped():
    cmd = get_ffmpeg_cut_cmd("in.mov", "out.mov", "0", "1", TRACKS)
    assert "0:0" in cmd and "0:1" not in cmd


def test_no_audio_codec_drops_audio_but_keeps_video():
    cmd = get_ffmpeg_cut_cmd("in.mp4", "out.mp4", "0", "1", None, None)
    assert "-an" in cmd and "-vn" not in cmd


def test_removed_metadata_key_is_cleared():
    track = {"index": 0, "tags": {"language": "vie"}, "original_tags": {"language": "und", "title": "x"}}
    args = build_track_args([track])
    assert "language=vie" in args and "title=" in args


def test_smart_cut_selects_enabled_video_and_audio_only():
    assert [t["index"] for t in select_smart_cut_tracks(TRACKS)] == [0]


def test_merge_can_discard_audio():
    cmd = get_ffmpeg_merge_cmd("list.txt", "out.mp4", discard_audio=True)
    assert "-an" in cmd and "0:a?" not in cmd
