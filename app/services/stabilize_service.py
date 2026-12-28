# Author: Banh Vinh (@apacheservices68)
"""14122026 Steady a shaky video with vidstab (two passes). No Qt in this module."""
import os
import subprocess
import sys
from fractions import Fraction
from functools import lru_cache

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.helpers import FALLBACK_QUALITY, MP4_AUDIO_CODECS, get_source_streams
from app.core.i18n import _

TRANSFORMS_FILE = "transforms.trf"  # 14122026 Relative name: FFmpeg runs in the work folder, no drive letter in a filter
ZOOM_MIN, ZOOM_MAX, ZOOM_DEFAULT = 0, 15, 5
# Level -> (shakiness of the detection 1-10, smoothing in frames)
LEVELS = {
    "light": (4, 10),
    "medium": (6, 20),
    "strong": (8, 30),
}
MP4_EXTENSIONS = (".mp4", ".mov", ".m4v")


@lru_cache(maxsize=1)
def available() -> bool:
    """12282026 The FFmpeg of the macOS package has no vidstab. Those of Windows and Linux do, so they are not asked."""
    if sys.platform != "darwin" or not FFMPEG_PATH:
        return True
    try:
        answer = subprocess.run([FFMPEG_PATH, "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8",
                                stdin=subprocess.DEVNULL, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return True  # the job itself tells what is wrong
    return "vidstabdetect" in answer.stdout


def output_path(video_path: str) -> str:
    """<name>_stabilized.<ext>; a number is added instead of overwriting. Not an MP4 family file becomes .mp4."""
    base, ext = os.path.splitext(video_path)
    if ext.lower() not in MP4_EXTENSIONS:
        ext = ".mp4"
    candidate = f"{base}_stabilized{ext}"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{base}_stabilized_{number}{ext}"
        number += 1
    return candidate


def detect_filter(level: str) -> str:
    shakiness, _smoothing = LEVELS[level]
    return f"vidstabdetect=shakiness={shakiness}:accuracy=15:result={TRANSFORMS_FILE}"


def transform_filter(level: str, zoom: int) -> str:
    _shakiness, smoothing = LEVELS[level]
    zoom = max(ZOOM_MIN, min(ZOOM_MAX, int(zoom)))
    # optzoom=0: the zoom is the number the user chose, FFmpeg does not pick another one
    return (f"vidstabtransform=input={TRANSFORMS_FILE}:smoothing={smoothing}:zoom={zoom}:optzoom=0:interpol=bicubic,"
            "unsharp=5:5:0.8:3:3:0.4")


def build_detect_command(video_path: str, level: str) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    return [FFMPEG_PATH, "-y", "-i", video_path, "-map", "0:v:0", "-vf", detect_filter(level), "-f", "null", "-"]


def build_transform_command(video_path: str, out_path: str, level: str, zoom: int, use_gpu: bool,
                            fps: Fraction = Fraction(30)) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    cmd = [FFMPEG_PATH, "-y", "-i", video_path, "-map", "0:v:0", "-map", "0:a?",
           "-vf", transform_filter(level, zoom)]
    # 14122026 The picture keeps its size (the zoom is scaled back), so the video bitrate of the source is kept.
    # A crop or a resize would change the size and need another bitrate; this tool does neither.
    bitrate, audio_codecs = get_source_streams(video_path)
    rate = ["-b:v", str(bitrate), "-maxrate", str(bitrate * 3 // 2), "-bufsize", str(bitrate * 2)]
    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"]]
        cmd += rate if bitrate else ["-cq", FALLBACK_QUALITY, "-b:v", "0"]
        if fps.denominator != 1:
            # NVENC B-frames push the first DTS back with a fractional fps; no B-frames keeps DTS == PTS
            cmd += ["-bf", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"]]
        cmd += rate if bitrate else ["-crf", FALLBACK_QUALITY]
    cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"]]
    # The audio is not touched: copy it, unless the output container cannot hold that codec
    if all(codec in MP4_AUDIO_CODECS for codec in audio_codecs):
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]
    cmd += ["-movflags", "+faststart", out_path]
    return cmd
