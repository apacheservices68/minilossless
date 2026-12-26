# Author: Banh Vinh (@apacheservices68)
"""
12222026 Quality, codec and resolution of the exports that encode the picture again (v2 interface).

Every tool builds its FFmpeg command as before; adapt() then changes the encoder part of it. With the default options
the command is returned untouched, so v1, which never calls use(), exports exactly as it always did. Quality is a
share of the bitrate of the source, because a fixed quality number (CQ/CRF) can make a file larger than the source.
"""
import os
from dataclasses import dataclass

from app.core.constants import VIDEO_CODECS
from app.core.helpers import get_media_info, get_source_streams

SOURCE, HIGH, MEDIUM, SMALL = "source", "high", "medium", "small"
H264, H265 = "h264", "h265"
HEIGHTS = (0, 1080, 720, 480)  # 0: as the source

BITRATE_SHARE = {SOURCE: 1.0, HIGH: 1.5, MEDIUM: 0.7, SMALL: 0.4}
FALLBACK_NUMBER = {SOURCE: "26", HIGH: "22", MEDIUM: "28", SMALL: "32"}  # only when the source bitrate is unknown
# Bits needed for the same picture, H.264 = 1
CODEC_COST = {"hevc": 0.65, "vp9": 0.65, "av1": 0.5, H264: 1.0, H265: 0.65}
MIN_BITRATE = 300_000
H265_EXTENSIONS = (".mp4", ".mov", ".m4v", ".mkv", ".ts", ".mts", ".m2ts")
MP4_EXTENSIONS = (".mp4", ".mov", ".m4v")
RATE_FLAGS = ("-b:v", "-cq", "-crf", "-qp", "-maxrate", "-maxrate:v", "-bufsize", "-bufsize:v")
GPU_CODECS = {H264: VIDEO_CODECS.NVENC_H264, H265: VIDEO_CODECS.NVENC_HEVC}
CPU_CODECS = {H264: VIDEO_CODECS.CPU_H264, H265: "libx265"}


@dataclass(frozen=True)
class ExportOptions:
    quality: str = SOURCE
    codec: str = H264
    height: int = 0  # limit of the shorter side; a smaller video is never enlarged


DEFAULT = ExportOptions()
PRESETS = {
    "source": DEFAULT,
    "tiktok": ExportOptions(HIGH, H264, 1080),
    "youtube": ExportOptions(HIGH, H264, 0),
    "chat": ExportOptions(SMALL, H264, 720),
}
_current = DEFAULT


def use(options: ExportOptions):
    """The options of the jobs started from now on."""
    global _current
    _current = options


def current() -> ExportOptions:
    """A worker reads this once, when it is made: a later change does not touch a running job."""
    return _current


def preset_of(options: ExportOptions) -> str:
    """The name of the preset with these options, or ""."""
    return next((name for name, preset in PRESETS.items() if preset == options), "")


def scaled(size: tuple, height: int) -> tuple:
    """12262026 The size after _with_scale: the shorter side is `height` at most, both sides even. 0: as it is."""
    short = min(size)
    if not height or height >= short:
        return tuple(size)
    return tuple(height if side == short else int(side * height / short / 2 + 0.5) * 2 for side in size)


def adapt(cmd: list, options: ExportOptions, source_path: str, size: tuple = None, resize: bool = True) -> list:
    """
    The command with its encoder part changed. `size`: of the picture the command makes, when it is not the size of
    the source. `resize=False`: the tool itself sets the size (Resize), so the resolution is not used.
    """
    if options == DEFAULT or (not resize and options == ExportOptions(height=options.height)):
        return cmd
    out_path = cmd[-1]
    start = _output_start(cmd)
    head, output = list(cmd[:start]), list(cmd[start:-1])
    gpu = "nvenc" in output[_codec_index(output)]
    extension = os.path.splitext(out_path)[1].lower()
    codec = options.codec if extension in H265_EXTENSIONS else H264

    source = _source(source_path)
    size = size or source["size"]
    short = min(size)
    scale = min(1.0, options.height / short) if resize and options.height and short else 1.0
    if scale < 1:
        output = _with_scale(output, options.height)
    if not (options.quality == SOURCE and codec == H264 and _bitrate(output) == 0):
        output = _with_rate(output, _wanted_bitrate(output, options, codec, source, size, scale), options, gpu)
    if codec == H265:
        # The profile is one of H.264; hvc1 is the name Apple players look for
        output = _without(output, ("-profile:v",))
        output[_codec_index(output)] = (GPU_CODECS if gpu else CPU_CODECS)[H265]
        if extension in MP4_EXTENSIONS:
            output += ["-tag:v", "hvc1"]
    return head + output + [out_path]


def _output_start(cmd: list) -> int:
    """Index of the first argument after the last input."""
    return max(i for i, arg in enumerate(cmd) if arg == "-i") + 2


def _codec_index(output: list) -> int:
    return next(i for i, arg in enumerate(output) if arg in ("-c:v", "-vcodec")) + 1


def _without(output: list, flags: tuple) -> list:
    result, skip = [], False
    for arg in output:
        if skip:
            skip = False
        elif arg in flags:
            skip = True
        else:
            result.append(arg)
    return result


def _bitrate(output: list) -> int:
    """The -b:v of the command in bits per second; 0 when it encodes by quality."""
    if "-b:v" not in output:
        return 0
    text = str(output[output.index("-b:v") + 1]).lower()
    unit = {"k": 1000, "m": 1_000_000}.get(text[-1:], 1)
    try:
        return int(float(text.rstrip("km")) * unit)
    except ValueError:
        return 0


def _source(path: str) -> dict:
    info = get_media_info(path) or {}
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    return {"codec": video.get("codec_name", ""), "size": (int(video.get("width") or 0), int(video.get("height") or 0)),
            "bitrate": get_source_streams(path)[0]}


def _wanted_bitrate(output, options, codec, source, size, scale) -> int:
    """0 when nothing is known about the source. The tools already count a crop or a resize into their own -b:v."""
    rate = _bitrate(output)
    if not rate:
        whole = source["size"][0] * source["size"][1]
        rate = source["bitrate"] * (size[0] * size[1] / whole if whole else 1)
    if not rate:
        return 0
    cost = CODEC_COST[codec] / CODEC_COST.get(source["codec"], 1.0)
    return max(MIN_BITRATE, int(rate * BITRATE_SHARE[options.quality] * cost * scale * scale))


def _with_rate(output, bitrate, options, gpu) -> list:
    output = _without(output, RATE_FLAGS)
    if bitrate:
        return output + ["-b:v", str(bitrate), "-maxrate", str(bitrate * 3 // 2), "-bufsize", str(bitrate * 2)]
    number = FALLBACK_NUMBER[options.quality]
    return output + (["-cq", number, "-b:v", "0"] if gpu else ["-crf", number])


def _with_scale(output, height) -> list:
    """Limit the shorter side, keep the shape, and keep both sides even."""
    scale = f"scale='if(gt(iw,ih),-2,{height})':'if(gt(iw,ih),{height},-2)'"
    output = list(output)
    for flag in ("-vf", "-filter:v"):
        if flag in output:
            output[output.index(flag) + 1] += "," + scale
            return output
    if "-filter_complex" not in output:
        return ["-vf", scale] + output
    # The picture comes out of a filter graph with a name, e.g. [v]: scale it there and take the new name
    graph = output.index("-filter_complex") + 1
    label = next(arg for flag, arg in zip(output, output[1:]) if flag == "-map" and arg.startswith("["))
    output[graph] += f";{label}{scale}[export]"
    output[output.index(label, graph + 1)] = "[export]"
    return output
