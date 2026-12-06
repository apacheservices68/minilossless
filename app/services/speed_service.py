# Author: Banh Vinh (@apacheservices68)
"""Change the playback speed of a video (speed up / slow down). No Qt in this module."""
import os
from dataclasses import dataclass
from fractions import Fraction

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.i18n import _
from app.services import ffmpeg_service

FPS_AUTO = "auto"
FPS_MANUAL = "manual"
AUTO_FPS_MIN = 1
AUTO_FPS_MAX = 60
MANUAL_FPS_MIN = 1
MANUAL_FPS_MAX = 120
SPEED_UP_MIN, SPEED_UP_MAX = 1.1, 10.0
SLOW_DOWN_MIN, SLOW_DOWN_MAX = 0.1, 1.0
AUDIO_SPEED_MIN, AUDIO_SPEED_MAX = 0.1, 10.0
NVENC_CQ = "23"
# 12062026 Older FFmpeg builds only accept atempo between 0.5 and 2.0, so every step stays inside it
ATEMPO_MIN, ATEMPO_MAX = 0.5, 2.0
LOOP_TOLERANCE = 0.05  # seconds
SPEED_STEP = 0.05
FPS_MAX_DENOMINATOR = 1001  # 12062026 24000/1001 x 0.7 = 16800/1001 stays exact, never 16.783217
MIN_TIMESCALE = 10000


@dataclass
class SpeedOptions:
    video_speed: float
    audio_speed: float = None  # None: the audio follows the video speed
    fps_mode: str = FPS_AUTO
    manual_fps: float = 30

    @property
    def effective_audio_speed(self) -> float:
        return self.video_speed if self.audio_speed is None else self.audio_speed


@dataclass
class MediaInfo:
    duration: float
    fps: Fraction
    has_audio: bool
    audio_duration: float = 0.0


def format_number(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def speed_label(speed: float) -> str:
    """1.5 -> "1_5", 1.55 -> "1_55", 2 -> "2_0" (no dot in file names)."""
    text = f"{speed:.2f}"
    if text.endswith("0"):
        text = text[:-1]
    return text.replace(".", "_")


def output_path(video_path: str, speed: float) -> str:
    """12062026 <name>_speed1_5x.mp4 / <name>_slow0_5x.mp4 (no dot in the suffix); a number is added if taken."""
    kind = "speed" if speed > 1 else "slow"
    label = speed_label(speed)
    base = os.path.splitext(video_path)[0]
    candidate = f"{base}_{kind}{label}x.mp4"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{base}_{kind}{label}x_{number}.mp4"
        number += 1
    return candidate


def atempo_chain(factor: float) -> str:
    """Audio filter for any factor, as a chain of atempo steps that each stay in the supported range."""
    if factor <= 0:
        raise ValueError("factor must be positive")
    steps = []
    remaining = factor
    while remaining > ATEMPO_MAX + 1e-9:
        steps.append(ATEMPO_MAX)
        remaining /= ATEMPO_MAX
    while remaining < ATEMPO_MIN - 1e-9:
        steps.append(ATEMPO_MIN)
        remaining /= ATEMPO_MIN
    steps.append(remaining)
    return ",".join(f"atempo={format_number(step)}" for step in steps)


def auto_fps(source_fps, speed: float) -> Fraction:
    """Output fps in proportion to the speed, so no source frame is repeated or dropped (within limits)."""
    fps = Fraction(source_fps) * Fraction(f"{speed:.3f}")
    fps = min(Fraction(AUTO_FPS_MAX), max(Fraction(AUTO_FPS_MIN), fps))
    return fps.limit_denominator(FPS_MAX_DENOMINATOR)


def output_fps(info: MediaInfo, options: SpeedOptions) -> Fraction:
    if options.fps_mode == FPS_MANUAL:
        return Fraction(min(MANUAL_FPS_MAX, max(MANUAL_FPS_MIN, round(options.manual_fps))))
    return auto_fps(info.fps, options.video_speed)


def track_timescale(fps: Fraction) -> int:
    """
    12062026 A multiple of the fps numerator, so every frame lasts a whole number of ticks, and neither
    tiny nor huge: a huge timescale breaks the mp4 timestamps (the player shows a wrong time and no audio).
    """
    numerator = fps.numerator
    return numerator * max(1, -(-MIN_TIMESCALE // numerator))


def output_duration(info: MediaInfo, options: SpeedOptions) -> float:
    return info.duration / options.video_speed


def probe(video_path: str) -> MediaInfo:
    data = ffmpeg_service.get_video_info(video_path)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise ValueError(_("No video stream found."))
    duration = _to_float(data.get("format", {}).get("duration")) or _to_float(video.get("duration"))
    if duration <= 0:
        raise ValueError(_("Cannot read the duration of this video."))
    try:
        fps = Fraction(video.get("avg_frame_rate") or video.get("r_frame_rate") or "30/1")
    except (ValueError, ZeroDivisionError):
        fps = Fraction(30)
    if fps <= 0:
        fps = Fraction(30)
    audio_duration = (_to_float(audio.get("duration")) or duration) if audio else 0.0
    return MediaInfo(duration, fps, audio is not None, audio_duration)


def _to_float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def build_command(video_path: str, out_path: str, options: SpeedOptions, info: MediaInfo, use_gpu: bool) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    if options.video_speed <= 0 or options.video_speed == 1:
        raise ValueError(_("The speed must be different from 1.0."))

    fps = output_fps(info, options)
    video_filter = f"setpts=PTS/{format_number(options.video_speed)},fps={fps.numerator}/{fps.denominator}"

    cmd = [FFMPEG_PATH, "-y"]
    if use_gpu:
        cmd += ["-hwaccel", FFMPEG_CONFIGS["HWACCEL_CUDA"]]
    cmd += ["-i", video_path, "-map", "0:v:0", "-vf", video_filter]
    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"], "-cq", NVENC_CQ, "-b:v", "0"]
        if fps.denominator != 1:
            # 12062026 With a fractional fps (e.g. 2400/143) NVENC B-frames push the first DTS back by tens of
            # seconds, and the app's player then plays the video without sound. No B-frames keeps DTS == PTS.
            cmd += ["-bf", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"],
                "-crf", FFMPEG_CONFIGS["CPU_CRF"]]
    cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"], "-video_track_timescale", str(track_timescale(fps))]

    if info.has_audio:
        total = output_duration(info, options)
        audio_filter = atempo_chain(options.effective_audio_speed)
        audio_length = info.audio_duration / options.effective_audio_speed
        # 12062026 Audio that ends before the video repeats; audio that runs longer is cut by -t
        if audio_length < total - LOOP_TOLERANCE:
            audio_filter += ",aloop=loop=-1:size=2147483647"
        cmd += ["-map", "0:a:0", "-af", audio_filter, "-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"],
                "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"], "-t", f"{total:.3f}"]
    cmd += ["-movflags", "+faststart", out_path]
    return cmd
