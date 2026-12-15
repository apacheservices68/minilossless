# Author: Banh Vinh (@apacheservices68)
"""Module for precise video cutting services."""

import os
import ffmpeg
import subprocess
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.constants import FFMPEG_COMMANDS, FFMPEG_FLAGS, PIXEL_FORMATS, VIDEO_CODECS
from app.core.helpers import get_origin_bitrate, get_video_codec
from app.core.i18n import _

# 15122026 A webm holds only VP8/VP9/AV1 video and Opus/Vorbis audio, so H.264 + AAC fails there ("Could not write header")
_WEBM_VIDEO = {"vp8": "libvpx", "vp9": "libvpx-vp9", "av1": "libsvtav1"}
_WEBM_AUDIO = "libopus"
_WEBM_FALLBACK_VIDEO = "libvpx-vp9"
_WEBM_FALLBACK_CRF = "26"


def _webm_settings(input_path: str, output_path: str):
    """(video encoder, audio encoder, rate-control args) when the output is a webm, else None (keep the defaults).

    The video keeps the source codec when webm allows it (else VP9) and the source bitrate; only when the bitrate
    cannot be read a quality target is used."""
    if os.path.splitext(output_path)[1].lower() != ".webm":
        return None
    video = _WEBM_VIDEO.get((get_video_codec(input_path) or "").lower(), _WEBM_FALLBACK_VIDEO)
    bitrate = get_origin_bitrate(input_path)
    if bitrate:
        rate = [FFMPEG_COMMANDS.VIDEO_BITRATE, bitrate]
    else:
        rate = ["-crf", _WEBM_FALLBACK_CRF] + ([FFMPEG_COMMANDS.VIDEO_BITRATE, "0"] if video != "libsvtav1" else [])
    if video == "libvpx-vp9":
        rate += ["-deadline", "good", "-cpu-used", "4", "-row-mt", "1"]
    return video, _WEBM_AUDIO, rate


def exact_cut(input_path: str, output_path: str, start_time: str, duration: float, tracks: list = None, progress_callback=None):
    """
    Cuts a video from the given start time for a specific duration with re-encoding for precision.

    Args:
        input_path (str): Path to the input video file.
        output_path (str): Path to save the output video file.
        start_time (str): Start time in HH:MM:SS.ms format.
        duration (float): Duration of the cut in seconds.
        tracks (list): List of stream tracks to include.
        progress_callback (function): Callback for progress updates.
    """
    ffmpeg_path = get_ffmpeg_path()
    if not ffmpeg_path:
        raise FileNotFoundError(_("ffmpeg executable not found."))
    
    if progress_callback:
        progress_callback("keyframe", 33)

    cmd = [
        ffmpeg_path, FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        FFMPEG_COMMANDS.SEEK, start_time,
        FFMPEG_COMMANDS.INPUT, input_path,
        "-t", f"{duration:.3f}",
        FFMPEG_COMMANDS.VIDEO_FILTER, FFMPEG_FLAGS.SET_PTS_TO_START,
        FFMPEG_COMMANDS.AUDIO_FILTER, FFMPEG_FLAGS.ASET_PTS_TO_START,
        FFMPEG_COMMANDS.PIXEL_FORMAT, PIXEL_FORMATS.YUV420P # Ensure pixel format compatibility
    ]

    webm = _webm_settings(input_path, output_path)
    video_encoder, audio_encoder = (webm[0], webm[1]) if webm else (VIDEO_CODECS.CPU_H264, VIDEO_CODECS.AAC)
    if webm:
        cmd.extend(webm[2])

    if tracks:
        map_flags = []
        metadata_flags = []
        output_stream_index = 0
        for track in tracks:
            if track.get("enabled", True):
                stream_index = track["index"]
                map_flags.extend([FFMPEG_COMMANDS.MAP, f"0:{stream_index}"])

                codec_type = track["codec_type"]
                if codec_type == "video":
                    cmd.extend([f"{FFMPEG_COMMANDS.VIDEO_CODEC}:{output_stream_index}", video_encoder])
                elif codec_type == "audio":
                    cmd.extend([f"{FFMPEG_COMMANDS.AUDIO_CODEC}:{output_stream_index}", audio_encoder])
                else:
                    cmd.extend([f"-c:{output_stream_index}", "copy"]) # Copy other streams like subtitles

                if "tags" in track:
                    for key, value in track["tags"].items():
                        metadata_flags.extend([f"-metadata:s:{output_stream_index}", f"{key}={value}"])
                output_stream_index += 1
        cmd.extend(map_flags)
        cmd.extend(metadata_flags)
    else:
        # Default to re-encoding video with libx264 and copying audio
        cmd.extend([
            FFMPEG_COMMANDS.VIDEO_CODEC, video_encoder,
            FFMPEG_COMMANDS.AUDIO_CODEC, audio_encoder
        ])

    cmd.append(output_path)

    try:
        if progress_callback:
            progress_callback("re-encoding", 66)

        # Using capture_output=True is a more modern equivalent for PIPE
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            stdin=subprocess.DEVNULL,  # 14122026 never inherit the app's stdin
            text=True, encoding="utf-8", errors="replace", 
            check=True
        )

        if progress_callback:
            progress_callback("cutting", 100)

        return True
    except subprocess.CalledProcessError as e:
        error_message = _("FFmpeg exact_cut failed with return code {returncode}.\nOutput:\n{stdout}\nError:\n{stderr}").format(returncode=e.returncode, stdout=e.stdout, stderr=e.stderr)
        print(error_message)
        raise Exception(error_message)
    except FileNotFoundError as e:
        error_message = _("ffmpeg command not found: {error}. Ensure ffmpeg is in your system's PATH.").format(error=e)
        print(error_message)
        raise Exception(error_message)
    except Exception as e:
        error_message = _("An unexpected error occurred during exact_cut: {error}").format(error=e)
        print(error_message)
        raise Exception(error_message)
