# Author: Banh Vinh (@apacheservices68)
"""12222026 Noise reduction: the noise is measured, taken out, and the voice stays where it was."""
import subprocess
import wave

import numpy as np
import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.helpers import get_media_info
from app.services import denoise_service as service
from tests.helpers import needs_ffmpeg

RATE = 48000


def voice_and_noise(noise_db):
    """Bursts of a buzzing tone with pauses, over white noise."""
    t = np.arange(RATE * 6) / RATE
    gate = ((t % 2) < 1.2).astype(float)
    voice = sum(np.sin(2 * np.pi * 150 * h * t) / h for h in range(1, 15)) * gate * 0.12
    noise = np.random.default_rng(1).normal(size=len(t)) * 10 ** (noise_db / 20)
    return t, voice, voice + noise


def make_video(path, sound):
    raw = path.with_suffix(".wav")
    with wave.open(str(raw), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=6", "-i", raw,
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(path)], capture_output=True, check=True)
    return str(path)


def sound_of(path):
    return np.frombuffer(subprocess.run(
        [get_ffmpeg_path(), "-v", "error", "-i", path, "-map", "0:a", "-f", "f32le", "-"],
        capture_output=True, check=True).stdout, np.float32)


def level(sound):
    return 20 * np.log10(np.sqrt(np.mean(sound ** 2)) + 1e-9)


def run(path, strength="medium"):
    worker, results, log = service.DenoiseWorker(path, strength), [], []
    worker.finished_signal.connect(lambda ok, text: results.append((ok, text)))
    worker.log_signal.connect(log.append)
    worker.run()
    return results[0], log


@needs_ffmpeg
def test_the_pauses_get_quiet_and_the_voice_stays_in_time(app, tmp_path):
    t, voice, sound = voice_and_noise(-38)
    path = make_video(tmp_path / "ồn ào.mp4", sound)
    (ok, out), log = run(path)
    assert ok, out
    assert any("-38 dB" in line for line in log)
    before, after = sound_of(path), sound_of(out)
    pause, speech = (t % 2 > 1.4) & (t % 2 < 1.9), (t % 2 > 0.2) & (t % 2 < 1.0)
    length = min(len(before), len(after), len(t))
    pause, speech = pause[:length], speech[:length]
    assert level(before[:length][pause]) - level(after[:length][pause]) > 12
    assert abs(level(before[:length][speech]) - level(after[:length][speech])) < 0.5
    part = slice(RATE * 2, RATE * 3)
    shifts = range(-1500, 1500, 5)
    best = max(shifts, key=lambda s: np.dot(after[part], before[part.start - s:part.stop - s]))
    assert abs(best) <= 10  # samples; the filter alone is 1200 late
    kinds = {s["codec_type"]: s for s in get_media_info(out)["streams"]}
    assert kinds["video"]["codec_name"] == "h264" and int(kinds["video"]["nb_frames"]) == 60


@needs_ffmpeg
def test_silence_and_missing_audio_are_explained(app, tmp_path):
    t, voice, _sound = voice_and_noise(-38)
    (ok, text), _log = run(make_video(tmp_path / "clean.mp4", voice + 1e-4 * np.sin(2000 * t)))
    assert not ok and "No noise" in text
    mute = str(tmp_path / "mute.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:duration=1", mute],
                   capture_output=True, check=True)
    (ok, text), _log = run(mute)
    assert not ok and "no audio" in text
    assert sorted(p.name for p in tmp_path.glob("*_denoised*")) == []


def test_the_floor_ignores_digital_silence():
    assert service.noise_floor([-120.0] * 50 + [-40.0] * 30 + [-20.0] * 60) == pytest.approx(-40)
    assert service.noise_floor([-120.0] * 5) == float("-inf")
    assert service.has_quiet_moments([-40.0] * 30 + [-20.0] * 60)
    assert not service.has_quiet_moments([-21.0, -20.0, -19.0] * 20)
    assert "nf=-20.0" in service.build_filter("strong", -10) and "nf=-80.0" in service.build_filter("light", -100)


def test_an_existing_result_is_not_overwritten(tmp_path):
    (tmp_path / "a_denoised.mp4").write_bytes(b"x")
    assert service.output_path(str(tmp_path / "a.mp4")).endswith("a_denoised_2.mp4")
