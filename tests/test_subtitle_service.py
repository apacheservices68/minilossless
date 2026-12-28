# Author: Banh Vinh (@apacheservices68)
"""Subtitle burn: SRT/VTT reading, ASS building, command building and a real encode."""
import subprocess
import unicodedata

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import subtitle_service as svc
from tests.helpers import needs_ffmpeg

SIZE = svc.VideoSize(1280, 720, 10.0)


# ---- time ----
def test_format_and_parse_time_round_trip():
    assert svc.format_time(75.5) == "01:15.50"
    assert svc.format_time(3725.25) == "1:02:05.25"
    assert svc.parse_time("01:15.50") == pytest.approx(75.5)
    assert svc.parse_time("1:02:05.25") == pytest.approx(3725.25)
    assert svc.parse_time("12") == 12
    assert svc.parse_time("00:01,5") == pytest.approx(1.5)


@pytest.mark.parametrize("bad", ["", "abc", "1:2:3:4", "-5"])
def test_parse_time_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        svc.parse_time(bad)


# ---- SRT / VTT ----
def test_parse_srt_with_bom_and_windows_newlines():
    content = "\ufeff1\r\n00:00:01,500 --> 00:00:03,000\r\nHello\r\nworld\r\n\r\n2\r\n00:00:04,000 --> 00:00:05,250\r\nBye\r\n"
    lines = svc.parse_subtitle_text(content)
    assert [(l.start, l.end, l.text) for l in lines] == [(1.5, 3.0, "Hello\nworld"), (4.0, 5.25, "Bye")]


def test_parse_vtt_drops_header_notes_and_tags():
    content = ("WEBVTT\n\nNOTE a comment\n\n00:01.000 --> 00:02.500 align:start\n<i>Hi</i> there\n\n"
               "01:00:00.000 --> 01:00:01.000\nLate\n")
    lines = svc.parse_subtitle_text(content)
    assert [(l.start, l.end, l.text) for l in lines] == [(1.0, 2.5, "Hi there"), (3600.0, 3601.0, "Late")]


def test_parse_srt_fraction_digits_are_milliseconds():
    lines = svc.parse_subtitle_text("1\n00:00:01,5 --> 00:00:02,25\nx\n")
    assert (lines[0].start, lines[0].end) == (1.5, 2.25)


def test_load_subtitle_file_encodings_and_errors(tmp_path):
    utf8 = tmp_path / "a.srt"
    utf8.write_bytes("1\n00:00:01,000 --> 00:00:02,000\nXin chào\n".encode("utf-8"))
    assert svc.load_subtitle_file(str(utf8))[0].text == "Xin chào"
    legacy = tmp_path / "b.srt"
    legacy.write_bytes("1\n00:00:01,000 --> 00:00:02,000\ncafé\n".encode("cp1252"))
    assert svc.load_subtitle_file(str(legacy))[0].text == "café"
    with pytest.raises(ValueError):
        svc.load_subtitle_file(str(tmp_path / "c.txt"))
    empty = tmp_path / "d.srt"
    empty.write_text("nothing here")
    with pytest.raises(ValueError):
        svc.load_subtitle_file(str(empty))


@pytest.mark.parametrize("text,encoding", [
    ("Đường phố Sài Gòn, người Việt", "cp1258"), ("Tiếng Việt rất đẹp", "cp1258"), ("Xin chào", "cp1258"),
    ("Não põe a mão", "cp1252"), ("Però è così", "cp1252"), ("Straße für Übung, déjà vu", "cp1252"),
    ("Tiếng Việt", "utf-16"), ("Tiếng Việt", "utf-16-le"), ("Tiếng Việt", "utf-16-be"), ("Tiếng Việt", "utf-8-sig"),
])
@pytest.mark.parametrize("ending", ["\n", "\n\n"])  # an even or an odd number of bytes
def test_the_encoding_of_old_subtitles_is_found(tmp_path, text, encoding, ending):
    content = f"1\n00:00:01,000 --> 00:00:02,000\n{text}{ending}"
    if encoding == "cp1258":  # it has the tone marks as letters of their own
        content = "".join(_split_tone(letter) for letter in content)
    path = tmp_path / "a.srt"
    path.write_bytes(content.encode(encoding))
    assert svc.load_subtitle_file(str(path))[0].text == text


def _split_tone(letter):
    try:
        letter.encode("cp1258")
        return letter
    except UnicodeError:
        parts = unicodedata.normalize("NFD", letter)
        tone = next(p for p in parts if p in "\u0300\u0301\u0303\u0309\u0323")
        return unicodedata.normalize("NFC", parts.replace(tone, "")) + tone


def test_validate_lines():
    svc.validate_lines([svc.SubtitleLine(0, 1, "ok")])
    for bad in ([], [svc.SubtitleLine(0, 1, "  ")], [svc.SubtitleLine(2, 1, "x")]):
        with pytest.raises(ValueError):
            svc.validate_lines(bad)


# ---- placing lines ----
def test_free_slot_starts_at_the_playhead_and_stops_at_the_next_line():
    lines = [svc.SubtitleLine(0, 2, "a"), svc.SubtitleLine(2, 4, "b"), svc.SubtitleLine(5, 6, "c")]
    assert svc.free_slot(lines, 1.0, 20) == (1, 2)  # starts under a, cut at b
    assert svc.free_slot(lines, 8.0, 20) == (8, 10)
    assert svc.free_slot([], 3.0, 20) == (3, 5)


def test_free_slot_stays_inside_the_video():
    assert svc.free_slot([], 9.5, 10) == (9.5, 10)
    assert svc.free_slot([svc.SubtitleLine(0, 10, "a")], 1.0, 10) == (1.0, 3.0)
    assert svc.free_slot([], 10.0, 10) == (8.0, 10)  # a playhead at the very end still gives a real line


def test_find_overlaps():
    a, b, c = svc.SubtitleLine(0, 2, "a"), svc.SubtitleLine(1, 3, "b"), svc.SubtitleLine(3, 4, "c")
    assert svc.find_overlaps([a, b, c]) == [(1, 2)]
    assert svc.find_overlaps([c, a]) == []  # touching or apart is fine, whatever the order


def test_retime_rules():
    base = svc.SubtitleLine(1, 3, "t")
    assert (lambda l: (l.start, l.end))(svc.retime(base, "start", 2)) == (2, 3)
    assert (lambda l: (l.start, l.end))(svc.retime(base, "start", 10)) == (10, 12)  # carries the line along
    end = svc.retime(base, "end", 0)
    assert end.start == 1 and end.end == pytest.approx(1 + svc.MIN_DURATION)
    assert svc.retime(base, "start", -4).start == 0


# ---- saved data ----
def test_lines_and_style_survive_a_json_round_trip():
    import json
    lines = [svc.SubtitleLine(1.2345, 3.5, "Xin chào\nbạn"), svc.SubtitleLine(4, 5, "b")]
    style = svc.SubtitleStyle(font_family="Arial", size_percent=7.5, color="#FF0000", outline_color="#00FF00",
                              outline_width=3, bold=False, pos_x=0.2, pos_y=0.3)
    back_lines = svc.lines_from_data(json.loads(json.dumps(svc.lines_to_data(lines))))
    assert [(l.start, l.end, l.text) for l in back_lines] == [(1.234, 3.5, "Xin chào\nbạn"), (4, 5, "b")] or \
        back_lines[0].start == pytest.approx(1.2345, abs=0.001)
    assert svc.style_from_data(json.loads(json.dumps(svc.style_to_data(style)))) == style


def test_damaged_saved_lines_are_skipped_not_fatal():
    data = [{"start": 1, "end": 2, "text": "ok"}, {"start": "x", "end": 2, "text": "a"}, {"start": 1}, "junk", None,
            {"start": 3, "end": 2, "text": "backwards"}, {"start": 1, "end": 2, "text": "  "},
            {"start": -1, "end": 2, "text": "neg"}]
    assert [l.text for l in svc.lines_from_data(data)] == ["ok"]
    assert svc.lines_from_data(None) == [] and svc.lines_from_data({"a": 1}) == []


def test_bad_saved_style_values_fall_back_one_by_one():
    style = svc.style_from_data({"font_family": 5, "size_percent": "big", "color": "red", "outline_color": "#112233",
                                 "outline_width": 999, "bold": "yes", "pos_x": 7, "pos_y": "n/a"})
    default = svc.SubtitleStyle()
    assert style.font_family == default.font_family and style.size_percent == default.size_percent
    assert style.color == default.color and style.outline_color == "#112233"
    assert style.outline_width == 30 and style.bold == default.bold
    assert style.pos_x == 1.0 and style.pos_y == default.pos_y
    assert svc.style_from_data("nope") == default


# ---- ASS ----
def test_ass_color_is_bgr():
    assert svc._ass_color("#FF8000") == "&H000080FF"
    with pytest.raises(ValueError):
        svc._ass_color("red")


def test_build_ass_position_size_and_text():
    style = svc.SubtitleStyle(font_family="Arial", size_percent=5, color="#FF0000", pos_x=0.5, pos_y=0.9, bold=False)
    ass = svc.build_ass([svc.SubtitleLine(1.5, 3.0, "Hi {x}\nthere")], style, SIZE)
    assert "PlayResX: 1280" in ass and "PlayResY: 720" in ass
    assert "Style: Default,Arial,36,&H000000FF" in ass  # 5% of 720
    assert "Dialogue: 0,0:00:01.50,0:00:03.00,Default,,0,0,0,,{\\an5\\pos(640,648)}Hi \\{x\\}\\Nthere" in ass


def test_build_ass_clamps_position():
    ass = svc.build_ass([svc.SubtitleLine(0, 1, "a")], svc.SubtitleStyle(pos_x=2, pos_y=-1), SIZE)
    assert "\\pos(1280,0)" in ass


# ---- filter + command ----
def test_escape_filter_path_for_windows_and_special_characters():
    assert svc.escape_filter_path("C:\\Users\\a b\\x.ass") == "'C\\:/Users/a b/x.ass'"
    assert svc.escape_filter_path("/tmp/it's,[a].ass") == "'/tmp/it'\\''s,[a].ass'"


def test_build_command_cpu_and_gpu():
    cpu = svc.build_command("in.mp4", "out.mp4", "/t/s.ass", "/f", False)
    assert cpu[-1] == "out.mp4" and "-hwaccel" not in cpu and "libx264" in cpu
    assert cpu[cpu.index("-vf") + 1] == "ass=filename='/t/s.ass':fontsdir='/f'"
    gpu = svc.build_command("in.mp4", "out.mp4", "/t/s.ass", "/f", True)
    assert "h264_nvenc" in gpu and "-hwaccel" not in gpu


def test_fractional_fps_gpu_has_no_b_frames_and_a_matching_timescale():
    from fractions import Fraction
    ntsc = svc.build_command("in.mp4", "out.mp4", "/t/s.ass", "/f", True, Fraction(24000, 1001))
    assert ntsc[ntsc.index("-bf") + 1] == "0" and ntsc[ntsc.index("-video_track_timescale") + 1] == "24000"
    whole = svc.build_command("in.mp4", "out.mp4", "/t/s.ass", "/f", True, Fraction(30))
    assert "-bf" not in whole and "-video_track_timescale" not in whole
    cpu = svc.build_command("in.mp4", "out.mp4", "/t/s.ass", "/f", False, Fraction(24000, 1001))
    assert "-bf" not in cpu and "-video_track_timescale" in cpu


def make_source(path):
    # 12072026 The tests do not rely on tests/test_video.mp4 (it is git-ignored, so a CI checkout has none)
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=2",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)], capture_output=True, check=True)
    return str(path)


@needs_ffmpeg
def test_probe_reads_the_fps(tmp_path):
    assert svc.probe(make_source(tmp_path / "v.mp4")).fps == 25


def test_output_path_never_overwrites(tmp_path):
    video = str(tmp_path / "v.mp4")
    first = svc.output_path(video)
    assert first.endswith("v_sub.mp4")
    open(first, "w").close()
    assert svc.output_path(video).endswith("v_sub_2.mp4")


# ---- real encode ----
@needs_ffmpeg
def test_real_burn_produces_a_playable_file(tmp_path):
    source = make_source(tmp_path / "src.mp4")
    size = svc.probe(source)
    ass = tmp_path / "s.ass"
    svc.write_ass_file(str(ass), [svc.SubtitleLine(0, 1, "Xin chào")], svc.SubtitleStyle(), size)
    out = tmp_path / "out.mp4"
    cmd = svc.build_command(source, str(out), str(ass), svc.bundled_fonts_dir(), False)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr[-500:]
    assert out.stat().st_size > 0
    assert svc.probe(str(out)).width == size.width


# 12092026 Background box
def test_no_background_keeps_one_layer_and_one_style():
    ass = svc.build_ass([svc.SubtitleLine(0, 1, "a")], svc.SubtitleStyle(), svc.VideoSize(720, 1280))
    assert "Style: Box" not in ass and ass.count("Dialogue: 0,") == 1 and "Dialogue: 1," not in ass


def test_background_adds_a_lower_box_layer_with_alpha():
    style = svc.SubtitleStyle(bg_color="#102030", bg_opacity=50)
    ass = svc.build_ass([svc.SubtitleLine(0, 1, "a")], style, svc.VideoSize(720, 1280))
    box_style = [row for row in ass.splitlines() if row.startswith("Style: Box")][0]
    assert ",3," in box_style and "&H80302010" in box_style  # BorderStyle 3, 50% alpha, BGR order
    assert "Dialogue: 0,0:00:00.00,0:00:01.00,Box" in ass and "Dialogue: 1,0:00:00.00,0:00:01.00,Default" in ass


def test_style_data_round_trip_keeps_the_background_and_clamps_it():
    style = svc.SubtitleStyle(bg_color="#abcdef", bg_opacity=35)
    assert svc.style_from_data(svc.style_to_data(style)) == style
    assert svc.style_from_data({"bg_opacity": 500, "bg_color": "red"}).bg_opacity == 100
    assert svc.style_from_data({"bg_color": "red"}).bg_color == svc.DEFAULT_BG_COLOR


# 12092026 Wrapping inside the frame
def test_wrap_rows_fit_the_width_and_are_balanced():
    measure = len  # one unit per character
    rows = svc.wrap_rows("video tôi quay để test nội dung hello các bạn", measure, 20)
    assert all(len(row) <= 20 for row in rows) and " ".join(rows) == "video tôi quay để test nội dung hello các bạn"
    assert max(map(len, rows)) - min(map(len, rows)) < 9  # not one full row and a stub


def test_wrap_rows_keeps_short_text_one_row_and_keeps_explicit_breaks():
    assert svc.wrap_rows("xin chào", len, 50) == ["xin chào"]
    assert svc.wrap_rows("a\nb", len, 50) == ["a", "b"]
    assert svc.wrap_rows("supercalifragilistic", len, 5) == ["supercalifragilistic"]  # one wide word stays whole


def test_ass_wraps_inside_the_frame_with_side_margins():
    ass = svc.build_ass([svc.SubtitleLine(0, 1, "a")], svc.SubtitleStyle(), svc.VideoSize(720, 1280))
    assert "WrapStyle: 0" in ass and ",0,5,36,36,10,1" in ass  # 5% of 720 on each side


# 12092026 A style for each line
def _two_looks():
    green = svc.SubtitleStyle(color="#00FF00", pos_x=0.5, pos_y=0.2)
    red = svc.SubtitleStyle(color="#FF0000", bg_opacity=50, bg_color="#000000", pos_x=0.3, pos_y=0.8)
    return [svc.SubtitleLine(0, 1, "một", style=green), svc.SubtitleLine(2, 3, "hai", style=red)]


def test_each_line_gets_its_own_ass_style_and_position():
    ass = svc.build_ass(_two_looks(), svc.SubtitleStyle(), svc.VideoSize(1000, 2000))
    assert "Style: Default,DejaVu Sans" in ass and "Style: Default1,DejaVu Sans" in ass and "Style: Default2," in ass
    assert "Style: Box2," in ass and "Style: Box1," not in ass  # only the red one has a background
    first = [row for row in ass.splitlines() if row.startswith("Dialogue") and "một" in row][0]
    second = [row for row in ass.splitlines() if row.startswith("Dialogue") and row.endswith("hai")]
    assert "Default1," in first and "\\pos(500,400)" in first and "&H00FF00&" not in first
    assert any("Default2," in row and "\\pos(300,1600)" in row for row in second)
    assert any("Box2," in row for row in second)


def test_lines_that_look_the_same_share_one_ass_style_even_at_other_positions():
    a = svc.SubtitleStyle(color="#123456", pos_y=0.2)
    b = svc.SubtitleStyle(color="#123456", pos_y=0.9)
    lines = [svc.SubtitleLine(0, 1, "a", style=a), svc.SubtitleLine(2, 3, "b", style=b)]
    ass = svc.build_ass(lines, svc.SubtitleStyle(), svc.VideoSize(1000, 2000))
    assert ass.count("Style: Default") == 2  # the fallback and the shared one
    assert "\\pos(500,400)" in ass and "\\pos(500,1800)" in ass


def test_a_line_without_a_style_uses_the_default_one():
    fallback = svc.SubtitleStyle(color="#ABCDEF")
    ass = svc.build_ass([svc.SubtitleLine(0, 1, "a")], fallback, svc.VideoSize(720, 1280))
    assert "Default,0,0" not in ass and "Dialogue: 0,0:00:00.00,0:00:01.00,Default," in ass and ass.count("Style: Default") == 1


def test_highlight_follows_each_lines_own_style():
    words = (svc.SubtitleWord(0, 0.5, "a"), svc.SubtitleWord(0.5, 1, "b"))
    on = svc.SubtitleLine(0, 1, "a b", words, svc.SubtitleStyle(highlight=True))
    off = svc.SubtitleLine(2, 3, "a b", words, svc.SubtitleStyle(highlight=False))
    ass = svc.build_ass([on, off], svc.SubtitleStyle(), svc.VideoSize(720, 1280))
    dialogue = [row for row in ass.splitlines() if row.startswith("Dialogue")]
    assert len(dialogue) == 3  # two words for the first line, one for the second


def test_line_style_survives_save_load_and_old_data_has_none():
    lines = _two_looks()
    assert svc.lines_from_data(svc.lines_to_data(lines)) == lines
    old = svc.lines_from_data([{"start": 0, "end": 1, "text": "x"}])
    assert old[0].style is None
    bad = svc.lines_from_data([{"start": 0, "end": 1, "text": "x", "style": {"color": "nope", "size_percent": 999}}])
    assert bad[0].style.color == svc.DEFAULT_COLOR and bad[0].style.size_percent == 30.0


def test_edits_keep_the_line_style():
    first, second = _two_looks()
    assert svc.retime(first, "end", 2.0).style == first.style
    assert svc.retext(first, "mới").style == first.style


def test_moving_a_whole_line_moves_its_word_times():
    words = (svc.SubtitleWord(1.0, 1.5, "a"), svc.SubtitleWord(1.5, 2.0, "b"))
    moved = svc.retime(svc.SubtitleLine(1, 2, "a b", words), "start", 10.0)
    assert [(w.start, w.end) for w in moved.words] == [(10.0, 10.5), (10.5, 11.0)]
