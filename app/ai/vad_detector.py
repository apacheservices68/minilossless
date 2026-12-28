import os
import onnxruntime
import urllib.request
from pathlib import Path
import numpy as np
import soundfile as sf

from app.core import audio_constants as const
from app.core.i18n import _
from app.core.process_control import check_current

# 13122026 Silero v5 prepends the last 64 samples of the previous window to every 512-sample window
CONTEXT_SIZE = 64

class VADDetector:
    def __init__(self, threshold=const.THRESHOLD_DEFAULT):
        self.threshold = threshold
        self.ensure_assets()

        # Initialize ONNX runtime session
        self.session = onnxruntime.InferenceSession(const.VAD_MODEL_PATH, providers=['CPUExecutionProvider'])
        self.session.intra_op_num_threads = 1 # Recommended for performance

        self.reset_states()

    def reset_states(self):
        """Reset the recurrent state and the audio context of the VAD model"""
        # 13122026 Silero v5 keeps one (2, 1, 128) state and needs the last 64 samples of the previous window
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros(CONTEXT_SIZE, dtype=np.float32)

    def _speech_probs(self, wav):
        """Return one speech probability per 512-sample window (32 ms at 16 kHz)."""
        self.reset_states()
        sr = np.array(const.VAD_SAMPLE_RATE, dtype=np.int64)
        probs = []
        for i in range(0, len(wav), const.VAD_WINDOW_SIZE):
            check_current()  # 12272026 Closing the app must not wait for the end of a long video
            window = wav[i:i + const.VAD_WINDOW_SIZE]
            if len(window) < const.VAD_WINDOW_SIZE:
                window = np.pad(window, (0, const.VAD_WINDOW_SIZE - len(window)))
            x = np.concatenate([self._context, window])[None, :]
            out, self._state = self.session.run(None, {'input': x, 'state': self._state, 'sr': sr})
            self._context = window[-CONTEXT_SIZE:]
            probs.append(float(out.item()))
        return probs

    def ensure_assets(self):
        """Check for model and audio files, download if they don't exist."""
        model_path = Path(const.VAD_MODEL_PATH)
        if not model_path.is_file():
            model_path.parent.mkdir(parents=True, exist_ok=True)
            print(f"Downloading VAD model to {const.VAD_MODEL_PATH}...")
            urllib.request.urlretrieve(const.VAD_MODEL_URL, const.VAD_MODEL_PATH)
            print("Download complete.")

    def find_speech_intervals(self, audio_path, threshold, min_duration=0.0):
        """
        Detect speech intervals (start, end) in seconds.
        threshold: speech probability (0-1) that starts a segment; it ends below threshold - 0.15.
        min_duration: segments shorter than this many seconds are dropped.
        """
        try:
            wav, sr = sf.read(audio_path, dtype='float32')
            if sr != const.VAD_SAMPLE_RATE:
                # This should be handled by ffmpeg extraction, but as a fallback
                raise ValueError(f"Expected {const.VAD_SAMPLE_RATE}Hz, got {sr}")
            if wav.ndim > 1:
                wav = np.mean(wav, axis=1)  # Stereo to mono
        except Exception as e:
            # 12272026 An empty answer meant "nobody speaks", and the caller went on with it
            raise RuntimeError(_("Cannot read the sound of this video: {error}").format(error=e)) from e

        # 13122026 No peak normalisation: one loud noise would shrink the speech level the model sees
        probs = self._speech_probs(wav)
        window_sec = const.VAD_WINDOW_SIZE / const.VAD_SAMPLE_RATE
        total_sec = len(wav) / const.VAD_SAMPLE_RATE
        neg_threshold = max(threshold - 0.15, 0.01)

        intervals = []
        start = None
        for idx, prob in enumerate(probs):
            if start is None and prob >= threshold:
                start = idx * window_sec
            elif start is not None and prob < neg_threshold:
                intervals.append((start, idx * window_sec))
                start = None
        if start is not None:
            intervals.append((start, total_sec))

        return [(s, min(e, total_sec)) for s, e in intervals if e - s >= min_duration]

    def detect_speech(self, audio_data, sample_rate):
        # This method can be deprecated or refactored to use find_speech_intervals
        # For now, let's keep it as a placeholder to avoid breaking other parts of the code
        # that might be calling it. In a real scenario, we'd refactor this.
        print("VAD speech detection logic has been moved to find_speech_intervals.")
        # Or, adapt find_speech_intervals to work with in-memory data
        return []
