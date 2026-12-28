# Author: Banh Vinh (@apacheservices68)
"""
12272026 The one place that asks ffprobe about a file, so every tool gets the same answer: streams and format, and a
bitrate for the picture also in MKV and WebM, which do not tell it. No Qt in this module.
"""
import json
import subprocess

from app.core.ffmpeg_resolver import get_ffprobe_path
from app.core.i18n import _

AUDIO_BITRATE_GUESS = 128000  # of a sound stream that does not tell its own
READ_ERRORS = (OSError, subprocess.SubprocessError, ValueError)  # what read() raises


def read(path: str, timeout: float = None) -> dict:
    """{"streams": [...], "format": {...}} as ffprobe tells it; raises one of READ_ERRORS when the file cannot be read."""
    ffprobe = get_ffprobe_path()
    if not ffprobe:
        raise FileNotFoundError(_("ffprobe executable not found."))
    cmd = [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True,
                            encoding="utf-8", errors="replace", check=True, timeout=timeout)
    info = json.loads(result.stdout)
    video = first_stream(info, "video")
    if video and not number(video.get("bit_rate")):
        bitrate = _bitrate_without_sound(info)
        if bitrate:
            video["bit_rate"] = str(bitrate)
    return info


def first_stream(info: dict, kind: str) -> dict:
    """The first "video" or "audio" stream; {} when there is none."""
    return next((s for s in info.get("streams", []) if s.get("codec_type") == kind), {})


def number(value) -> float:
    """ffprobe gives numbers as text, sometimes "N/A" or nothing: 0 then."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _bitrate_without_sound(info: dict) -> int:
    sound = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    total = number(info.get("format", {}).get("bit_rate"))
    return max(0, int(total - sum(number(s.get("bit_rate")) or AUDIO_BITRATE_GUESS for s in sound)))
