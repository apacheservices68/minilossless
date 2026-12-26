# Author: Banh Vinh (@apacheservices68)
from fractions import Fraction
import math

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.core.constants import VIDEO_CODECS, HW_ACCELS, FFMPEG_COMMANDS, FFMPEG_FLAGS, PIXEL_FORMATS
from app.core.helpers import my_round

# FFmpeg Configuration and command builder helper functions

FFMPEG_PATH = get_ffmpeg_path()
FFPROBE_PATH = get_ffprobe_path()

# Dictionary to store all configuration options
FFMPEG_CONFIGS = {
    # CPU Encoding
    "CPU_CODEC": VIDEO_CODECS.CPU_H264,
    "CPU_PRESET": "fast",
    "CPU_CRF": "22",

    # NVIDIA NVENC
    "NVENC_H264_CODEC": VIDEO_CODECS.NVENC_H264,
    "NVENC_HEVC_CODEC": VIDEO_CODECS.NVENC_HEVC,
    "NVENC_PRESET": "p4",

    # Intel QSV
    "QSV_H264_CODEC": VIDEO_CODECS.QSV_H264,

    # AMD AMF
    "AMF_H264_CODEC": VIDEO_CODECS.AMF_H264,

    # VAAPI (Linux)
    "VAAPI_H264_CODEC": VIDEO_CODECS.VAAPI_H264,
    
    # Hardware Acceleration Flags
    "HWACCEL_CUDA": HW_ACCELS.CUDA,
    "HWACCEL_AUTO": HW_ACCELS.AUTO,

    # Pixel Formats
    "PIX_FMT": PIXEL_FORMATS.YUV420P,
    "RAW_PIX_FMT": PIXEL_FORMATS.BGR24,

    # Audio
    "AUDIO_CODEC_AAC": VIDEO_CODECS.AAC,
    "AUDIO_BITRATE_192K": "192k",

    # Video
    "VIDEO_BITRATE_DEFAULT": "4000k",
    "VIDEO_BITRATE_HIGH": "10000k",
    "VIDEO_BITRATE_LOW": "2500k",

    # CUDA Optional Parameters for bitrate, QP, and gop size 
    "BITRATE": None,
    "QP": "26",
    "GOP_SIZE": "60",
    ## Add on 08232026 
    "RC_VALUE": "vbr",
    "SCENECUT" : None,
    "MAX_MUTE_QUEUE_VAL" : "9999",
    "TUNE_VAL" : "6",
    "SPATIAL_VAL": "1",
    "TEMPORAL_VAL": "1",
    "LOOKAHEAD_VAL" : "32",
    "A_MUTE" : "-an",
    "MULTIPASS_VAL" : "qres",
    "CQ": "28",
    "MAXRATE_VAL" : "12M",
    "BUFFSIZE_VAL" : "12M",
    "DEFAULT_TIMESCALE" : "60000",
    "PROFILE_VAL" : "high",
    "FPS_MODE_VAL" : "cfr",
}

def build_track_args(tracks: list) -> list[str]:
    """Build the -map and metadata flags for the enabled tracks (in output stream order)."""
    map_args = []
    metadata_args = []
    enabled = [t for t in tracks if t.get("enabled", True)]
    for output_index, track in enumerate(enabled):
        map_args.extend([FFMPEG_COMMANDS.MAP, f"0:{track['index']}"])
        tags = track.get("tags", {})
        # A key removed by the user must be set to empty, otherwise FFmpeg still copies it from the source
        removed = {k: "" for k in track.get("original_tags", {}) if k not in tags}
        for key, value in {**tags, **removed}.items():
            metadata_args.extend([f"{FFMPEG_COMMANDS.METADATA}:s:{output_index}", f"{key}={value}"])
    return map_args + metadata_args


def get_stream_metadata_args(tracks: list) -> list[str]:
    """Return only the metadata part of build_track_args (used when merging cut files)."""
    args = build_track_args(tracks or [])
    return [a for flag, value in zip(args[::2], args[1::2]) if flag != FFMPEG_COMMANDS.MAP for a in (flag, value)]


def _is_zero_time(time_str: str) -> bool:
    """True for "0", "00:00:00", "00:00:00.000"..."""
    return not time_str.strip().strip("0:.")


def get_ffmpeg_cut_cmd(input_path: str, output_path: str, start_time: str, end_time: str, tracks: list = None, audio_codec: str = "copy") -> list[str]:
    """
    Build command list for lossless video cutting.
    """
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")

    cmd = [FFMPEG_PATH, FFMPEG_COMMANDS.OVERWRITE_OUTPUT]

    # "-ss 0" with stream copy drops the first keyframe (negative DTS due to B-frames), losing the whole first GOP
    # 12072026 Seek and stop are input options: with the seek after "-i", a cut with no keyframe inside it
    # (long GOP) came out with no video stream at all; now it starts from the keyframe before the start
    if not _is_zero_time(start_time):
        cmd.extend([FFMPEG_COMMANDS.SEEK, start_time])
    cmd.extend([FFMPEG_COMMANDS.TO, end_time, FFMPEG_COMMANDS.INPUT, input_path])

    if tracks:
        cmd.extend(build_track_args(tracks))

    cmd.extend([FFMPEG_COMMANDS.COPY_CODEC, audio_codec or VIDEO_CODECS.COPY])
    if not audio_codec:
        cmd.append("-an") # No audio

    cmd.extend([FFMPEG_FLAGS.AVOID_NEGATIVE_TS, FFMPEG_FLAGS.MAKE_ZERO, "-movflags", FFMPEG_FLAGS.FASTSTART])
    cmd.append(output_path)
    return cmd

def get_ffmpeg_merge_cmd_v2(temp_list: str, output_path: str, tracks: list = None) -> list[str]:
    """Build command list for merging videos from a text file."""
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")
    return [
        FFMPEG_PATH,
        "-f", FFMPEG_FLAGS.CONCAT,
        FFMPEG_FLAGS.SAFE, "0",
        FFMPEG_COMMANDS.INPUT, temp_list,
        "-map", "0:v?",
        "-map", "0:a?",
        FFMPEG_COMMANDS.COPY_CODEC, "copy",
        *get_stream_metadata_args(tracks),
        FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        output_path
    ]

def get_ffmpeg_merge_cmd(temp_list: str, output_path: str, tracks: list = None, discard_audio: bool = False) -> list[str]:
    """
    Build command list for merging videos from a text file.
    """
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")
    return [
        FFMPEG_PATH,
        "-f", FFMPEG_FLAGS.CONCAT,
        FFMPEG_FLAGS.SAFE, "0",
        FFMPEG_COMMANDS.INPUT, temp_list,
        # By default FFmpeg picks only one audio stream; map explicitly to keep every selected track
        "-map", "0:v?",
        "-map", "0:s?",
        *(["-an"] if discard_audio else ["-map", "0:a?"]),
        FFMPEG_COMMANDS.COPY_CODEC, "copy",
        *get_stream_metadata_args(tracks),
        FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        output_path
    ]

def get_ffmpeg_watermark_cmd(input_path: str, output_path: str, temp_watermark: str, coords: str) -> list[str]:
    """
    Build command list to add a basic text watermark overlay.
    """
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")
    return [
        FFMPEG_PATH,
        FFMPEG_COMMANDS.INPUT, input_path,
        FFMPEG_COMMANDS.INPUT, temp_watermark,
        "-filter_complex", f"[0:v][1:v]overlay={coords}[outv]",
        FFMPEG_COMMANDS.MAP, "[outv]",
        FFMPEG_COMMANDS.MAP, "0:a?",
        FFMPEG_COMMANDS.VIDEO_CODEC, FFMPEG_CONFIGS["CPU_CODEC"],
        FFMPEG_COMMANDS.PRESET, FFMPEG_CONFIGS["CPU_PRESET"],
        FFMPEG_COMMANDS.CONSTANT_RATE_FACTOR, FFMPEG_CONFIGS["CPU_CRF"],
        FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        output_path
    ]

# Name of the colour matrix in the file -> in the scale filter. Others (HDR) keep the behaviour of FFmpeg.
COLOR_MATRICES = {"bt709": "bt709", "smpte170m": "smpte170m", "bt470bg": "smpte170m"}


def get_color_args(stream: dict) -> tuple[str, list[str]]:
    """
    12262026 For a picture that comes as RGB: the matrix to go back to YUV with, and the colour tags of the source.
    FFmpeg takes BT.601 by itself, which shifts the colours of a BT.709 video (most HD videos).
    ("", []) when the source names no matrix: it was then read as BT.601 too, so nothing shifts.
    """
    matrix = COLOR_MATRICES.get((stream or {}).get("color_space", ""), "")
    if not matrix:
        return "", []
    tags = ["-colorspace", stream["color_space"], "-color_range", "tv"]
    for flag, key in (("-color_primaries", "color_primaries"), ("-color_trc", "color_transfer")):
        if stream.get(key) not in (None, "", "unknown", "reserved"):
            tags += [flag, stream[key]]
    return matrix, tags


def get_ffmpeg_pipe_cmd(
    width: int,
    height: int,
    fps: float,
    temp_watermark_path: str,
    input_video_path: str,
    use_cuda: bool,
    output_video_path: str,
    bitrate: str = None,
    color_stream: dict = None
) -> list[str]:
    color_matrix, color_tags = get_color_args(color_stream)
    overlay = "[0:v][1:v]overlay=0:0[outv]"
    if color_matrix:
        to_yuv = f"scale=out_color_matrix={color_matrix}:out_range=tv,format="
        overlay = f"[0:v]{to_yuv}yuv420p[base];[1:v]{to_yuv}yuva420p[top];[base][top]overlay=0:0[outv]"

    # 1. Declare the CQ/CRF flags to remove when a bitrate is given
    remove_flags = set()
    if bitrate is not None:
        remove_flags = {
            getattr(FFMPEG_COMMANDS, "CQ_OPTION", None),
            FFMPEG_CONFIGS.get("CQ"),
            getattr(FFMPEG_COMMANDS, "CONSTANT_RATE_FACTOR", None),
            FFMPEG_CONFIGS.get("CPU_CRF")
        } - {None}
    """
    Build command list to push raw video frames to FFmpeg pipe.
    """
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")
    # Base command
    cmd = [
        FFMPEG_PATH, FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        "-f", "rawvideo",
        FFMPEG_COMMANDS.PIXEL_FORMAT, FFMPEG_CONFIGS["RAW_PIX_FMT"],
        "-s", f"{width}x{height}",
        FFMPEG_COMMANDS.FRAME_RATE, f"{fps}",
        FFMPEG_COMMANDS.INPUT, "-", 
        FFMPEG_COMMANDS.INPUT, temp_watermark_path,
        FFMPEG_COMMANDS.INPUT, input_video_path,
        "-filter_complex", overlay,
        FFMPEG_COMMANDS.MAP, "[outv]",
        FFMPEG_COMMANDS.MAP, "2:a?",
        FFMPEG_COMMANDS.AUDIO_CODEC, FFMPEG_FLAGS.COPY,
        FFMPEG_COMMANDS.PROFILE, FFMPEG_CONFIGS["PROFILE_VAL"],
        FFMPEG_FLAGS.FPS_MODE, FFMPEG_CONFIGS["FPS_MODE_VAL"]
    ]
    
    # Optional parameters can be added to the dictionary to support bitrate, QP, gop size
    # E.g., if FFMPEG_CONFIGS["GOP_SIZE"] is not None:
    #       cmd.extend(["-g", str(FFMPEG_CONFIGS["GOP_SIZE"])])
    
    if use_cuda:
        cmd.extend([
            FFMPEG_COMMANDS.VIDEO_CODEC, FFMPEG_CONFIGS["NVENC_H264_CODEC"],
            FFMPEG_COMMANDS.PRESET, FFMPEG_CONFIGS["NVENC_PRESET"],
            FFMPEG_COMMANDS.RC_OPTION, FFMPEG_CONFIGS["RC_VALUE"],
        ])
        if FFMPEG_CONFIGS["BITRATE"] is not None:
            cmd.extend(["-b:v", FFMPEG_CONFIGS["BITRATE"]])
        if FFMPEG_CONFIGS["CQ"] is not None:
            cmd.extend([FFMPEG_COMMANDS.CQ_OPTION, str(FFMPEG_CONFIGS["CQ"])])
        # if FFMPEG_CONFIGS["SCENECUT"] is not None:
        #     cmd.extend(["-no-scenecut", FFMPEG_CONFIGS["SCENECUT"]])
        if FFMPEG_CONFIGS["SPATIAL_VAL"] is not None: 
            cmd.extend([FFMPEG_COMMANDS.SPATIAL_AQ, str(FFMPEG_CONFIGS["SPATIAL_VAL"])])
        if FFMPEG_CONFIGS["TEMPORAL_VAL"] is not None: 
            cmd.extend([FFMPEG_COMMANDS.TEMPORAL_AQ, str(FFMPEG_CONFIGS["TEMPORAL_VAL"])])
        if FFMPEG_CONFIGS["MAX_MUTE_QUEUE_VAL"] is not None: 
            cmd.extend([FFMPEG_COMMANDS.MAX_MUTE_QUEUE, str(FFMPEG_CONFIGS["MAX_MUTE_QUEUE_VAL"])])
    else:
        cmd.extend([
            FFMPEG_COMMANDS.VIDEO_CODEC, FFMPEG_CONFIGS["CPU_CODEC"],
            FFMPEG_COMMANDS.PRESET, FFMPEG_CONFIGS["CPU_PRESET"],
            FFMPEG_COMMANDS.CONSTANT_RATE_FACTOR, FFMPEG_CONFIGS["CPU_CRF"],
            FFMPEG_COMMANDS.PIXEL_FORMAT, FFMPEG_CONFIGS["PIX_FMT"]
        ])

    if FFMPEG_CONFIGS["GOP_SIZE"] is not None:
        gop_size = int(FFMPEG_CONFIGS["GOP_SIZE"]) * 2
          # Set GOP size to 2 seconds worth of frames
        cmd.extend(["-g", str(gop_size)])

    final = [item for item in cmd if item not in remove_flags]

    if bitrate is not None:
        final.extend([FFMPEG_COMMANDS.VIDEO_BITRATE, str(bitrate)])

    final.extend(color_tags)
    final.append(output_video_path)
    return final

def get_ffmpeg_exact_cut_cmd(input_path: str, output_path: str, start_time: str, end_time: str) -> list[str]:
    """Build command for a precise, re-encoded cut."""
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")
    return [
        FFMPEG_PATH,
        FFMPEG_COMMANDS.SEEK, start_time,
        FFMPEG_COMMANDS.INPUT, input_path,
        FFMPEG_COMMANDS.TO, end_time,
        FFMPEG_COMMANDS.VIDEO_FILTER, FFMPEG_FLAGS.SET_PTS_TO_START,
        FFMPEG_COMMANDS.AUDIO_FILTER, FFMPEG_FLAGS.ASET_PTS_TO_START,
        FFMPEG_COMMANDS.VIDEO_CODEC, FFMPEG_CONFIGS["CPU_CODEC"], # Re-encode for accuracy
        FFMPEG_COMMANDS.PRESET, FFMPEG_CONFIGS["CPU_PRESET"],
        FFMPEG_COMMANDS.CONSTANT_RATE_FACTOR, FFMPEG_CONFIGS["CPU_CRF"],
        FFMPEG_COMMANDS.AUDIO_CODEC, FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], # Re-encode audio
        FFMPEG_COMMANDS.AUDIO_BITRATE, FFMPEG_CONFIGS["AUDIO_BITRATE_192K"],
        FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        output_path
    ]

def get_ffmpeg_snapshot_cmd(input_path: str, output_path: str, time: str, quality: int, format: str) -> list[str]:
    """Build command to take a single snapshot."""
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")
    cmd = [
        FFMPEG_PATH,
        FFMPEG_COMMANDS.SEEK, time,
        FFMPEG_COMMANDS.INPUT, input_path,
        FFMPEG_COMMANDS.FRAMES_VIDEO, "1",
    ]
    if format.lower() == 'jpg':
        cmd.extend([FFMPEG_COMMANDS.QUALITY, str(quality)]) # Quality for JPG (1-31, lower is better)
    cmd.append(output_path)
    return cmd

def get_ffmpeg_crop_cmd(is_gpu = True, bitrate: str = None, filter_str: str = None, timescale: str = None, fps: str = None) -> list[str]:
    # 1. Declare the CQ/CRF flags to remove when a bitrate is given
    remove_flags = set()
    if bitrate:
        remove_flags = {
            getattr(FFMPEG_COMMANDS, "CQ_OPTION", None),
            FFMPEG_CONFIGS.get("CQ"),
            getattr(FFMPEG_COMMANDS, "CONSTANT_RATE_FACTOR", None),
            FFMPEG_CONFIGS.get("CPU_CRF")
        } - {None}

    # timescale
    my_timescale = timescale if timescale is not None else FFMPEG_CONFIGS["DEFAULT_TIMESCALE"]
    
    fps_rounded = my_round(float(Fraction(fps)))

    # Changed to:
    filter = filter_str if filter_str is not None else "crop={w}:{h}:{x}:{y}"
    if fps != None:
        filter += f",fps={fps_rounded}"
    print(f"Using filter: {filter}")
    
    # 2. Template CPU
    FFMPEG_CROP_CPU_CMD = [
        FFMPEG_PATH, FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        "-i", "{input_path}",
        FFMPEG_COMMANDS.VIDEO_FILTER_L, filter,
        FFMPEG_COMMANDS.PRESET, FFMPEG_CONFIGS["CPU_PRESET"],
        FFMPEG_COMMANDS.AUDIO_CODEC, "copy",
        FFMPEG_COMMANDS.VIDEO_CODEC, VIDEO_CODECS.CPU_H264,
        FFMPEG_COMMANDS.CONSTANT_RATE_FACTOR, FFMPEG_CONFIGS["CPU_CRF"],
        FFMPEG_COMMANDS.VIDEO_TRACK_TIMESCALE, my_timescale,
        FFMPEG_COMMANDS.MAX_MUTE_QUEUE, FFMPEG_CONFIGS["MAX_MUTE_QUEUE_VAL"],
        FFMPEG_COMMANDS.PROFILE, FFMPEG_CONFIGS["PROFILE_VAL"],
        "{output_path}"
    ]

    # 3. Template GPU (NVIDIA NVENC)
    FFMPEG_CROP_GPU_CMD = [
        FFMPEG_PATH, FFMPEG_COMMANDS.HARDWARE_ACCE, FFMPEG_CONFIGS["HWACCEL_CUDA"],
        FFMPEG_COMMANDS.OVERWRITE_OUTPUT,
        "-i", "{input_path}",
        FFMPEG_COMMANDS.VIDEO_FILTER_L, filter,
        FFMPEG_COMMANDS.PRESET, FFMPEG_CONFIGS["NVENC_PRESET"],
        FFMPEG_COMMANDS.AUDIO_CODEC, "copy",
        FFMPEG_COMMANDS.VIDEO_CODEC, VIDEO_CODECS.NVENC_H264,
        FFMPEG_COMMANDS.RC_OPTION, FFMPEG_CONFIGS["RC_VALUE"],
        FFMPEG_COMMANDS.MULTIPASS_OPTION , FFMPEG_CONFIGS["MULTIPASS_VAL"],
        FFMPEG_COMMANDS.CQ_OPTION, FFMPEG_CONFIGS["CQ"],
        FFMPEG_COMMANDS.SPATIAL_AQ, FFMPEG_CONFIGS["SPATIAL_VAL"],
        FFMPEG_COMMANDS.TEMPORAL_AQ, FFMPEG_CONFIGS["TEMPORAL_VAL"],
        FFMPEG_COMMANDS.VIDEO_TRACK_TIMESCALE, my_timescale,
        FFMPEG_COMMANDS.PROFILE, FFMPEG_CONFIGS["PROFILE_VAL"],
        "{output_path}"
    ]

    # 4. Pick the template and filter out conflicting flags
    raw_cmd = FFMPEG_CROP_GPU_CMD if is_gpu else FFMPEG_CROP_CPU_CMD
    cmd = [item for item in raw_cmd if item not in remove_flags]

    # 5. Insert "-b:v <bitrate>" before "{output_path}"
    if bitrate:
        out_idx = cmd.index("{output_path}") if "{output_path}" in cmd else len(cmd) - 1
        cmd.insert(out_idx, "-b:v")
        cmd.insert(out_idx + 1, bitrate)

    return cmd


def get_ffmpeg_export_cmd(input_path: str, output_path: str, options: dict) -> list[str]:
    """Build command for exporting with various options (FPS, tracks, metadata)."""
    if not FFMPEG_PATH:
        raise FileNotFoundError("FFmpeg executable not found. Please install it and add to your PATH.")
    cmd = [FFMPEG_PATH, FFMPEG_COMMANDS.INPUT, input_path]

    # Video and Audio filters
    video_filters = []
    if options.get("fps"):
        video_filters.append(f'fps={options["fps"]}')

    if video_filters:
        cmd.extend(["-filter:v", ",".join(video_filters)])

    # Track handling
    if options.get('remove_audio'):
        cmd.append("-an")
    elif options.get('keep_audio', True):
        cmd.extend([FFMPEG_COMMANDS.MAP, "0:a?"])

    if options.get('remove_video'):
        cmd.append("-vn")
    elif options.get('keep_video', True):
        cmd.extend([FFMPEG_COMMANDS.MAP, "0:v?"])

    # Codec selection
    if not video_filters and not options.get('remove_audio') and not options.get('remove_video'):
        cmd.extend([FFMPEG_COMMANDS.COPY_CODEC, "copy"]) # Default to stream copy if no filters/track removal
    else:
        cmd.extend([FFMPEG_COMMANDS.VIDEO_CODEC, FFMPEG_CONFIGS["CPU_CODEC"], FFMPEG_COMMANDS.PRESET, FFMPEG_CONFIGS["CPU_PRESET"], FFMPEG_COMMANDS.CONSTANT_RATE_FACTOR, FFMPEG_CONFIGS["CPU_CRF"]])
        if not options.get('remove_audio'):
            cmd.extend([FFMPEG_COMMANDS.AUDIO_CODEC, FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], FFMPEG_COMMANDS.AUDIO_BITRATE, FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]) # Re-encode audio if video is re-encoded

    # Metadata
    if options.get('metadata'):
        cmd.extend([FFMPEG_COMMANDS.MAP_METADATA, "-1"]) # Clear existing metadata
        for meta in options['metadata'].split('\n'):
            if '=' in meta:
                key, value = meta.split('=', 1)
                cmd.extend([FFMPEG_COMMANDS.METADATA, f'{key.strip()}={value.strip()}'])
    else:
        cmd.extend([FFMPEG_COMMANDS.MAP_METADATA, "0"]) # Keep original metadata

    cmd.extend([FFMPEG_COMMANDS.OVERWRITE_OUTPUT, output_path])
    return cmd
