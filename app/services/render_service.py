# Author: Banh Vinh (@apacheservices68)
"""
12262026 Render: the edits of all pages in one FFmpeg run, so the picture is encoded once and there is no file in between.

The order is fixed: rotate, resize, crop, blur and watermark, subtitles, sound, cut, speed, colour. The steps that move
the picture are done together after the blur, which gives the same picture as doing them first (see Geometry) and lets
the blur work on the whole frame, exactly as the export of its own page does.
What Python draws (face blur, keyframed layers) arrives on the standard input as pictures with transparency and is laid
over the video, so the untouched part of the picture never goes through RGB.
"""
import os
from dataclasses import dataclass, field, replace
from fractions import Fraction

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH, get_color_args
from app.core.helpers import FALLBACK_QUALITY, MP4_AUDIO_CODECS, get_source_streams
from app.core.i18n import _
from app.services import (
    color_service, crop_follow_service, export_options, ffmpeg_service, speed_service, steady_fps, subtitle_service,
)
from app.services import keyframe_service as kf
from app.services.audio_service import AudioService

ROTATIONS = {"Rotate 90°": "transpose=1", "Rotate 180°": "hflip,vflip", "Rotate 270°": "transpose=2",
             "Horizontal Flip": "hflip", "Vertical Flip": "vflip"}
QUARTER_TURNS = ("Rotate 90°", "Rotate 270°")
MP4_EXTENSIONS = (".mp4", ".mov", ".m4v")
EXTENSIONS = (*MP4_EXTENSIONS, ".mkv")
WATERMARK_FILE, SUBTITLE_FILE, GRAPH_FILE = "watermark.png", "subtitles.ass", "graph.txt"  # in the work folder, where FFmpeg runs
LONGEST_GRAPH = 8000  # characters on the command line; Windows takes 32767 for the whole command
LOWEST_SHARE = 0.1  # of the source bitrate, for a very small crop


def even(value: float) -> int:
    return max(2, int(round(value / 2)) * 2)


@dataclass(frozen=True)
class Geometry:
    """
    From the source picture to the finished one. `crop` is (x, y, width, height) in pixels of the source, `size` what
    the whole source is resized to before the crop; both are given for the picture that is not turned yet.
    """
    source: tuple
    crop: tuple = None
    size: tuple = None
    rotation: str = ""

    @property
    def box(self) -> tuple:
        if self.crop is None:
            return 0, 0, self.source[0] // 2 * 2, self.source[1] // 2 * 2
        x, y, width, height = self.crop
        return x, y, max(2, width // 2 * 2), max(2, height // 2 * 2)

    @property
    def turned(self) -> tuple:
        """Size of the cropped part once it is turned."""
        width, height = self.box[2:]
        return (height, width) if self.rotation in QUARTER_TURNS else (width, height)

    @property
    def output(self) -> tuple:
        if self.size is None:
            return self.turned
        width = even(self.box[2] * self.size[0] / self.source[0])
        height = even(self.box[3] * self.size[1] / self.source[1])
        return (height, width) if self.rotation in QUARTER_TURNS else (width, height)

    @property
    def scale(self) -> tuple:
        return self.output[0] / self.turned[0], self.output[1] / self.turned[1]

    def turn(self, x: float, y: float) -> tuple:
        """A point of the source, in the cropped and turned picture before it is resized."""
        left, top, width, height = self.box
        x, y = x - left, y - top
        return {"Rotate 90°": (height - y, x), "Rotate 180°": (width - x, height - y), "Rotate 270°": (y, width - x),
                "Horizontal Flip": (width - x, y), "Vertical Flip": (x, height - y)}.get(self.rotation, (x, y))

    def filters(self, follows: bool) -> list:
        parts = []
        x, y, width, height = self.box
        if follows:
            parts.append(f"sendcmd=f={crop_follow_service.COMMANDS_FILE}")
        if follows or (width, height) != tuple(self.source):
            parts.append(f"crop=w={width}:h={height}:x={x}:y={y}:exact=1")
        if self.rotation in ROTATIONS:
            parts.append(ROTATIONS[self.rotation])
        if self.output != self.turned:
            # setsar: otherwise a stretched picture is marked to be shown in its old shape
            parts.append(f"scale={self.output[0]}:{self.output[1]}:flags=lanczos,setsar=1")
        return parts


@dataclass
class RenderPlan:
    """Everything a render needs, copied when it is asked for: later edits do not touch it."""
    source: str
    output: str
    geometry: Geometry
    camera: object = None  # a crop box that follows a face (crop_follow_service.Camera)
    watermark: object = None  # QImage of overlay_size: the texts and pictures that stand still
    filters: dict = None  # options of AIPipeline.process_frame: the blur of the face or the background
    layers: list = field(default_factory=list)  # keyframed layers
    subtitles: subtitle_service.SubtitleOptions = None
    mute: dict = None  # as AudioProcessingTab.get_state()
    volume: float = 0.0  # dB
    segments: list = field(default_factory=list)  # (start, end) in seconds; empty: the whole video
    speed: speed_service.SpeedOptions = None
    color: color_service.ColorOptions = None
    options: export_options.ExportOptions = export_options.DEFAULT
    audio: bool = True
    metadata: bool = True

    @property
    def follows(self) -> bool:
        return self.camera is not None

    @property
    def overlay_size(self) -> tuple:
        """Texts are drawn at the final size. With a moving crop box they belong to the video, as the preview shows."""
        return tuple(self.geometry.source) if self.follows else self.geometry.output

    @property
    def changes_picture(self) -> bool:
        geometry = self.geometry
        return bool(self.follows or self.watermark or self.filters or self.layers or self.subtitles or self.segments
                    or self.speed or self.color or self.options != export_options.DEFAULT
                    or geometry.rotation or geometry.output != tuple(geometry.source))

    @property
    def only_cuts(self) -> bool:
        """Only the segments of the Cut page: they are taken out without encoding, as its own button does."""
        same_kind = os.path.splitext(self.source)[1].lower() == os.path.splitext(self.output)[1].lower()
        without_cut = replace(self, segments=[])
        edits_sound = (self.mute or {}).get("segments") or (self.mute or {}).get("smart_mute") or self.volume
        return bool(self.segments and same_kind and self.metadata and not edits_sound and not without_cut.changes_picture)

    @property
    def changes_anything(self) -> bool:
        return bool(self.changes_picture or self.mute or self.volume or not self.audio or not self.metadata)


@dataclass
class SourceInfo:
    fps: Fraction
    duration: float  # of the picture
    audio_duration: float  # 0: no sound
    stream: dict
    bitrate: int
    audio_codecs: list

    @property
    def frames(self) -> int:
        return max(1, int(-(-self.duration * self.fps.numerator // self.fps.denominator)))


def probe(path: str) -> SourceInfo:
    data = ffmpeg_service.get_video_info(path)
    media = speed_service.probe(path)
    stream = next(s for s in data["streams"] if s.get("codec_type") == "video")
    fps = media.fps.limit_denominator(speed_service.FPS_MAX_DENOMINATOR)
    try:
        grid = Fraction(stream.get("r_frame_rate") or 0)
    except (ValueError, ZeroDivisionError):
        grid = Fraction(0)
    if grid <= 0 or abs(fps - grid) > grid / 200:
        fps = Fraction(steady_fps.even_fps(stream.get("avg_frame_rate"), stream.get("r_frame_rate")))  # uneven (phones)
    else:
        fps = grid.limit_denominator(speed_service.FPS_MAX_DENOMINATOR)
    bitrate, codecs = get_source_streams(path)
    lead = crop_follow_service.video_offset(path)
    duration = color_service.picture_duration(path, media.duration)
    return SourceInfo(fps, min(media.duration, duration + lead) or media.duration,
                      media.audio_duration if media.has_audio else 0.0, stream, bitrate, codecs)


def frame_ranges(segments: list, info: SourceInfo) -> list:
    """The kept parts as (first frame, frame after the last), in order and without overlaps."""
    ranges = []
    for start, end in sorted(segments):
        first, last = round(start * info.fps), min(info.frames, round(end * info.fps))
        if last <= first:
            continue
        if ranges and first <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(last, ranges[-1][1]))
        else:
            ranges.append((first, last))
    if segments and not ranges:
        raise ValueError(_("The segments of the Cut page are outside the video."))
    return ranges


def kept_duration(plan: RenderPlan, info: SourceInfo) -> float:
    """Seconds after the cut, before the speed."""
    ranges = frame_ranges(plan.segments, info)
    return float(sum(last - first for first, last in ranges) / info.fps) if ranges else info.duration


def output_duration(plan: RenderPlan, info: SourceInfo) -> float:
    return kept_duration(plan, info) / (plan.speed.video_speed if plan.speed else 1.0)


def output_fps(plan: RenderPlan, info: SourceInfo) -> Fraction:
    if plan.speed is None:
        return info.fps
    return speed_service.output_fps(speed_service.MediaInfo(info.duration, info.fps, True), plan.speed)


# ---- the pictures sent by Python ----
@dataclass(frozen=True)
class PipeLayout:
    """One raw BGRA picture per frame: the blur, one mask per pixelate area, the keyframed layers, one below another."""
    source: tuple
    overlay: tuple
    blur: bool
    blocks: tuple  # (block_x, block_y) of every pixelate area
    layers: bool

    @property
    def parts(self) -> list:
        names = (["blur"] if self.blur else []) + [f"mask{i}" for i in range(len(self.blocks))]
        parts = [(name, self.source) for name in names] + ([("layers", self.overlay)] if self.layers else [])
        placed, top = [], 0
        for name, size in parts:
            placed.append((name, size, top))
            top += size[1]
        return placed

    @property
    def size(self) -> tuple:
        parts = self.parts
        return max(size[0] for _name, size, _top in parts), sum(size[1] for _name, size, _top in parts)

    def __bool__(self):
        return bool(self.parts)


def layout_of(plan: RenderPlan) -> PipeLayout:
    blocks = tuple((layer.static["block_x"], layer.static["block_y"]) for layer in kf.pixelate_layers(plan.layers))
    return PipeLayout(tuple(plan.geometry.source), plan.overlay_size, bool(plan.filters), blocks,
                      any(layer.keyframes for layer in kf.drawn_layers(plan.layers)))


# ---- the command ----
def picture_graph(plan: RenderPlan, info: SourceInfo, layout: PipeLayout, watermark_input: int) -> str:
    matrix = get_color_args(info.stream)[0] or {"bt2020nc": "bt2020"}.get(info.stream.get("color_space"), "smpte170m")
    overlay_format = f"scale=out_color_matrix={matrix}:out_range=tv,format=yuva420p"
    frames = f"{info.fps.denominator}/({info.fps.numerator}*TB)"
    graph = []
    first = f"fps={info.fps.numerator}/{info.fps.denominator}:start_time=0,setpts=N*{frames}"
    if info.stream.get("color_range") == "pc":
        first += ",scale=out_range=tv"
    graph.append(f"[0:v:0]{first},format=yuv420p[base]")
    now = "base"

    def step(text, name):
        nonlocal now
        graph.append(text.format(now=now) + f"[{name}]")
        now = name

    parts = layout.parts
    if parts:
        names = [name for name, _size, _top in parts]
        graph.append(f"[1:v]setpts=N*{frames}" + (f",split={len(parts)}" if len(parts) > 1 else "")
                     + "".join(f"[raw_{name}]" for name in names))
        for name, (width, height), top in parts:
            look = "format=gray" if name.startswith("mask") else overlay_format
            graph.append(f"[raw_{name}]crop={width}:{height}:0:{top}:exact=1,{look}[{name}]")
    if layout.blur:
        step("[{now}][blur]overlay=0:0:eof_action=pass", "blurred")
    width, height = layout.source
    for i, (block_x, block_y) in enumerate(layout.blocks):
        small = f"{max(1, round(width / block_x))}:{max(1, round(height / block_y))}"
        graph.append(f"[{now}]split[plain{i}][copy{i}]")
        graph.append(f"[copy{i}]scale={small}:flags=area,scale={width}:{height}:flags=neighbor,format=yuva420p[rough{i}]")
        graph.append(f"[rough{i}][mask{i}]alphamerge[patch{i}]")
        graph.append(f"[plain{i}][patch{i}]overlay=0:0:eof_action=pass[pixelated{i}]")
        now = f"pixelated{i}"

    def texts():
        if plan.watermark is not None:
            graph.append(f"[{watermark_input}:v]{overlay_format}[watermark]")
            step("[{now}][watermark]overlay=0:0", "marked")
        if layout.layers:
            step("[{now}][layers]overlay=0:0:eof_action=pass", "layered")

    if plan.follows:
        texts()
    moves = plan.geometry.filters(plan.follows)
    if moves:
        step("[{now}]" + ",".join(moves), "moved")
    if not plan.follows:
        texts()

    last = []
    if plan.subtitles is not None:
        last.append(subtitle_service.build_filter(SUBTITLE_FILE, subtitle_service.bundled_fonts_dir()))
    ranges = frame_ranges(plan.segments, info)
    if ranges:
        kept = "+".join(f"between(n,{start},{end - 1})" for start, end in ranges)
        last.append(f"select='{kept}',setpts=N*{frames}")
    if plan.speed is not None:
        fps = output_fps(plan, info)
        last.append(f"setpts=PTS/{speed_service.format_number(plan.speed.video_speed)},fps={fps.numerator}/{fps.denominator}")
    if plan.color is not None:
        last += filter(None, (color_service.color_filter(plan.color),
                              color_service.fade_filter("fade", plan.color, output_duration(plan, info))))
    last.append("format=yuv420p")
    step("[{now}]" + ",".join(last), "v")
    return ";".join(graph)


def sound_graph(plan: RenderPlan, info: SourceInfo) -> str:
    """"" when the sound is not touched. `plan.mute["segments"]` must be complete (the worker looks for speech)."""
    edits = []
    mute = plan.mute or {}
    if mute.get("segments"):
        edits.append(AudioService.generate_mute_filter_from_segments(None, mute["segments"], mute.get("replace_beep", False)))
    if plan.volume:
        edits.append(f"volume={plan.volume:.3f}dB,alimiter=limit=0.98")
    ranges = frame_ranges(plan.segments, info)
    fades = color_service.fade_filter("afade", plan.color, output_duration(plan, info)) if plan.color else ""
    if not (edits or ranges or plan.speed or fades):
        return ""
    # The sound starts at zero and is as long as the picture, so a cut takes the same moment out of both
    start = ["aresample=async=1:first_pts=0", *edits, f"apad=whole_dur={info.duration:.3f}"]
    graph, now = [f"[0:a:0]{','.join(start)}[sound]"], "sound"
    if ranges:
        count = len(ranges)
        if count > 1:
            graph.append(f"[sound]asplit={count}" + "".join(f"[in{i}]" for i in range(count)))
        for i, (first, last) in enumerate(ranges):
            times = f"start={float(first / info.fps):.6f}:end={float(last / info.fps):.6f}"
            graph.append(f"[{f'in{i}' if count > 1 else 'sound'}]atrim={times},asetpts=PTS-STARTPTS[part{i}]")
        graph.append("".join(f"[part{i}]" for i in range(count)) + f"concat=n={count}:v=0:a=1[joined]")
        now = "joined"
    last = []
    if plan.speed is not None:
        total = output_duration(plan, info)
        rate = plan.speed.effective_audio_speed
        last.append(speed_service.atempo_chain(rate))
        if kept_duration(plan, info) / rate < total - speed_service.LOOP_TOLERANCE:
            last.append("aloop=loop=-1:size=2147483647")  # as the Speed tool: slower picture, the sound repeats
        last.append(f"atrim=end={total:.3f}")
    if fades:
        last.append(fades)
    graph.append(f"[{now}]{','.join(last) or 'anull'}[a]")
    return ";".join(graph)


def bitrate_of(plan: RenderPlan, info: SourceInfo) -> int:
    """The bitrate of the source, less for a smaller picture. 0: unknown."""
    width, height = plan.geometry.output
    whole = plan.geometry.source[0] * plan.geometry.source[1]
    return int(info.bitrate * min(1.0, max(LOWEST_SHARE, width * height / whole)))


def build_command(plan: RenderPlan, info: SourceInfo, layout: PipeLayout, out_path: str, use_gpu: bool) -> list:
    """FFmpeg runs in the work folder that holds the watermark, the subtitles and the moves of the crop box."""
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    out_path = os.path.abspath(out_path)
    extension = os.path.splitext(out_path)[1].lower()
    cmd = [FFMPEG_PATH, "-y", "-i", os.path.abspath(plan.source)]
    if layout:
        cmd += ["-f", "rawvideo", "-pix_fmt", "bgra", "-video_size", "{}x{}".format(*layout.size),
                "-framerate", f"{info.fps.numerator}/{info.fps.denominator}", "-i", "pipe:0"]
    if plan.watermark is not None:
        cmd += ["-i", WATERMARK_FILE]
    has_sound = plan.audio and bool(info.audio_duration) and not (plan.mute or {}).get("mute_all")
    sound = sound_graph(plan, info) if has_sound else ""
    if plan.changes_picture:
        picture = picture_graph(plan, info, layout, 2 if layout else 1)
        cmd += ["-filter_complex", ";".join(filter(None, (picture, sound))), "-map", "[v]"]
    else:
        cmd += (["-filter_complex", sound] if sound else []) + ["-map", "0:v:0"]
    if has_sound:
        cmd += ["-map", "[a]" if sound else "0:a?"]
    if not plan.metadata:
        cmd += ["-map_metadata", "-1"]

    if plan.changes_picture:
        fps, bitrate = output_fps(plan, info), bitrate_of(plan, info)
        rate = ["-b:v", str(bitrate), "-maxrate", str(bitrate * 3 // 2), "-bufsize", str(bitrate * 2)]
        if use_gpu:
            cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                    "-rc", FFMPEG_CONFIGS["RC_VALUE"]] + (rate if bitrate else ["-cq", FALLBACK_QUALITY, "-b:v", "0"])
            if fps.denominator != 1 or plan.speed is not None:
                cmd += ["-bf", "0"]  # see speed_service: NVENC B-frames would push the first DTS back
        else:
            cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"]]
            cmd += rate if bitrate else ["-crf", FALLBACK_QUALITY]
        cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"], *color_tags(info.stream)]
        if extension in MP4_EXTENSIONS:
            cmd += ["-video_track_timescale", str(speed_service.track_timescale(fps))]
    else:
        cmd += ["-c:v", "copy"]
    if has_sound:
        copies = not sound and (extension == ".mkv" or all(codec in MP4_AUDIO_CODECS for codec in info.audio_codecs))
        cmd += ["-c:a", "copy"] if copies else [
            "-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]
    else:
        cmd += ["-an"]
    if extension in MP4_EXTENSIONS:
        cmd += ["-movflags", "+faststart"]
    cmd.append(out_path)
    if plan.changes_picture:
        cmd = export_options.adapt(cmd, plan.options, plan.source, plan.geometry.output)
    return cmd


def move_long_graph(cmd: list, folder: str) -> list:
    """With hundreds of segments the command is too long for Windows: FFmpeg reads the filters from a file instead."""
    if "-filter_complex" not in cmd:
        return cmd
    place = cmd.index("-filter_complex")
    if len(cmd[place + 1]) <= LONGEST_GRAPH:
        return cmd
    with open(os.path.join(folder, GRAPH_FILE), "w", encoding="utf-8") as file:
        file.write(cmd[place + 1])
    return cmd[:place] + ["-filter_complex_script", GRAPH_FILE] + cmd[place + 2:]


def color_tags(stream: dict) -> list:
    """The picture stays in the colour system of the source, so its tags stay true, HDR too."""
    tags = []
    for flag, key in (("-colorspace", "color_space"), ("-color_primaries", "color_primaries"),
                      ("-color_trc", "color_transfer")):
        if stream.get(key) not in (None, "", "unknown", "reserved", "gbr"):
            tags += [flag, stream[key]]
    return tags + (["-color_range", "tv"] if tags else [])


def decode_command(source: str, fps: Fraction) -> list:
    """The frames for the blur: the same filter as in picture_graph, so picture N here is picture N there."""
    return [FFMPEG_PATH, "-v", "error", "-i", os.path.abspath(source), "-map", "0:v:0",
            "-vf", f"fps={fps.numerator}/{fps.denominator}:start_time=0", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
