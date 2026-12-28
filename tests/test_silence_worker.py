# Author: Banh Vinh (@apacheservices68)
from unittest.mock import MagicMock, patch

from app.services.silence_worker import SilenceWorker, speech_segments


def test_speech_segments_clips_sorts_and_drops_empty():
    intervals = [{"start": 5.0, "end": 12.0}, {"start": -0.5, "end": 2.0}, {"start": 3.0, "end": 3.0}]
    assert speech_segments(intervals, duration=10.0) == [
        {"start": 0.0, "end": 2.0}, {"start": 5.0, "end": 10.0}]


def test_speech_segments_without_duration_keeps_the_end():
    assert speech_segments([{"start": 1.0, "end": 2.5}]) == [{"start": 1.0, "end": 2.5}]


def _run(service, **kwargs):
    worker = SilenceWorker("video.mp4", kwargs.get("min_silence", 0.6), kwargs.get("margin", 0.15), 20.0)
    found, errors = [], []
    worker.finished_signal.connect(found.append)
    worker.error_signal.connect(errors.append)
    with patch("app.services.audio_service.AudioService", return_value=service):
        worker.run()
    return found, errors


def test_worker_returns_segments_and_passes_the_gap():
    service = MagicMock()
    service.extract_audio.return_value = None
    found, errors = _run(service)
    assert found == [] and len(errors) == 1  # no audio track: an error, not an empty list

    service = MagicMock()
    service.extract_audio.return_value = "/nonexistent/a.wav"
    service.find_speech_intervals.return_value = [{"start": 1.0, "end": 4.0}, {"start": 8.0, "end": 25.0}]
    found, errors = _run(service, min_silence=1.0, margin=0.2)
    assert errors == []
    assert found == [[{"start": 1.0, "end": 4.0}, {"start": 8.0, "end": 20.0}]]
    kwargs = service.find_speech_intervals.call_args.kwargs
    assert kwargs["padding"] == 0.2
    assert abs(kwargs["min_gap"] - 0.6) < 1e-9  # silence 1.0 s less the margin on both sides


def test_cancelled_worker_drops_the_result():
    service = MagicMock()
    service.extract_audio.return_value = "/nonexistent/a.wav"
    service.find_speech_intervals.return_value = [{"start": 1.0, "end": 4.0}]
    worker = SilenceWorker("video.mp4", 0.6, 0.15)
    found = []
    worker.finished_signal.connect(found.append)
    worker.cancel()
    with patch("app.services.audio_service.AudioService", return_value=service):
        worker.run()
    assert found == []


def test_cancel_stops_the_search_in_the_middle(tmp_path):
    """12272026 Closing the app during the search must not wait for the end of a long video."""
    import numpy as np
    from app.ai.vad_detector import VADDetector

    detector = VADDetector.__new__(VADDetector)
    sound, calls, said = tmp_path / "a.wav", [], []
    sound.write_bytes(b"x")
    worker = SilenceWorker("video.mp4", 0.6, 0.15)

    class Session:
        def run(self, _outputs, inputs):
            calls.append(1)
            if len(calls) == 3:
                worker.cancel()
            return np.zeros((1, 1), np.float32), inputs["state"]

    detector.session = Session()
    service = MagicMock()
    service.extract_audio.return_value = str(sound)
    service.find_speech_intervals.side_effect = lambda *a, **k: detector._speech_probs(np.zeros(512 * 1000, np.float32))
    worker.finished_signal.connect(said.append)
    worker.error_signal.connect(said.append)
    with patch("app.services.audio_service.AudioService", return_value=service):
        worker.run()
    assert len(calls) == 3 and not said
    assert not sound.exists()
