# Author: Banh Vinh (@apacheservices68)
import numpy as np
import soundfile as sf

from app.ai.vad_detector import VADDetector
from app.core import audio_constants as const


def _write(tmp_path, wav):
    path = str(tmp_path / "a.wav")
    sf.write(path, wav.astype(np.float32), const.VAD_SAMPLE_RATE)
    return path


def test_defaults_are_sane():
    assert const.THRESHOLD_DEFAULT == 0.5


def test_noise_is_not_speech(tmp_path):
    # 13122026 Loud broadband noise must not be reported as speech
    rng = np.random.default_rng(0)
    path = _write(tmp_path, rng.normal(0, 0.3, const.VAD_SAMPLE_RATE * 3))
    assert VADDetector().find_speech_intervals(path, const.THRESHOLD_DEFAULT) == []


def test_hysteresis_and_min_duration(tmp_path):
    # 13122026 Fake probabilities: 10 windows high, 5 low, 2 high (too short)
    path = _write(tmp_path, np.zeros(const.VAD_WINDOW_SIZE * 17))
    det = VADDetector()
    det._speech_probs = lambda wav: [0.9] * 10 + [0.0] * 5 + [0.9] * 2
    win = const.VAD_WINDOW_SIZE / const.VAD_SAMPLE_RATE
    got = det.find_speech_intervals(path, 0.5, min_duration=0.1)
    assert len(got) == 1
    assert abs(got[0][0]) < 1e-6 and abs(got[0][1] - 10 * win) < 1e-6
