# Author: Banh Vinh (@apacheservices68)
import os
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from app.core import audio_constants as const


class SoundClassifier:
    """Tells speech apart from laughter, screams and moans with YAMNet (mediapipe)."""

    def __init__(self):
        self.ensure_assets()

    def ensure_assets(self):
        model_path = Path(const.YAMNET_MODEL_PATH)
        if not model_path.is_file():
            model_path.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(const.YAMNET_MODEL_URL, const.YAMNET_MODEL_PATH)

    def _classify_clip(self, wav, sample_rate):
        """Return [(start_sec, speech_score, non_speech_score)] for the non-overlapping YAMNet frames of a clip."""
        # 13122026 Imported here so the app starts without loading mediapipe audio
        from mediapipe.tasks.python import audio, BaseOptions
        from mediapipe.tasks.python.components.containers import AudioData

        options = audio.AudioClassifierOptions(
            base_options=BaseOptions(model_asset_path=const.YAMNET_MODEL_PATH),
            running_mode=audio.RunningMode.AUDIO_CLIPS,
            max_results=-1,
            score_threshold=0.0,
        )
        classifier = audio.AudioClassifier.create_from_options(options)
        try:
            results = classifier.classify(AudioData.create_from_array(wav, sample_rate))
        finally:
            classifier.close()

        frames = []
        for result in results:
            scores = {c.category_name: c.score for c in result.classifications[0].categories}
            non_speech = max((scores.get(label, 0.0) for label in const.NON_SPEECH_LABELS), default=0.0)
            frames.append((result.timestamp_ms / 1000.0, scores.get("Speech", 0.0), non_speech))
        return frames

    def frame_scores(self, audio_path):
        """
        Classify the whole file with a hop of YAMNET_HOP_SECONDS.
        Returns a list of (center_sec, speech_score, non_speech_score) sorted by time.
        """
        wav, sr = sf.read(audio_path, dtype="float32")
        if wav.ndim > 1:
            wav = np.mean(wav, axis=1)

        frames = []
        passes = int(round(const.YAMNET_FRAME_SECONDS / const.YAMNET_HOP_SECONDS))
        for k in range(passes):
            offset = k * const.YAMNET_HOP_SECONDS
            clip = wav[int(offset * sr):]
            if len(clip) < int(const.YAMNET_FRAME_SECONDS * sr):
                break
            for start, speech, non_speech in self._classify_clip(clip, sr):
                frames.append((offset + start + const.YAMNET_FRAME_SECONDS / 2, speech, non_speech))
        frames.sort(key=lambda f: f[0])
        return frames


def keep_speech_only(intervals, frames, grid=const.SOUND_GRID_SECONDS):
    """
    Remove from the VAD intervals the parts that YAMNet hears as laughter/scream/moan instead of speech.
    A moment counts as non-speech when the nearest YAMNet frame scores higher on non-speech than on Speech.
    The outer edges of every interval stay where the VAD put them.
    """
    if not frames or not intervals:
        return list(intervals)

    centers = np.array([f[0] for f in frames])
    is_non_speech = np.array([f[2] > f[1] for f in frames])

    result = []
    for start, end in intervals:
        times = np.arange(start, end, grid) + grid / 2
        if len(times) == 0:
            result.append((start, end))
            continue
        nearest = np.abs(centers[None, :] - times[:, None]).argmin(axis=1)
        keep = ~is_non_speech[nearest]

        run_start = None
        for idx, flag in enumerate(keep):
            if flag and run_start is None:
                run_start = idx
            elif not flag and run_start is not None:
                result.append((start + run_start * grid if run_start else start, start + idx * grid))
                run_start = None
        if run_start is not None:
            result.append((start + run_start * grid if run_start else start, end))
    return result


def add_speech_from_frames(intervals, frames, min_score=const.YAMNET_SPEECH_SCORE):
    """
    13122026 Add the moments YAMNet hears as speech (score >= min_score and above non-speech) to the VAD
    intervals, to catch whispers the VAD misses. Every frame covers one hop around its center.
    """
    half = const.YAMNET_HOP_SECONDS / 2
    extra = [
        (max(center - half, 0.0), center + half)
        for center, speech, non_speech in frames
        if speech >= min_score and speech > non_speech
    ]
    merged = []
    for start, end in sorted(list(intervals) + extra):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged
