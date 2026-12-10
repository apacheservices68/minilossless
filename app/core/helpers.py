# Author: Banh Vinh (@apacheservices68)
from decimal import ROUND_HALF_UP, Decimal
import json
import re
import subprocess

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.core.i18n import _

def my_round(val: float) -> int:
    """Round half up:

    - < 0.5  -> round DOWN (e.g. 31.001 -> 31, 30.2 -> 30)
    - >= 0.5 -> round UP (e.g. 31.501 -> 32, 30.51 -> 31)
    """
    return int(
        Decimal(str(val)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )

def parse_ffmpeg_progress(line: str, duration_sec: float) -> int | None:
    """
    Parse the FFmpeg log and return the progress percentage (0 - 100).
    """
    if duration_sec <= 0:
        return None

    time_pattern = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")
    match = time_pattern.search(line)
    if match:
        hours, minutes, seconds = map(float, match.groups())
        elapsed = hours * 3600 + minutes * 60 + seconds
        pct = int((elapsed / duration_sec) * 100)
        return min(100, max(0, pct))

    return None

def export_video_with_progress(cmd, duration_sec, progress_callback=None):
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    for line in process.stdout:
        if progress_callback:
            pct = parse_ffmpeg_progress(line, duration_sec)
            if pct is not None:
                progress_callback(pct, _("Exporting: {pct}%").format(pct=pct))

    process.wait()
    return process.returncode == 0

def check_cuda_support() -> bool:
    """Try encoding one frame with NVENC.

    The bundled FFmpeg always lists h264_nvenc, even on machines without an Nvidia GPU.
    """
    cmd = [
        get_ffmpeg_path(), "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", "color=s=256x256:d=0.1",
        "-frames:v", "1", "-c:v", "h264_nvenc", "-f", "null", "-",
    ]
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0

def calculate_cropped_bitrate(orig_w: int, orig_h: int, crop_w: int, crop_h: int, orig_bitrate_bps: int) -> str:
    """
    Compute a new bitrate based on the crop area ratio.
    Returns a string like "4166k" for FFmpeg's -b:v flag.
    """
    if orig_w <= 0 or orig_h <= 0 or orig_bitrate_bps <= 0:
        return None

    orig_area = orig_w * orig_h
    crop_area = crop_w * crop_h

    # Fraction of the area that is kept
    ratio = crop_area / float(orig_area)
    
    # Compute the new bitrate (bps -> kbps)
    new_bitrate_kbps = int((orig_bitrate_bps * ratio) / 1000)
    
    # Keep the bitrate from dropping so low that the picture blurs (minimum 800k)
    new_bitrate_kbps = max(new_bitrate_kbps, 800)

    return f"{new_bitrate_kbps}k"

def get_video_codec(input_path):
    info = get_media_info(input_path)
    if not info or "streams" not in info:
        return "unknown"

    # Get the first video stream
    video_stream = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if not video_stream:
        return "unknown"

    # Get the codec name (e.g. "h264", "hevc", "mpeg4")
    return video_stream.get("codec_name", "unknown")


def get_origin_bitrate(input_path):
    info = get_media_info(input_path)
    video_stream = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    orig_bitrate = None
    if "bit_rate" in info.get("format", {}):
        orig_bitrate = int(info["format"]["bit_rate"])
    elif "bit_rate" in video_stream:
        orig_bitrate = int(video_stream["bit_rate"])

    return f"{int(orig_bitrate / 1000)}k" if orig_bitrate is not None else None

def get_origin_tbn_fps(input_path):
    info = get_media_info(input_path)
    if not info or "streams" not in info:
        return ["60/1", "0"]

    # Get the first video stream
    video_stream = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if not video_stream:
        return ["60/1", "0"]

    # 1. Keep the original FPS fraction string (e.g. "60000/1001" or "60/1")
    # Prefer avg_frame_rate to get the actual average frame rate
    fps_str = video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate", "60/1")

    # 2. Get the TBN number (extract the denominator of "1/60000" as the string "60000")
    tbn_str = video_stream.get("time_base", "1/0")
    tbn_num = tbn_str.split("/")[-1].replace("k", "000") if "/" in tbn_str else "0"

    return [fps_str, tbn_num]

def get_media_info(file_path):
    """Get the video resolution by calling ffprobe directly"""
    cmd = [
        get_ffprobe_path(),
        "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        file_path
    ]
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", check=True)
        return json.loads(result.stdout)
    except Exception as e:
        print(f"Error running ffprobe: {e}")
        return {"streams": []}

def get_display_size(video_stream: dict) -> tuple[int, int]:
    """Video size as displayed, with rotation (display matrix) applied.

    ffprobe returns the raw width/height, while the player and FFmpeg (autorotate) rotate the frame.
    """
    width = int(video_stream["width"])
    height = int(video_stream["height"])
    rotation = next(
        (d["rotation"] for d in video_stream.get("side_data_list", []) if "rotation" in d),
        video_stream.get("tags", {}).get("rotate", 0),  # older ffprobe
    )
    if round(float(rotation)) % 180 == 90:
        return height, width
    return width, height

def format_ms_to_timecode(ms: int) -> str:
    if ms is None or ms < 0:
        return "00:00:00.000"
    seconds = ms / 1000.0
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(ms % 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}.{millis:03d}"

def timecode_to_ms(timecode_str: str) -> int:
    if not timecode_str or timecode_str == "00:00:00.000":
        return 0
    try:
        # Split the hours:minutes:seconds part and the milliseconds
        parts = timecode_str.strip().split(":")
        if len(parts) == 3:
            hrs = int(parts[0])
            mins = int(parts[1])
            secs_parts = parts[2].split(".")
            secs = int(secs_parts[0])
            millis = int(secs_parts[1]) if len(secs_parts) > 1 else 0
            
            total_ms = (hrs * 3600 + mins * 60 + secs) * 1000 + millis
            return total_ms
    except Exception:
        pass
    return 0


# 12102026 Audio codecs an MP4 / MOV file can take as they are
MP4_AUDIO_CODECS = ("aac", "mp3", "ac3", "eac3", "alac", "opus", "flac")
DEFAULT_VIDEO_BITRATE = 4_000_000  # only for a file whose bitrate cannot be read at all


def get_source_streams(path: str) -> tuple:
    """
    12102026 (video bitrate in bps, audio codec names) of a file; DEFAULT_VIDEO_BITRATE when it cannot be known.
    Containers such as MKV and WebM keep no bitrate per stream: then it is the file's total less the audio.
    """
    cmd = [get_ffprobe_path(), "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", path]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
        info = json.loads(result.stdout)
        streams = info.get("streams", [])
        audio = [s for s in streams if s.get("codec_type") == "audio"]
        video = next(s for s in streams if s.get("codec_type") == "video")
        bitrate = int(video.get("bit_rate") or 0)
        if not bitrate:
            total = int(info.get("format", {}).get("bit_rate") or 0)
            bitrate = max(0, total - sum(int(s.get("bit_rate") or 128000) for s in audio))
    except (OSError, subprocess.SubprocessError, ValueError, StopIteration):
        return DEFAULT_VIDEO_BITRATE, []
    return bitrate or DEFAULT_VIDEO_BITRATE, [s.get("codec_name", "") for s in audio]
