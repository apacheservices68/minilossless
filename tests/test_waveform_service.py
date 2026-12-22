# Author: Banh Vinh (@apacheservices68)
"""12222026 The peaks follow the sound of the video, and the timeline shows them at the right time."""
import subprocess

import numpy as np
import pytest
from PyQt6.QtWidgets import QApplication

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services.waveform_service import PEAKS_PER_SECOND, SAMPLES_PER_PEAK, WaveformLoader, peaks_of
from app.ui_v2.waveform_timeline import WaveformTimeline, column_peaks
from tests.helpers import needs_ffmpeg, wait_until


def make_video(path, *audio):
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=4", *audio,
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)], capture_output=True, check=True)
    return str(path)


# silence, then a tone from 2 s to 3 s, then silence
TONE = ("-f", "lavfi", "-i", "sine=frequency=440:duration=4,volume='if(between(t,2,3),4,0)':eval=frame", "-c:a", "aac")


def test_the_peak_of_each_piece():
    samples = np.zeros(SAMPLES_PER_PEAK * 2 + 10, dtype="<i2")
    samples[5], samples[SAMPLES_PER_PEAK + 1] = -32768, 16384
    assert peaks_of(samples.tobytes()).tolist() == [1.0, 0.5, 0.0]
    assert len(peaks_of(b"")) == 0


def test_columns_show_the_loudest_peak_at_every_zoom():
    peaks = np.zeros(1000, dtype=np.float32)  # 10 seconds
    peaks[500] = 1.0
    assert column_peaks(peaks, 0, 10, 100).nonzero()[0].tolist() == [50]
    zoomed = column_peaks(peaks, 4.9, 0.2, 400)  # one peak is 20 pixels wide
    assert zoomed.nonzero()[0].tolist() == list(range(200, 220))
    assert column_peaks(peaks, 0, 20, 100)[50:].tolist() == [0] * 50  # the sound is shorter than the video
    assert len(column_peaks(peaks, 0, 10, 0)) == 0 and not column_peaks(peaks[:0], 0, 10, 5).any()


@needs_ffmpeg
def test_the_loader_finds_where_the_sound_is(app, tmp_path):
    results = []
    loader = WaveformLoader()
    loader.loaded.connect(results.append)
    loader.load(make_video(tmp_path / "a.mp4", *TONE))
    wait_until(lambda: results and len(results[-1]) > 3.5 * PEAKS_PER_SECOND)
    seconds = results[-1][:400].reshape(-1, PEAKS_PER_SECOND)[:, 10:90].max(axis=1)
    assert seconds[2] > 0.3 and seconds[[0, 1, 3]].max() < 0.02
    loader.stop()


@needs_ffmpeg
def test_a_track_that_starts_late_keeps_its_place(app, tmp_path):
    results = []
    loader = WaveformLoader()
    loader.loaded.connect(results.append)
    loader.load(make_video(tmp_path / "late.mkv", "-itsoffset", "2", "-f", "lavfi", "-i", "sine=duration=2"))
    wait_until(lambda: results)
    first = int(np.argmax(results[-1] > 0.02))
    assert first == pytest.approx(2 * PEAKS_PER_SECOND, abs=6)
    loader.stop()


@needs_ffmpeg
def test_no_sound_gives_nothing_and_stop_drops_a_running_load(app, tmp_path):
    results = []
    loader = WaveformLoader()
    loader.loaded.connect(results.append)
    loader.load(make_video(tmp_path / "silent.mp4"))
    loader.worker.wait()
    loader.load(make_video(tmp_path / "a.mp4", *TONE))
    loader.stop()
    for _count in range(20):
        QApplication.processEvents()
    assert results == [] and loader.worker is None


def test_the_timeline_draws_the_sound_where_it_is(app):
    timeline = WaveformTimeline()
    timeline.resize(400, timeline.height())
    timeline.set_duration(4000)
    empty = timeline.grab().toImage()
    peaks = np.zeros(400, dtype=np.float32)
    peaks[300:350] = 0.4
    timeline.set_waveform(peaks)
    drawn = timeline.grab().toImage()
    changed = [x for x in range(400) if any(drawn.pixelColor(x, y) != empty.pixelColor(x, y) for y in range(12, 50))]
    assert min(changed) in range(298, 303) and max(changed) in range(347, 352)


@needs_ffmpeg
def test_both_pages_show_it_and_closing_the_video_clears_it(app, tmp_path):
    from app.ui_v2.main_window_v2 import MainWindowV2
    window = MainWindowV2()
    timelines = (window.basic_tab.segment_timeline, window.audio_tab.segment_timeline)
    window.set_active_video(make_video(tmp_path / "a.mp4", *TONE))
    wait_until(lambda: all(len(t.peaks) > 300 for t in timelines))
    window.close_video()
    assert all(len(t.peaks) == 0 for t in timelines) and window.basic_tab.waveform_loader.worker is None
    window.close()
