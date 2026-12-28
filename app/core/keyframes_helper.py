# Author: Banh Vinh (@apacheservices68)
import subprocess
import json
import os
from app.core import problems
from app.core.constants import FFMPEG_COMMANDS, FFMPEG_FLAGS, FFPROBE_FLAGS, VIDEO_CODECS
from app.core.ffmpeg_config import FFMPEG_CONFIGS, build_track_args
from app.core.ffmpeg_resolver import get_ffprobe_path, get_ffmpeg_path
from app.core.helpers import get_origin_bitrate, get_origin_tbn_fps, get_video_codec
from app.core.i18n import _
from app.core.process_control import check_current

def is_iphone_or_hevc(input_path: str) -> bool:
    """Check whether the file is .mov or its video codec is HEVC/H.265."""
    ext = os.path.splitext(input_path)[1].lower()
    if ext == ".mov":
        return True

    return get_video_codec(input_path).lower() in ("hevc", "h265")

def build_keyframe_probe_cmd(input_path: str) -> list[str]:
    ffprobe_path = get_ffprobe_path() or "ffprobe"
    return [
        ffprobe_path,
        "-v", "error",
        FFPROBE_FLAGS.SELECT_STREAMS_VIDEO, "v:0",
        FFPROBE_FLAGS.SHOW_PACKETS,
        FFPROBE_FLAGS.SHOW_ENTRIES, "packet=pts_time,flags:format=start_time",
        FFPROBE_FLAGS.OF_JSON, "json",
        input_path
    ]

def parse_keyframes(probe_json: str, from_file_start: bool = False) -> list[float]:
    """Keyframe PTS (seconds); with from_file_start=True they are relative to the file start, like the player."""
    data = json.loads(probe_json)
    offset = 0.0
    if from_file_start:
        try:
            offset = float(data.get("format", {}).get("start_time", 0))
        except ValueError:
            pass
    keyframes = []
    for pkt in data.get("packets", []):
        if "K" in pkt.get("flags", "") and pkt.get("pts_time") is not None:
            try:
                keyframes.append(float(pkt["pts_time"]) - offset)
            except ValueError:
                continue
    keyframes.sort()
    return keyframes

def get_video_keyframes(input_path: str) -> list[float]:
    """Get the keyframe PTS timestamps using ffprobe."""
    try:
        result = subprocess.run(build_keyframe_probe_cmd(input_path), capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        return parse_keyframes(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        check_current()  # a cancelled job killed ffprobe: nothing to report
        problems.warn(_("The keyframes of this video cannot be read: the cut parts are encoded again instead of copied."), e)
        return []

# 12272026 A re-encoded head shorter than one audio packet (23 ms for AAC at 44.1 kHz) can hold no sound at all, and then
# 12272026 the joined segment has none either. It is at most one or two pictures, so the segment begins at the keyframe.
SHORTEST_HEAD = 0.025
# 12272026 The player counts in milliseconds: a cut made on a keyframe can arrive this much after it.
KEYFRAME_ROUNDING = 0.0015


def snap_to_keyframe(start: float, end: float, keyframes: list[float]) -> float:
    """The keyframe that `start` lies on or just before, else `start` itself."""
    for k in keyframes:
        # 12272026 What is left after the keyframe must be longer than what is dropped before it
        if end - k <= SHORTEST_HEAD:
            break
        if -KEYFRAME_ROUNDING <= k - start < SHORTEST_HEAD:
            return k
    return start


def plan_smart_cut_segment(start: float, end: float, keyframes: list[float], input_path: str = None) -> list[dict]:
    """
    LosslessCut-style Smart Cut partitioning:
    - A start on a keyframe (or a hair before it): LOSSLESS COPY of everything.
    - Head (Part 1): RE-ENCODE from `start` to the first keyframe after `start`.
    - Tail (Part 2): LOSSLESS COPY from that keyframe straight to `end`.
    """
    if start >= end:
        return []

    # Check for special files (iPhone / MOV / HEVC)
    if input_path and is_iphone_or_hevc(input_path):
        return [{"type": "encode", "start": start, "end": end}]

    if not keyframes:
        return [{"type": "encode", "start": start, "end": end}]

    start = snap_to_keyframe(start, end, keyframes)
    if start in keyframes:
        return [{"type": "copy", "start": start, "end": end}]

    # Find the first keyframe AFTER the start time
    first_kf_after_start = next((k for k in keyframes if k > start), None)

    # No keyframe between start and end -> encode all
    if first_kf_after_start is None or first_kf_after_start >= end:
        return [{"type": "encode", "start": start, "end": end}]

    # Part 1: head re-encode (from start -> next keyframe). Part 2: lossless tail copy (from that keyframe -> end)
    return [
        {"type": "encode", "start": start, "end": first_kf_after_start},
        {"type": "copy", "start": first_kf_after_start, "end": end},
    ]


def has_sound(path: str) -> bool:
    """Whether the file holds at least one audio packet; an audio track alone can be empty."""
    cmd = [get_ffprobe_path() or "ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "packet=size",
           FFPROBE_FLAGS.OF_JSON, "json", path]
    res = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
    return bool(json.loads(res.stdout).get("packets"))

def select_smart_cut_tracks(tracks: list) -> list:
    """Smart Cut can only concatenate video/audio; data, subtitles and cover art are dropped."""
    return [
        t for t in tracks
        if t.get("enabled", True)
        and t.get("codec_type") in ("video", "audio")
        and not t.get("disposition", {}).get("attached_pic")
    ]

def _smart_cut_track_args(tracks: list) -> list[str]:
    if not tracks:
        return [FFMPEG_FLAGS.MAP, "0:v:0", FFMPEG_FLAGS.MAP, "0:a:0?"]
    return build_track_args(select_smart_cut_tracks(tracks))

def cut_copy_subpart(input_path: str, start_sec: float, duration_sec: float, output_path: str, timescale: str = None, tracks: list = None):
    """Cut a video segment with an accurate LosslessCut-style lossless copy."""
    ffmpeg_bin = get_ffmpeg_path() or "ffmpeg"
    
    cmd = [
        ffmpeg_bin,
        FFMPEG_FLAGS.HIDE_BANNER,
        FFMPEG_FLAGS.YES,
        FFMPEG_FLAGS.START_TIME, f"{start_sec:.5f}",
        "-i", input_path,
        FFMPEG_FLAGS.DURATION, f"{duration_sec:.5f}",
        "-c:v", VIDEO_CODECS.COPY,
        "-c:a", VIDEO_CODECS.COPY,
        FFMPEG_FLAGS.MAP_METADATA, "0",
        *_smart_cut_track_args(tracks),
        # 12072026 AAC priming gives the audio negative timestamps; the concat demuxer then squeezes those packets
        # into 1-sample ones and the Qt player stalls about 1 s at each join. Shift to a zero start instead.
        FFMPEG_FLAGS.AVOID_NEGATIVE_TS, FFMPEG_FLAGS.MAKE_ZERO,
        FFMPEG_FLAGS.MOVFLAGS, FFMPEG_FLAGS.FASTSTART,
        FFMPEG_FLAGS.DEFAULT_MODE, FFMPEG_FLAGS.INFER_NO_SUBS,
        FFMPEG_FLAGS.IGNORE_UNKNOWN
    ]
    
    if timescale and timescale != "0":
        cmd.extend([FFMPEG_FLAGS.VIDEO_TIMESCALE, timescale])

    cmd.append(output_path)
    subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)

# 15122026 webm only: it holds VP8/VP9/AV1 video, so the re-encoded part must use the source codec (H.264 fails with
# "Could not write header"). Every other output (.mov, .mp4, .mkv...) keeps the original H.264 command untouched.
_WEBM_VIDEO = {
    "vp9": ["-c:v", "libvpx-vp9", "-deadline", "good", "-cpu-used", "4", "-row-mt", "1"],
    "vp8": ["-c:v", "libvpx"],
    "av1": ["-c:v", "libsvtav1"],
}


def reencode_video_args(codec_name: str, bitrate: str) -> list[str]:
    """Video options to re-encode a part for a webm: the source codec (VP9 when webm cannot hold it) and bitrate."""
    args = list(_WEBM_VIDEO.get((codec_name or "").lower(), _WEBM_VIDEO["vp9"]))
    return args + [FFMPEG_COMMANDS.VIDEO_BITRATE, bitrate]


def encode_subpart(input_path: str, start_sec: float, duration_sec: float, output_path: str, tracks: list = None):
    """Re-encode the short part next to the keyframe, using the standard constants."""
    ffmpeg_bin = get_ffmpeg_path() or "ffmpeg"
    raw_bitrate = get_origin_bitrate(input_path)
    bitrate_str = raw_bitrate if raw_bitrate else FFMPEG_CONFIGS["VIDEO_BITRATE_DEFAULT"]
    fps_tbn = get_origin_tbn_fps(input_path)

    cmd = [
        ffmpeg_bin,
        FFMPEG_FLAGS.HIDE_BANNER,
        FFMPEG_FLAGS.YES,
        FFMPEG_FLAGS.START_TIME, f"{start_sec:.5f}",
        "-i", input_path,
        FFMPEG_FLAGS.START_TIME, "0",
        FFMPEG_FLAGS.DURATION, f"{duration_sec:.5f}",
        *_smart_cut_track_args(tracks),
    ]
    if os.path.splitext(output_path)[1].lower() == ".webm":
        cmd += [*reencode_video_args(get_video_codec(input_path), bitrate_str), FFMPEG_COMMANDS.AUDIO_CODEC, VIDEO_CODECS.COPY]
    else:
        # 15122026 Unchanged command for every non-webm output (iPhone .mov, Android .mp4...)
        cmd += [
            FFMPEG_COMMANDS.VIDEO_CODEC, VIDEO_CODECS.CPU_H264,
            FFMPEG_COMMANDS.VIDEO_BITRATE, bitrate_str,
            FFMPEG_COMMANDS.AUDIO_CODEC, VIDEO_CODECS.COPY,
            FFMPEG_COMMANDS.PROFILE, FFMPEG_CONFIGS["PROFILE_VAL"],
        ]
    cmd += [
        FFMPEG_FLAGS.AVOID_NEGATIVE_TS, FFMPEG_FLAGS.MAKE_ZERO,
        FFMPEG_FLAGS.IGNORE_UNKNOWN
    ]

    if len(fps_tbn) > 1 and fps_tbn[1] != "0":
        cmd.extend([FFMPEG_FLAGS.VIDEO_TIMESCALE, fps_tbn[1]])
        cmd.extend([FFMPEG_COMMANDS.FRAME_RATE, fps_tbn[0]])

    cmd.append(output_path)
    subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)