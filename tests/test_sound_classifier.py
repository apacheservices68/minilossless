# Author: Banh Vinh (@apacheservices68)
from app.ai.sound_classifier import keep_speech_only


def _frames(labels, hop=0.25):
    # 13122026 labels: "s" speech, "n" non-speech, one YAMNet frame center every hop
    return [(0.5 + i * hop, 0.9 if c == "s" else 0.1, 0.1 if c == "s" else 0.9) for i, c in enumerate(labels)]


def test_all_speech_is_unchanged():
    out = keep_speech_only([(1.0, 3.0)], _frames("ssssssssss"))
    assert out == [(1.0, 3.0)]


def test_laughter_in_the_middle_is_cut_out():
    # Speech until about 1.9s, laughter 1.9-2.9s, speech afterwards
    frames = _frames("sssssnnnnnssss")
    out = keep_speech_only([(0.6, 4.0)], frames)
    assert len(out) == 2
    assert out[0][0] == 0.6 and out[1][1] == 4.0
    assert 1.5 < out[0][1] < 2.2 and 2.6 < out[1][0] < 3.3


def test_pure_laughter_is_dropped():
    assert keep_speech_only([(1.0, 3.0)], _frames("nnnnnnnnnn")) == []


def test_no_frames_keeps_everything():
    assert keep_speech_only([(1.0, 2.0)], []) == [(1.0, 2.0)]
