# Author: Banh Vinh (@apacheservices68)
"""Layers (text or picture) whose values change between keyframes, like the keyframes of Kdenlive. No Qt here."""
import bisect
import os
import uuid
from dataclasses import dataclass, field
from fractions import Fraction

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.i18n import _
from app.services import speed_service

KIND_TEXT = "text"
KIND_IMAGE = "image"
KIND_PIXELATE = "pixelate"  # 12072026 An area of the video made blocky; it has no picture of its own

# 12062026 The numbers a keyframe holds. A picture keeps its four corners as q0..q7 (x0, y0, x1, y1 ...).
TEXT_FIELDS = ("x", "y", "font_size", "angle", "opacity")
IMAGE_FIELDS = tuple(f"q{i}" for i in range(8)) + ("opacity",)
PIXELATE_FIELDS = ("x", "y", "w", "h", "angle")  # 12222026 x, y, w, h are the upright area; it turns around its centre
# 12222026 Projects saved before pixelate areas could turn have no angle
FIELD_DEFAULTS = {KIND_PIXELATE: {"angle": 0.0}}
FIELDS = {KIND_TEXT: TEXT_FIELDS, KIND_IMAGE: IMAGE_FIELDS, KIND_PIXELATE: PIXELATE_FIELDS}
MIN_BOX = 8.0  # smallest width or height of a pixelate area
MIN_BLOCK, MAX_BLOCK, DEFAULT_BLOCK = 2, 500, 16  # block size in pixels

# 12072026 A player stops on frame boundaries, up to about one frame (40 ms at 24 fps) away from the time asked for,
# so a playhead this close to a keyframe counts as standing on it. Next / previous would otherwise get stuck.
SAME_TIME = 0.05  # seconds
MIN_FONT_SIZE = 1.0

# 12072026 How the values change between two keyframes; one choice for the whole layer
INTERP_LINEAR = "linear"
INTERP_DISCRETE = "discrete"  # holds the value until the next keyframe, then jumps
INTERP_SMOOTH = "smooth"  # a smooth curve through the keyframes
INTERPOLATIONS = (INTERP_LINEAR, INTERP_DISCRETE, INTERP_SMOOTH)

TEXT_STATIC_DEFAULTS = {"text": "Text", "font_family": "DejaVu Sans", "color": "#ffffff",
                        "border_color": "#000000", "border": 12}


@dataclass
class Keyframe:
    time: float  # seconds
    values: dict = field(default_factory=dict)


@dataclass
class Layer:
    id: str
    kind: str
    static: dict  # what never changes: text, font and colors for a text; the file path for a picture
    keyframes: list = field(default_factory=list)  # always sorted by time
    start: float = 0.0  # visible from this second
    end: float = None  # until this second; None means the end of the video
    interp: str = INTERP_LINEAR


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def new_text_layer(at: float, x: float, y: float, static: dict = None, font_size: float = 48.0) -> Layer:
    values = {"x": x, "y": y, "font_size": font_size, "angle": 0.0, "opacity": 1.0}
    layer = Layer(new_id(), KIND_TEXT, {**TEXT_STATIC_DEFAULTS, **(static or {})}, start=max(0.0, at))
    layer.keyframes = [Keyframe(max(0.0, at), values)]
    return layer


def new_image_layer(at: float, path: str, quad: list, opacity: float = 1.0) -> Layer:
    values = {f"q{i}": float(v) for i, v in enumerate(quad)}
    values["opacity"] = opacity
    layer = Layer(new_id(), KIND_IMAGE, {"path": path}, start=max(0.0, at))
    layer.keyframes = [Keyframe(max(0.0, at), values)]
    return layer


def new_pixelate_layer(at: float, rect: tuple, block_x: int = DEFAULT_BLOCK, block_y: int = DEFAULT_BLOCK,
                       interp: str = INTERP_LINEAR) -> Layer:
    """A pixelate area, rect = (x, y, w, h). The block size and the interpolation are fixed when it is made."""
    x, y, w, h = rect
    static = {"block_x": clamp_block(block_x), "block_y": clamp_block(block_y)}
    layer = Layer(new_id(), KIND_PIXELATE, static, start=max(0.0, at),
                  interp=interp if interp in INTERPOLATIONS else INTERP_LINEAR)
    layer.keyframes = [Keyframe(max(0.0, at), {"x": float(x), "y": float(y), "w": max(MIN_BOX, float(w)),
                                               "h": max(MIN_BOX, float(h)), "angle": 0.0})]
    return layer


def clamp_block(value) -> int:
    number = _number(value, DEFAULT_BLOCK)
    return int(min(MAX_BLOCK, max(MIN_BLOCK, round(number))))


# ---- reading values ----
def _lerp(a: float, b: float, amount: float) -> float:
    return a + (b - a) * amount


def values_at(layer: Layer, t: float) -> dict:
    """
    Values at time `t`: straight lines between two keyframes. Before the first and after the last
    keyframe the nearest one is held, so a layer with a single keyframe simply stays where it is.
    """
    keys = layer.keyframes
    if not keys:
        return {}
    if t <= keys[0].time:
        return dict(keys[0].values)
    if t >= keys[-1].time:
        return dict(keys[-1].values)
    index = bisect.bisect_right([key.time for key in keys], t)
    before, after = keys[index - 1], keys[index]
    amount = (t - before.time) / (after.time - before.time)
    if layer.interp == INTERP_DISCRETE:
        return dict(before.values)
    if layer.interp == INTERP_SMOOTH:
        return _smooth(keys, index - 1, amount)
    return {name: _lerp(value, after.values.get(name, value), amount) for name, value in before.values.items()}


def _smooth(keys: list, i: int, amount: float) -> dict:
    """12072026 Cubic Hermite between keys[i] and keys[i + 1]; the slope at a keyframe follows its two neighbours."""
    a, b = keys[i], keys[i + 1]
    span = b.time - a.time
    h00, h10 = 2 * amount ** 3 - 3 * amount ** 2 + 1, amount ** 3 - 2 * amount ** 2 + amount
    h01, h11 = -2 * amount ** 3 + 3 * amount ** 2, amount ** 3 - amount ** 2

    def slope(index: int, name: str) -> float:
        low, high = keys[max(0, index - 1)], keys[min(len(keys) - 1, index + 1)]
        return (high.values.get(name, 0.0) - low.values.get(name, 0.0)) / (high.time - low.time)

    result = {}
    for name, start in a.values.items():
        end = b.values.get(name, start)
        result[name] = h00 * start + h10 * span * slope(i, name) + h01 * end + h11 * span * slope(i + 1, name)
    if "opacity" in result:  # a curve can overshoot
        result["opacity"] = min(1.0, max(0.0, result["opacity"]))
    if "font_size" in result:
        result["font_size"] = max(MIN_FONT_SIZE, result["font_size"])
    for name in ("w", "h"):
        if name in result:
            result[name] = max(MIN_BOX, result[name])
    return result


def visible_at(layer: Layer, t: float) -> bool:
    return t >= layer.start and (layer.end is None or t < layer.end)


def keyframe_at(layer: Layer, t: float, tolerance: float = SAME_TIME):
    """The keyframe the playhead stands on, or None."""
    return next((key for key in layer.keyframes if abs(key.time - t) <= tolerance), None)


def neighbour_times(layer: Layer, t: float, tolerance: float = SAME_TIME) -> tuple:
    """(time of the previous keyframe or None, time of the next keyframe or None), not counting one under `t`."""
    before = [key.time for key in layer.keyframes if key.time < t - tolerance]
    after = [key.time for key in layer.keyframes if key.time > t + tolerance]
    return (before[-1] if before else None), (after[0] if after else None)


# ---- changing keyframes ----
def set_keyframe(layer: Layer, t: float, values: dict, tolerance: float = SAME_TIME) -> Keyframe:
    """Add a keyframe at `t`, or update the one already there. Missing values are taken from the current curve."""
    t = max(0.0, t)
    merged = {**values_at(layer, t), **values}
    if layer.kind == KIND_TEXT:
        merged["font_size"] = max(MIN_FONT_SIZE, merged.get("font_size", MIN_FONT_SIZE))
    if layer.kind == KIND_PIXELATE:
        merged["w"] = max(MIN_BOX, merged.get("w", MIN_BOX))
        merged["h"] = max(MIN_BOX, merged.get("h", MIN_BOX))
    else:
        merged["opacity"] = min(1.0, max(0.0, merged.get("opacity", 1.0)))
    existing = keyframe_at(layer, t, tolerance)
    if existing is not None:
        existing.values = merged
        return existing
    key = Keyframe(t, merged)
    layer.keyframes.append(key)
    layer.keyframes.sort(key=lambda item: item.time)
    return key


def remove_keyframe(layer: Layer, t: float, tolerance: float = SAME_TIME) -> bool:
    """
    Remove the keyframe at `t`. The last one stays: a layer always keeps one, so it never loses its shape.
    Returns whether something was removed.
    """
    key = keyframe_at(layer, t, tolerance)
    if key is None or len(layer.keyframes) <= 1:
        return False
    layer.keyframes.remove(key)
    return True


def cut_at(layer: Layer, t: float, tolerance: float = SAME_TIME) -> str:
    """
    12072026 Delete a layer from time `t` on: it stays up to `t` and is gone from `t`, like a clip cut at the playhead.
    Returns "cut" when the layer now ends at `t`, or "remove" when nothing of it would be left before `t`
    (the playhead is at or before its start, or already past its end) and the whole layer should go.
    """
    if t <= layer.start + tolerance or (layer.end is not None and t >= layer.end - tolerance):
        return "remove"
    layer.end = t
    return "cut"


def is_animated(layer: Layer) -> bool:
    """Whether the values differ between keyframes, i.e. whether the layer moves at all."""
    keys = layer.keyframes
    return any(key.values != keys[0].values for key in keys[1:])


# ---- what is on screen ----
def signature(layers: list, t: float) -> tuple:
    """12062026 Everything that decides how the frame looks at `t`; equal signatures mean an equal picture."""
    parts = []
    for layer in layers:
        if visible_at(layer, t) and layer.keyframes:
            values = values_at(layer, t)
            parts.append((layer.id, tuple(round(values.get(name, 0.0), 3) for name in FIELDS[layer.kind])))
    return tuple(parts)


# ---- export ----
NVENC_CQ = "23"


def output_path(video_path: str) -> str:
    """<name>_kf.mp4, with a number added if that name is taken."""
    base = os.path.splitext(video_path)[0]
    candidate = f"{base}_kf.mp4"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{base}_kf_{number}.mp4"
        number += 1
    return candidate


def frame_count(duration: float, fps: Fraction) -> int:
    return max(1, int(-(-duration * fps.numerator // fps.denominator)))


def pixelate_layers(layers: list) -> list:
    return [layer for layer in layers if layer.kind == KIND_PIXELATE and layer.keyframes]


def drawn_layers(layers: list) -> list:
    """The text and picture layers, which are drawn onto the overlay frame."""
    return [layer for layer in layers if layer.kind != KIND_PIXELATE]


def pixelate_filter(width: int, height: int, blocks: list) -> str:
    """
    12072026 The filter graph. The piped frame is the overlay on top, then one mask picture per pixelate area
    below it (white where the area is, black elsewhere). For each area the video is made blocky as a whole
    (shrunk, then enlarged without smoothing) and laid over the video only where its mask is white.
    `blocks` is [(block_x, block_y)] in the same order as the masks.
    """
    parts = []
    count = len(blocks)
    if count:
        parts.append(f"[1:v]split={count + 1}" + "".join(f"[s{i}]" for i in range(count + 1)))
        parts.append(f"[s0]crop={width}:{height}:0:0[ov]")
        for i in range(count):
            parts.append(f"[s{i + 1}]crop={width}:{height}:0:{height * (i + 1)},format=gray[m{i}]")
    current = "0:v"
    for i, (block_x, block_y) in enumerate(blocks):
        small_w, small_h = max(1, round(width / block_x)), max(1, round(height / block_y))
        parts.append(f"[{current}]split[a{i}][b{i}]")
        parts.append(f"[b{i}]scale={small_w}:{small_h}:flags=area,scale={width}:{height}:flags=neighbor,"
                     f"format=yuva420p[p{i}]")
        parts.append(f"[p{i}][m{i}]alphamerge[q{i}]")
        parts.append(f"[a{i}][q{i}]overlay=0:0:format=auto[v{i}]")
        current = f"v{i}"
    source = "1:v" if not count else "ov"
    parts.append(f"[{current}][{source}]overlay=0:0:format=auto:eof_action=pass[v]")
    return ";".join(parts)


def validate_layers(layers: list) -> None:
    if not layers:
        raise ValueError(_("Add at least one text or picture layer."))


def build_command(video_path: str, out_path: str, width: int, height: int, fps: Fraction,
                  use_gpu: bool, blocks: list = ()) -> list[str]:
    """
    12062026 The layers are drawn frame by frame and sent to FFmpeg as raw BGRA on stdin; FFmpeg lays them over
    the video and encodes. The overlay frames and the video are matched by their position in time.
    """
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    cmd = [FFMPEG_PATH, "-y", "-i", video_path,
           "-f", "rawvideo", "-pix_fmt", "bgra", "-video_size", f"{width}x{height * (1 + len(blocks))}",
           "-framerate", f"{fps.numerator}/{fps.denominator}", "-i", "pipe:0",
           "-filter_complex", pixelate_filter(width, height, list(blocks)),
           "-map", "[v]", "-map", "0:a?"]
    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"], "-cq", NVENC_CQ, "-b:v", "0"]
        if fps.denominator != 1:
            # 12062026 Same as the other tools: NVENC B-frames with a fractional fps leave a negative first DTS
            cmd += ["-bf", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"],
                "-crf", FFMPEG_CONFIGS["CPU_CRF"]]
    cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"]]
    if fps.denominator != 1:
        cmd += ["-video_track_timescale", str(speed_service.track_timescale(fps))]
    cmd += ["-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"],
            "-movflags", "+faststart", out_path]
    return cmd


# ---- saved data ----
def to_data(layers: list) -> list:
    return [{
        "id": layer.id,
        "kind": layer.kind,
        "static": dict(layer.static),
        "start": round(layer.start, 3),
        "end": None if layer.end is None else round(layer.end, 3),
        "interp": layer.interp,
        "keyframes": [{"time": round(key.time, 3), "values": {k: round(v, 4) for k, v in key.values.items()}}
                      for key in layer.keyframes],
    } for layer in layers]


def _number(value, default=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if number == number and abs(number) != float("inf") else default  # no NaN or infinity


def from_data(data) -> list:
    """Layers from saved data; a layer or keyframe that is damaged is skipped, the rest is kept."""
    layers = []
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict) or item.get("kind") not in FIELDS or not isinstance(item.get("static"), dict):
            continue
        kind = item["kind"]
        keys = []
        for raw in item.get("keyframes") if isinstance(item.get("keyframes"), list) else []:
            if not isinstance(raw, dict) or not isinstance(raw.get("values"), dict):
                continue
            time = _number(raw.get("time"))
            defaults = FIELD_DEFAULTS.get(kind, {})
            values = {name: _number(raw["values"].get(name, defaults.get(name))) for name in FIELDS[kind]}
            if time is None or time < 0 or any(value is None for value in values.values()):
                continue
            keys.append(Keyframe(time, values))
        if not keys:
            continue
        keys.sort(key=lambda key: key.time)
        start = _number(item.get("start"), 0.0)
        end = _number(item.get("end"))
        layer_id = item.get("id") if isinstance(item.get("id"), str) and item["id"] else new_id()
        static = dict(item["static"])
        if kind == KIND_PIXELATE:
            static = {**{k: v for k, v in static.items() if k == "name" and isinstance(v, str)},
                      "block_x": clamp_block(static.get("block_x")), "block_y": clamp_block(static.get("block_y"))}
            for key in keys:
                key.values["w"], key.values["h"] = max(MIN_BOX, key.values["w"]), max(MIN_BOX, key.values["h"])
        interp = item.get("interp") if item.get("interp") in INTERPOLATIONS else INTERP_LINEAR
        layers.append(Layer(layer_id, kind, static, keys, max(0.0, start),
                            end if end is not None and end > start else None, interp))
    return layers
