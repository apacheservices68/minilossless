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
    line = tr.group_words(words((1.0, 0.5, "x")))[0]  # end before start
    assert line.end - line.start >= sub.MIN_DURATION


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
