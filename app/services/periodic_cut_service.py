# Author: Banh Vinh (@apacheservices68)
"""Keep the first `keep` seconds of every `period` seconds of a video and join the pieces. No Qt in this module."""
import os
from dataclasses import dataclass

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.i18n import _
from app.services import ffmpeg_service

DEFAULT_KEEP = 1.0
DEFAULT_PERIOD = 5.0
MIN_KEEP = 0.1
MAX_SECONDS = 36000.0
FALLBACK_CQ = "26"
FALLBACK_CRF = "26"


@dataclass
class PeriodicCutInfo:
    duration: float
    has_audio: bool
    video_bitrate_k: int = 0  # kbit/s, 0 when it cannot be read


def validate(keep: float, period: float) -> str:
    """Return an error text for the form, or "" when both values can be used."""
    if keep < MIN_KEEP:
        return _("Keep length must be at least {value} s.").format(value=MIN_KEEP)
    if period <= 0:
        return _("Repeat every must be greater than 0.")
    if keep >= period:
        return _("Keep length must be smaller than Repeat every.")
    return ""


def keep_ranges(duration: float, keep: float, period: float) -> list[tuple[float, float]]:
    """The (start, end) seconds that stay in the output: [0, keep), [period, period + keep), ..."""
    if duration <= 0 or validate(keep, period):
        return []
    ranges = []
    start = 0.0
    while start < duration:
        ranges.append((start, min(duration, start + keep)))
        start += period
    return ranges


def output_duration(duration: float, keep: float, period: float) -> float:
    return sum(end - start for start, end in keep_ranges(duration, keep, period))


def number_label(value: float) -> str:
    """2 -> "2", 0.75 -> "0_75" (no dot in file names)."""
    return f"{value:.3f}".rstrip("0").rstrip(".").replace(".", "_")


def output_path(video_path: str, keep: float, period: float) -> str:
    """<name>_cut2s_every10s.mp4; a number is added if the file exists."""
    base = os.path.splitext(video_path)[0]
    stem = f"{base}_cut{number_label(keep)}s_every{number_label(period)}s"
    candidate = f"{stem}.mp4"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{stem}_{number}.mp4"
        number += 1
    return candidate


def probe(video_path: str) -> PeriodicCutInfo:
    data = ffmpeg_service.get_video_info(video_path)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise ValueError(_("No video stream found."))
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    duration = _to_float(data.get("format", {}).get("duration")) or _to_float(video.get("duration"))
    if duration <= 0:
        raise ValueError(_("Cannot read the duration of this video."))
    # 13122026 Prefer the video stream bitrate; the container bitrate also counts the audio
    bits = _to_float(video.get("bit_rate")) or _to_float(data.get("format", {}).get("bit_rate"))
    return PeriodicCutInfo(duration, has_audio, int(bits / 1000))


def _to_float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def format_number(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def build_command(video_path: str, out_path: str, keep: float, period: float,
                  info: PeriodicCutInfo, use_gpu: bool) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    error = validate(keep, period)
    if error:
        raise ValueError(error)

    # 13122026 Commas inside the expression are escaped; setpts renumbers frames so the kept pieces join without gaps
    condition = f"lt(mod(t\\,{format_number(period)})\\,{format_number(keep)})"
    video_filter = f"select='{condition}',setpts=N/(FRAME_RATE*TB)"

    cmd = [FFMPEG_PATH, "-y"]
    if use_gpu:
        cmd += ["-hwaccel", FFMPEG_CONFIGS["HWACCEL_CUDA"]]
    cmd += ["-i", video_path, "-map", "0:v:0", "-vf", video_filter]

    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"],
                # 13122026 NVENC B-frames push the first DTS back by tens of seconds after setpts; the app's
                # player then freezes mid-video (mpv copes). No B-frames keeps DTS == PTS.
                "-bf", "0"]
        cmd += ["-b:v", f"{info.video_bitrate_k}k"] if info.video_bitrate_k else ["-cq", FALLBACK_CQ, "-b:v", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"]]
        cmd += ["-b:v", f"{info.video_bitrate_k}k"] if info.video_bitrate_k else ["-crf", FALLBACK_CRF]
    cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"]]

    if info.has_audio:
        # The audio must be filtered the same way, so it cannot be copied
        cmd += ["-map", "0:a:0", "-af", f"aselect='{condition}',asetpts=N/(SR*TB)",
                "-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]
    cmd += ["-movflags", "+faststart", out_path]
    return cmd
