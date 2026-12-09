# Author: Banh Vinh (@apacheservices68)
import pytest

from app.services import subtitle_service as sub
from app.services import transcribe_service as tr


def words(*items):
    return [sub.SubtitleWord(start, end, text) for start, end, text in items]


def test_model_is_ready_only_with_all_files(tmp_path):
    assert not tr.is_model_ready(str(tmp_path))
    for name in tr.MODEL_FILES:
        (tmp_path / name).write_bytes(b"x")
    assert tr.is_model_ready(str(tmp_path))


def test_words_become_one_line_with_their_times():
    lines = tr.group_words(words((0.0, 0.4, " Sài"), (0.5, 0.9, " Gòn"), (1.0, 1.4, " về")))
    assert len(lines) == 1
    line = lines[0]
    assert line.text == "Sài Gòn về" and line.start == 0.0 and line.end == 1.4
    assert [word.text for word in line.words] == ["Sài", "Gòn", "về"]
    assert sub.words_match(line)


def test_a_long_silence_a_sentence_end_and_a_full_line_each_start_a_new_line():
    lines = tr.group_words(words((0, 0.3, "a"), (0.4, 0.7, "b"), (2.0, 2.3, "c")))
    assert [line.text for line in lines] == ["a b", "c"]
    lines = tr.group_words(words((0, 0.3, "xong."), (0.4, 0.7, "tiếp")))
    assert [line.text for line in lines] == ["xong.", "tiếp"]
    many = words(*[(i * 0.2, i * 0.2 + 0.15, "chữ") for i in range(30)])
    lines = tr.group_words(many, max_chars=20, max_seconds=100)
    assert all(len(line.text) <= 20 for line in lines) and len(lines) > 2


def test_a_line_never_runs_longer_than_the_limit_or_into_the_next_line():
    lines = tr.group_words(words(*[(i * 0.5, i * 0.5 + 0.4, "ab") for i in range(20)]), max_chars=1000, max_seconds=2.0)
    assert all(line.end - line.start <= 2.4 for line in lines)
    assert all(first.end <= second.start + 1e-9 for first, second in zip(lines, lines[1:]))


def test_empty_and_broken_words_are_dropped_or_repaired():
    assert tr.group_words([]) == []
    assert tr.group_words(words((0, 1, "  "))) == []
    line = tr.group_words(words((0.0, 0.4, "a"), (1.0, 0.5, "x")))[0]  # the second word ends before it starts
    assert line.end - line.start >= sub.MIN_DURATION and line.text == "a x"
    assert tr.group_words(words((1.0, 0.5, "x"))) == []  # alone, a word with no time is noise


def test_transcribe_without_a_model_says_where_it_looked(tmp_path):
    with pytest.raises(FileNotFoundError) as error:
        tr.transcribe("video.mp4", str(tmp_path))
    assert str(tmp_path) in str(error.value)


def test_word_times_survive_save_and_load():
    line = tr.group_words(words((0.0, 0.4, "Sài"), (0.5, 0.9, "Gòn")))[0]
    assert sub.lines_from_data(sub.lines_to_data([line])) == [line]
    broken = [{"start": 0, "end": 1, "text": "a b", "words": [["x"]]}]
    loaded = sub.lines_from_data(broken)
    assert len(loaded) == 1 and loaded[0].words == ()


def test_highlight_makes_one_event_per_word_and_is_off_when_the_text_was_edited():
    line = tr.group_words(words((0.0, 0.4, "Sài"), (0.5, 0.9, "Gòn"), (1.0, 1.4, "về")))[0]
    style = sub.SubtitleStyle(highlight=True, highlight_color="#FFCC00", color="#FFFFFF")
    ass = sub.build_ass([line], style, sub.VideoSize(720, 1280))
    events = [row for row in ass.splitlines() if row.startswith("Dialogue")]
    assert len(events) == 3 and "{\\1c&H00CCFF&}Sài" in events[0] and "{\\1c&H00CCFF&}về" in events[2]
    edited = sub.SubtitleLine(line.start, line.end, "Sài Gòn đi", line.words)
    ass = sub.build_ass([edited], style, sub.VideoSize(720, 1280))
    assert len([row for row in ass.splitlines() if row.startswith("Dialogue")]) == 1


def test_retime_keeps_the_word_times():
    line = tr.group_words(words((1.0, 1.4, "a"), (1.5, 1.9, "b")))[0]
    moved = sub.retime(line, "start", 0.5)
    assert moved.words == line.words and moved.start == 0.5


# 12092026 Word times follow the real sound
def test_speech_spans_find_the_loud_part_and_ignore_a_short_blip():
    import numpy as np
    sr = tr.SAMPLE_RATE
    audio = np.zeros(sr * 6, dtype="float32")
    tone = (0.3 * np.sin(np.linspace(0, 2000 * np.pi, sr * 2))).astype("float32")
    audio[sr * 1:sr * 3] = tone  # speech from 1 s to 3 s
    audio[sr * 5:sr * 5 + 400] = 0.3  # a 25 ms click
    spans = tr.speech_spans(audio)
    assert len(spans) == 1 and abs(spans[0][0] - 1.0) < 0.05 and abs(spans[0][1] - 3.0) < 0.05


def test_silent_audio_has_no_spans():
    import numpy as np
    assert tr.speech_spans(np.zeros(tr.SAMPLE_RATE * 2, dtype="float32")) == []


def test_trim_words_pulls_a_word_into_the_sound_it_overlaps():
    trimmed = tr.trim_words(words((0.5, 2.4, "xin"), (2.4, 3.0, "chào")), [(1.6, 2.2), (2.6, 3.0)])
    assert trimmed[0].start == pytest.approx(1.6) and trimmed[0].end == pytest.approx(2.2)
    assert trimmed[1].start == pytest.approx(2.6) and trimmed[1].end == pytest.approx(3.0)


def test_trim_words_leaves_a_word_that_touches_no_sound_and_stays_in_order():
    trimmed = tr.trim_words(words((5.0, 5.4, "a"), (5.4, 5.8, "b")), [(1.0, 2.0)])
    assert [(w.start, w.end) for w in trimmed] == [(5.0, 5.4), (5.4, 5.8)]
    trimmed = tr.trim_words(words((0.0, 1.0, "a"), (0.5, 1.5, "b")), [(0.0, 2.0)])
    assert trimmed[1].start >= trimmed[0].end


# ---- editing a line keeps its word times ----
def test_retext_with_the_same_word_count_keeps_every_time():
    line = tr.group_words(words((1.0, 1.4, "om"), (1.5, 1.9, "la")))[0]
    fixed = sub.retext(line, "ốp la")
    assert [(w.start, w.end) for w in fixed.words] == [(1.0, 1.4), (1.5, 1.9)]
    assert [w.text for w in fixed.words] == ["ốp", "la"] and sub.words_match(fixed)


def test_retext_with_another_word_count_spreads_the_words_over_the_same_span():
    line = tr.group_words(words((1.0, 1.4, "om"), (1.5, 2.0, "la")))[0]
    fixed = sub.retext(line, "ốp la buổi trưa")
    assert len(fixed.words) == 4 and fixed.words[0].start == pytest.approx(1.0)
    assert fixed.words[-1].end == pytest.approx(2.0)
    assert all(a.end <= b.start + 1e-9 for a, b in zip(fixed.words, fixed.words[1:]))
    assert sub.words_match(fixed)


def test_retext_without_words_just_changes_the_text():
    plain = sub.SubtitleLine(0, 1, "a")
    assert sub.retext(plain, "b").text == "b" and sub.retext(plain, "b").words == ()
    line = tr.group_words(words((0, 1, "a")))[0]
    assert sub.retext(line, "   ").words == ()


# 12092026 Hallucination filter and the hint
def test_a_line_with_impossibly_fast_words_is_dropped():
    fake = words((31.08, 31.09, "cảm"), (31.09, 31.10, "ơn"), (31.10, 31.11, "và"), (31.11, 31.12, "hẹn"),
                 (31.12, 31.20, "gặp"), (31.20, 31.22, "lại."))
    real = words((29.0, 29.4, "cảm"), (29.4, 29.8, "ơn"), (29.8, 30.2, "các"), (30.2, 30.7, "bạn."))
    lines = tr.group_words(real + fake)
    assert [line.text for line in lines] == ["cảm ơn các bạn."]


def test_a_tiny_fragment_is_dropped_but_a_short_real_word_is_kept():
    assert tr.group_words(words((31.10, 31.16, "vị."))) == []  # 0.06 s for a word: noise
    assert len(tr.group_words(words((0.0, 0.3, "à"), (0.4, 0.7, "ừ")))) == 1


def test_hint_goes_from_the_box_to_the_worker():
    from app.services.transcribe_worker import TranscribeWorker
    assert TranscribeWorker("v.mp4", hint="Aeon Bình Tân").hint == "Aeon Bình Tân"
