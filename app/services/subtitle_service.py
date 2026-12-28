# Author: Banh Vinh (@apacheservices68)
"""Burn typed or loaded subtitles into a video (hard sub). No Qt in this module."""
import codecs
import os
import re
import unicodedata
from dataclasses import asdict, dataclass, field, replace
from fractions import Fraction

from app.core.constants import DEFAULT_FONT_PATH
from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.helpers import FALLBACK_QUALITY, MP4_AUDIO_CODECS, get_display_size, get_source_streams
from app.core.i18n import _
from app.services import ffmpeg_service, speed_service

DEFAULT_SIZE_PERCENT = 5.0  # font size as a percent of the video height
DEFAULT_POS = (0.5, 0.85)  # centre of the text, as a fraction of the frame
DEFAULT_COLOR = "#FFFFFF"
DEFAULT_OUTLINE_COLOR = "#000000"
DEFAULT_OUTLINE_WIDTH = 6.0  # outline thickness as a percent of the font size
DEFAULT_HIGHLIGHT_COLOR = "#FFCC00"
DEFAULT_BG_COLOR = "#000000"
DEFAULT_BG_OPACITY = 0.0  # percent; 0 = no background box
BG_PADDING_PERCENT = 15.0  # space between the text and the edge of the box, as a percent of the font size
WRAP_MARGIN_PERCENT = 5.0  # 12092026 Text wraps inside the frame, this much space left on each side (percent of the width)
MIN_DURATION = 0.05  # seconds

_SRT_TIME = re.compile(
    r"(?:(\d+):)?(\d{1,2}):(\d{1,2})[,.](\d{1,3})\s*-->\s*(?:(\d+):)?(\d{1,2}):(\d{1,2})[,.](\d{1,3})")


@dataclass
class SubtitleWord:
    start: float  # seconds
    end: float
    text: str


@dataclass
class SubtitleLine:
    start: float  # seconds
    end: float
    text: str
    # 12092026 Per-word times from Auto caption; only used for the word highlight while they still match the text
    words: tuple = ()
    # 12092026 The look of this line (None = the default style given to build_ass); the position is part of it
    style: object = None


@dataclass
class SubtitleStyle:
    font_family: str = "DejaVu Sans"
    size_percent: float = DEFAULT_SIZE_PERCENT
    color: str = DEFAULT_COLOR
    outline_color: str = DEFAULT_OUTLINE_COLOR
    outline_width: float = DEFAULT_OUTLINE_WIDTH
    bold: bool = True
    highlight: bool = False  # 12092026 Colour the word being spoken (needs word times)
    highlight_color: str = DEFAULT_HIGHLIGHT_COLOR
    bg_color: str = DEFAULT_BG_COLOR  # 12092026 Box behind the text
    bg_opacity: float = DEFAULT_BG_OPACITY
    pos_x: float = DEFAULT_POS[0]
    pos_y: float = DEFAULT_POS[1]


@dataclass
class VideoSize:
    width: int
    height: int
    duration: float = 0.0
    fps: Fraction = Fraction(30)


@dataclass
class SubtitleOptions:
    lines: list = field(default_factory=list)
    style: SubtitleStyle = field(default_factory=SubtitleStyle)


def output_path(video_path: str) -> str:
    """<name>_sub.mp4, with a number added if that name is taken."""
    base = os.path.splitext(video_path)[0]
    candidate = f"{base}_sub.mp4"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{base}_sub_{number}.mp4"
        number += 1
    return candidate


def format_time(seconds: float) -> str:
    """12062026 mm:ss.cc for the table, e.g. 75.5 -> 01:15.50 (hours only when needed)."""
    seconds = max(0.0, seconds)
    total_cs = int(round(seconds * 100))
    hours, rest = divmod(total_cs, 360000)
    minutes, rest = divmod(rest, 6000)
    secs, cs = divmod(rest, 100)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"
    return f"{minutes:02d}:{secs:02d}.{cs:02d}"


def parse_time(text: str) -> float:
    """12062026 Accepts [h:]mm:ss[.ff], mm:ss, or plain seconds; raises ValueError otherwise."""
    text = text.strip().replace(",", ".")
    if not text:
        raise ValueError(_("Empty time."))
    parts = text.split(":")
    if len(parts) > 3:
        raise ValueError(_("Invalid time: {text}").format(text=text))
    try:
        values = [float(p) for p in parts]
    except ValueError:
        raise ValueError(_("Invalid time: {text}").format(text=text)) from None
    if any(v < 0 for v in values):
        raise ValueError(_("Invalid time: {text}").format(text=text))
    seconds = 0.0
    for value in values:
        seconds = seconds * 60 + value
    return seconds


def _srt_seconds(hours, minutes, seconds, millis) -> float:
    # 12062026 "5" after the comma means 500 ms, not 5 ms
    millis = (millis + "00")[:3]
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000.0


def parse_subtitle_text(content: str) -> list:
    """Read SRT or WebVTT text into lines. Cue numbers, WEBVTT header, NOTE blocks and tags are dropped."""
    content = content.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    for block in re.split(r"\n\s*\n", content.strip()):
        rows = block.split("\n")
        for index, row in enumerate(rows):
            match = _SRT_TIME.search(row)
            if not match:
                continue
            g = match.groups()
            start = _srt_seconds(g[0], g[1], g[2], g[3])
            end = _srt_seconds(g[4], g[5], g[6], g[7])
            text = "\n".join(r.strip() for r in rows[index + 1:] if r.strip())
            text = re.sub(r"<[^>]+>", "", text)
            if text and end > start:
                lines.append(SubtitleLine(start, end, text))
            break
    lines.sort(key=lambda line: line.start)
    return lines


def _decode_subtitles(raw: bytes) -> str:
    """12272026 Almost any bytes can be read as UTF-16, so it is taken only with a mark or with its many zero bytes."""
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16", errors="replace")
    if raw.count(0) > len(raw) / 10:
        little = raw[1::2].count(0) >= raw[::2].count(0)
        return raw.decode("utf-16-le" if little else "utf-16-be", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError:
        pass
    text = raw.decode("cp1258", errors="replace")
    # 12272026 Vietnamese has tone marks after vowels only; in Western text the same bytes are letters after any letter
    marks = [index for index, letter in enumerate(text) if unicodedata.combining(letter)]
    after_vowels = all(index and text[index - 1].lower() in "aăâeêioôơuưy" for index in marks)
    if after_vowels and (marks or any(letter in text for letter in "đĐưƯ")):
        return unicodedata.normalize("NFC", text)
    return raw.decode("cp1252", errors="replace")


def load_subtitle_file(path: str) -> list:
    """Load an .srt or .vtt file; tries UTF-8 first, then the common legacy encodings."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".srt", ".vtt"):
        raise ValueError(_("Only .srt and .vtt files are supported."))
    with open(path, "rb") as handle:
        raw = handle.read()
    lines = parse_subtitle_text(_decode_subtitles(raw))
    if not lines:
        raise ValueError(_("No subtitle lines found in this file."))
    return lines


def lines_to_data(lines: list) -> list:
    """12062026 Lines as plain JSON data; times are seconds rounded to a millisecond."""
    data = []
    for line in lines:
        item = {"start": round(line.start, 3), "end": round(line.end, 3), "text": line.text}
        if line.words:
            item["words"] = [[round(word.start, 3), round(word.end, 3), word.text] for word in line.words]
        if line.style is not None:
            item["style"] = style_to_data(line.style)
        data.append(item)
    return data


def _words_from_data(data) -> tuple:
    """Word times from saved data; anything damaged means no words at all (the line is still kept)."""
    try:
        words = tuple(SubtitleWord(float(start), float(end), str(text)) for start, end, text in data)
    except (TypeError, ValueError):
        return ()
    return words if all(word.start >= 0 and word.end >= word.start for word in words) else ()


def lines_from_data(data) -> list:
    """Lines from saved data; an entry that is damaged or has no text or a bad time is skipped."""
    lines = []
    for item in data if isinstance(data, list) else []:
        try:
            start, end, text = float(item["start"]), float(item["end"]), str(item["text"])
        except (KeyError, TypeError, ValueError):
            continue
        if text.strip() and start >= 0 and end - start >= MIN_DURATION:
            style = style_from_data(item["style"]) if isinstance(item.get("style"), dict) else None
            lines.append(SubtitleLine(start, end, text, _words_from_data(item.get("words") or []), style))
    return lines


def style_to_data(style: SubtitleStyle) -> dict:
    return asdict(style)


def style_from_data(data) -> SubtitleStyle:
    """Style from saved data. Each field is checked on its own, so one bad value only falls back to its default."""
    style = SubtitleStyle()
    if not isinstance(data, dict):
        return style

    def number(key, low, high, default):
        try:
            return min(high, max(low, float(data[key])))
        except (KeyError, TypeError, ValueError):
            return default

    def color(key, default):
        value = data.get(key)
        return value if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else default

    family = data.get("font_family")
    style.font_family = family if isinstance(family, str) and family.strip() else style.font_family
    style.size_percent = number("size_percent", 1.0, 30.0, style.size_percent)
    style.color = color("color", style.color)
    style.outline_color = color("outline_color", style.outline_color)
    style.outline_width = number("outline_width", 0.0, 30.0, style.outline_width)
    style.highlight = bool(data["highlight"]) if isinstance(data.get("highlight"), bool) else style.highlight
    style.highlight_color = color("highlight_color", style.highlight_color)
    style.bg_color = color("bg_color", style.bg_color)
    style.bg_opacity = number("bg_opacity", 0.0, 100.0, style.bg_opacity)
    style.bold = bool(data["bold"]) if isinstance(data.get("bold"), bool) else style.bold
    style.pos_x = number("pos_x", 0.0, 1.0, style.pos_x)
    style.pos_y = number("pos_y", 0.0, 1.0, style.pos_y)
    return style


def free_slot(lines: list, at: float, duration: float = 0.0, length: float = 2.0) -> tuple:
    """
    12102026 Start and end for a new line: it starts at `at`, even over another line, so it appears where the
    user is looking. It is cut short so it does not run into the next line or past the end of the video.
    """
    start = max(0.0, at)
    end = start + length
    following = [line.start for line in lines if line.start - start >= MIN_DURATION]
    if following:
        end = min(end, min(following))
    if duration > 0 and (end > duration or start >= duration - MIN_DURATION):
        end = duration
        if end - start < MIN_DURATION:
            start = max(0.0, duration - length)
    return start, end


def retext(line: SubtitleLine, text: str) -> SubtitleLine:
    """
    12092026 The line with new text. Its word times are kept so the highlight still works after a typo fix: the same
    number of words keeps every time, another number spreads the words over the same span by their length.
    """
    tokens = text.split()
    if not line.words or not tokens:
        return replace(line, text=text, words=())
    old = line.words
    if len(tokens) == len(old):
        words = tuple(SubtitleWord(word.start, word.end, token) for word, token in zip(old, tokens))
    else:
        start, end = old[0].start, max(old[-1].end, old[0].start + MIN_DURATION)
        weights = [len(token) + 1 for token in tokens]
        edges, total, done = [], float(sum(weights)), 0
        for weight in weights:
            edges.append((start + (end - start) * done / total, start + (end - start) * (done + weight) / total))
            done += weight
        words = tuple(SubtitleWord(first, last, token) for (first, last), token in zip(edges, tokens))
    return replace(line, text=text, words=words)


def retime(line: SubtitleLine, which: str, seconds: float) -> SubtitleLine:
    """
    12062026 The line with its start or end changed. A start moved past the end carries the whole line along
    (the length stays); an end before the start is pushed to the minimum length.
    """
    seconds = max(0.0, seconds)
    if which == "start":
        end, words = line.end, line.words
        if end - seconds < MIN_DURATION:
            end = seconds + max(line.end - line.start, MIN_DURATION)
            # 12102026 The whole line moved, so the word times move with it
            shift = seconds - line.start
            words = tuple(SubtitleWord(word.start + shift, word.end + shift, word.text) for word in words)
        return replace(line, start=seconds, end=end, words=words)
    return replace(line, end=max(seconds, line.start + MIN_DURATION))


def find_overlaps(lines: list) -> list:
    """Pairs of line numbers (1-based, in time order) whose times overlap; they would be drawn on top of each other."""
    ordered = sorted(enumerate(lines, 1), key=lambda item: item[1].start)
    return [(a[0], b[0]) for a, b in zip(ordered, ordered[1:]) if b[1].start < a[1].end - 1e-6]


def validate_lines(lines: list) -> None:
    if not lines:
        raise ValueError(_("Add at least one subtitle line."))
    for number, line in enumerate(lines, 1):
        if not line.text.strip():
            raise ValueError(_("Line {number} has no text.").format(number=number))
        if line.end - line.start < MIN_DURATION:
            raise ValueError(_("Line {number}: the end time must be after the start time.").format(number=number))


def _ass_time(seconds: float) -> str:
    total_cs = int(round(max(0.0, seconds) * 100))
    hours, rest = divmod(total_cs, 360000)
    minutes, rest = divmod(rest, 6000)
    secs, cs = divmod(rest, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def _ass_color(color: str, alpha: int = 0) -> str:
    """#RRGGBB -> ASS &HAABBGGRR (alpha 0 = opaque, 255 = invisible)."""
    color = color.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", color):
        raise ValueError(_("Invalid color: {color}").format(color=color))
    red, green, blue = color[0:2], color[2:4], color[4:6]
    return f"&H{alpha:02X}{blue}{green}{red}".upper()


def _ass_text(text: str) -> str:
    # 12062026 "{" starts an override block in ASS, so a typed brace must be escaped
    text = text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    return "\\N".join(row.strip() for row in text.strip().split("\n"))


def font_size_px(style: SubtitleStyle, height: int) -> int:
    return max(1, round(style.size_percent / 100.0 * height))


def wrap_rows(text: str, measure, max_width: float) -> list:
    """
    12092026 Rows of a text that fit in `max_width` (measure(row) gives a row's width). It breaks between words and
    keeps the rows about equally wide, like the burned subtitle. A single word wider than the space stays whole.
    """
    rows = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            rows.append("")
            continue

        def fit(limit):
            result, current = [], words[0]
            for word in words[1:]:
                if measure(current + " " + word) <= limit:
                    current += " " + word
                else:
                    result.append(current)
                    current = word
            return result + [current]

        greedy = fit(max_width)
        low, high = 0.0, max_width
        for _step in range(12):  # the narrowest limit that still gives the same number of rows
            middle = (low + high) / 2
            if len(fit(middle)) <= len(greedy):
                high = middle
            else:
                low = middle
        rows.extend(fit(high) if len(greedy) > 1 else greedy)
    return rows


def bg_padding_px(style: SubtitleStyle, height: int) -> float:
    return BG_PADDING_PERCENT / 100.0 * font_size_px(style, height)


def has_background(style: SubtitleStyle) -> bool:
    return style.bg_opacity > 0


def _normal_words(text: str) -> str:
    return " ".join(text.split())


def words_match(line: SubtitleLine) -> bool:
    """True when the word times still describe the text (it was not edited after Auto caption)."""
    return bool(line.words) and _normal_words(" ".join(word.text for word in line.words)) == _normal_words(line.text)


def _ass_tag_color(color: str) -> str:
    """#RRGGBB -> the "&HBBGGRR&" form used inside an override tag."""
    return "&H" + _ass_color(color)[4:] + "&"


def _highlight_events(line: SubtitleLine, style: SubtitleStyle, layer: int, place: str,
                      style_name: str = "Default") -> list:
    """
    12092026 One event per word: the whole line is drawn each time and only the word being spoken is coloured, so
    the text never moves. A word stays lit until the next one starts.
    """
    on, off = _ass_tag_color(style.highlight_color), _ass_tag_color(style.color)
    words = [_ass_text(word.text) for word in line.words]
    bounds = [line.start]
    for word in line.words[1:]:
        bounds.append(min(line.end, max(bounds[-1], word.start)))
    bounds.append(line.end)
    events = []
    for index in range(len(words)):
        start, end = bounds[index], bounds[index + 1]
        if _ass_time(end) == _ass_time(start):
            continue
        marked = [f"{{\\1c{on}}}{text}{{\\1c{off}}}" if i == index else text for i, text in enumerate(words)]
        events.append(f"Dialogue: {layer},{_ass_time(start)},{_ass_time(end)},{style_name},,0,0,0,,"
                      f"{{{place}}}{' '.join(marked)}\n")
    return events


def _style_key(style: SubtitleStyle) -> tuple:
    """What makes two styles need two ASS styles: everything but the position, which is set on each line."""
    return (style.font_family, style.size_percent, style.color, style.outline_color, style.outline_width, style.bold,
            style.highlight, style.highlight_color, style.bg_color, style.bg_opacity)


def _ass_style_rows(suffix: str, style: SubtitleStyle, size: VideoSize) -> str:
    """12092026 The ASS "Default<suffix>" style, and "Box<suffix>" when the style has a background."""
    font_px = font_size_px(style, size.height)
    outline_px = round(max(0.0, style.outline_width) / 100.0 * font_px, 1)
    primary = _ass_color(style.color)
    outline = _ass_color(style.outline_color)
    margin = round(WRAP_MARGIN_PERCENT / 100.0 * size.width)
    font = style.font_family.replace(",", " ")
    bold = -1 if style.bold else 0
    rows = (f"Style: Default{suffix},{font},{font_px},{primary},{primary},{outline},&H00000000,"
            f"{bold},0,0,0,100,100,0,0,1,{outline_px:g},0,5,{margin},{margin},10,1\n")
    if has_background(style):
        alpha = round((100.0 - min(100.0, style.bg_opacity)) / 100.0 * 255)
        box = _ass_color(style.bg_color, alpha)
        invisible = _ass_color(style.bg_color, 255)
        rows += (f"Style: Box{suffix},{font},{font_px},{invisible},{invisible},{box},{box},"
                 f"{bold},0,0,0,100,100,0,0,3,{round(bg_padding_px(style, size.height), 1):g},0,5,"
                 f"{margin},{margin},10,1\n")
    return rows


def build_ass(lines: list, style: SubtitleStyle, size: VideoSize) -> str:
    """
    ASS script in video pixels. The text is centred (\\an5) on the dragged position.
    12092026 A background is a second, lower layer of the same text in an opaque-box style (BorderStyle 3), with
    the text itself invisible, so the normal text keeps its own outline on top.
    12092026 Each line is drawn with its own style (`line.style`, else `style`); lines that look the same share one
    ASS style, and only the position is set on the line itself.
    """
    registry = {}  # style key -> suffix
    rows = ""

    def register(line_style):
        nonlocal rows
        key = _style_key(line_style)
        if key not in registry:
            registry[key] = "" if not registry else str(len(registry))
            rows += _ass_style_rows(registry[key], line_style, size)
        return registry[key]

    register(style)  # "Default" is always the fallback style
    style_format = (
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
    )
    events = []
    for line in lines:
        look = line.style or style
        suffix = register(look)
        pos_x = round(min(1.0, max(0.0, look.pos_x)) * size.width)
        pos_y = round(min(1.0, max(0.0, look.pos_y)) * size.height)
        times = f"{_ass_time(line.start)},{_ass_time(line.end)}"
        place = f"\\an5\\pos({pos_x},{pos_y})"
        boxed = has_background(look)
        if boxed:
            events.append(f"Dialogue: 0,{times},Box{suffix},,0,0,0,,{{{place}}}{_ass_text(line.text)}\n")
        layer = 1 if boxed else 0
        if look.highlight and words_match(line):
            events.extend(_highlight_events(line, look, layer, place, f"Default{suffix}"))
        else:
            events.append(f"Dialogue: {layer},{times},Default{suffix},,0,0,0,,{{{place}}}{_ass_text(line.text)}\n")
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {size.width}\n"
        f"PlayResY: {size.height}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n" + style_format + rows + "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    return header + "".join(events)


def write_ass_file(path: str, lines: list, style: SubtitleStyle, size: VideoSize) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(build_ass(lines, style, size))


def escape_filter_path(path: str) -> str:
    """
    12072026 A path as an FFmpeg filter option value: forward slashes, wrapped in single quotes. The ":" of a Windows
    drive letter is still escaped inside the quotes (the option parser reads it), but the quotes keep the filter graph
    parser from eating that backslash, which made "ass=filename=C\\:/..." fail on Windows ("Unable to parse option value").
    """
    path = path.replace("\\", "/").replace(":", "\\:").replace("'", "'\\''")
    return f"'{path}'"


def bundled_fonts_dir() -> str:
    """The bundled font folder, so the app's default font works even when it is not installed."""
    return os.path.dirname(DEFAULT_FONT_PATH)


def build_filter(ass_path: str, fonts_dir: str = "") -> str:
    value = f"ass=filename={escape_filter_path(ass_path)}"
    if fonts_dir:
        value += f":fontsdir={escape_filter_path(fonts_dir)}"
    return value


def probe(video_path: str) -> VideoSize:
    data = ffmpeg_service.get_video_info(video_path)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if video is None:
        raise ValueError(_("No video stream found."))
    width, height = get_display_size(video)
    try:
        duration = float(data.get("format", {}).get("duration") or video.get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0:
        raise ValueError(_("Cannot read the duration of this video."))
    try:
        fps = Fraction(video.get("avg_frame_rate") or video.get("r_frame_rate") or "30/1")
    except (ValueError, ZeroDivisionError):
        fps = Fraction(30)
    if fps <= 0:
        fps = Fraction(30)
    return VideoSize(width, height, duration, fps.limit_denominator(speed_service.FPS_MAX_DENOMINATOR))


def build_command(video_path: str, out_path: str, ass_path: str, fonts_dir: str, use_gpu: bool,
                  fps: Fraction = Fraction(30)) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    # 12062026 The filter runs on the CPU, so only the encoder uses the GPU (no -hwaccel cuda decode here)
    cmd = [FFMPEG_PATH, "-y", "-i", video_path, "-map", "0:v:0", "-map", "0:a?",
           "-vf", build_filter(ass_path, fonts_dir)]
    # 12102026 Same size as the source, so the same video bitrate
    bitrate, audio_codecs = get_source_streams(video_path)
    rate = ["-b:v", str(bitrate), "-maxrate", str(bitrate * 3 // 2), "-bufsize", str(bitrate * 2)]
    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"]]
        cmd += rate if bitrate else ["-cq", FALLBACK_QUALITY, "-b:v", "0"]
        if fps.denominator != 1:
            # 12062026 With a fractional fps (e.g. 24000/1001) NVENC B-frames push the first DTS back by about two
            # minutes, and the player then stops a few seconds in. No B-frames keeps DTS == PTS.
            cmd += ["-bf", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"]]
        cmd += rate if bitrate else ["-crf", FALLBACK_QUALITY]
    cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"]]
    if fps.denominator != 1:
        # 12062026 A timescale that is a multiple of the fps numerator, so every frame lasts a whole number of ticks
        cmd += ["-video_track_timescale", str(speed_service.track_timescale(fps))]
    # 12102026 The audio is not touched: copy it, unless the output container cannot hold that codec
    if all(codec in MP4_AUDIO_CODECS for codec in audio_codecs):
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]
    cmd += ["-movflags", "+faststart", out_path]
    return cmd
