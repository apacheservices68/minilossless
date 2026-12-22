# Author: Banh Vinh (@apacheservices68)
"""
12222026 Take the steady noise (fan, air conditioner, hiss) out of the audio; the video stream is copied.

afftdn has to be told how loud the noise is: with its own guess (or its tracking option) it changed almost nothing in
our measurements. So the quiet moments of the audio are measured first and the filter gets that number.
"""
import os
import subprocess

import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from app.core.ffmpeg_config import FFMPEG_PATH
from app.core.helpers import parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services.audio_fix_service import probe_duration
from app.services.loudness_service import pick_audio_bitrate, source_audio_params

LEVELS = {"light": 8, "medium": 16, "strong": 28}  # dB taken off the noise
WINDOW = 0.05  # seconds
QUIET_PERCENT = 10  # the quietest tenth of the audio is taken as noise only
DIGITAL_SILENCE = -90.0  # dB: nothing was recorded there, so it says nothing about the noise
NO_NOISE = -72.0  # dB: quieter than this nobody hears it
QUIET_DIFFERENCE = 6.0  # dB between the quiet moments and the usual level
FLOOR_MARGIN = 3.0
FLOOR_MIN, FLOOR_MAX = -80.0, -20.0  # range of the filter
LATENCY = 0.025  # seconds the filter holds the sound back; without the correction the voice is late


def output_path(video_path: str) -> str:
    """<name>_denoised.<ext>; a number is added instead of overwriting."""
    base, ext = os.path.splitext(video_path)
    candidate, number = f"{base}_denoised{ext}", 2
    while os.path.exists(candidate):
        candidate = f"{base}_denoised_{number}{ext}"
        number += 1
    return candidate


def noise_floor(levels: list) -> float:
    """dB of the quiet moments among the levels of all windows; -inf when nothing was recorded."""
    heard = [level for level in levels if level > DIGITAL_SILENCE]
    return float(np.percentile(heard, QUIET_PERCENT)) if heard else float("-inf")


def has_quiet_moments(levels: list) -> bool:
    """Music from start to end has none: its quietest tenth is music too, and the filter would take it for noise."""
    heard = [level for level in levels if level > DIGITAL_SILENCE]
    return bool(heard) and float(np.median(heard)) - noise_floor(levels) >= QUIET_DIFFERENCE


def build_measure_command(video_path: str) -> list[str]:
    # The first channel only: a mix of the channels would make the noise look quieter than it is
    return [FFMPEG_PATH, "-v", "error", "-i", video_path, "-map", "0:a:0", "-af", "pan=mono|c0=c0",
            "-f", "f32le", "-"]


def build_filter(level: str, floor: float) -> str:
    level_db = min(FLOOR_MAX, max(FLOOR_MIN, floor + FLOOR_MARGIN))
    return (f"apad=pad_dur={LATENCY},afftdn=nr={LEVELS[level]}:nf={level_db:.1f},"
            f"asetpts=PTS-{LATENCY}/TB,atrim=start=0")


def build_command(video_path: str, out_path: str, level: str, floor: float, audio_bitrate: int) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    ext = os.path.splitext(out_path)[1].lower()
    cmd = [FFMPEG_PATH, "-y", "-i", video_path, "-map", "0:v?", "-map", "0:a", "-c:v", "copy",
           "-af", build_filter(level, floor), "-c:a", "libopus" if ext == ".webm" else "aac",
           "-b:a", str(audio_bitrate)]
    if ext in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    return cmd + [out_path]


class DenoiseWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, video_path: str, level: str):
        super().__init__()
        self.video_path = video_path
        self.level = level
        self.output_path = output_path(video_path)
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        with self.job.running(self.output_path):
            try:
                self._process()
            except JobCancelled:
                self.finished_signal.emit(False, _("Cancelled by user."))
            except Exception as error:
                self.finished_signal.emit(False, str(error))

    def _process(self):
        duration = probe_duration(self.video_path)
        sample_rate, bitrate = source_audio_params(self.video_path)
        if not sample_rate:
            raise ValueError(_("This video has no audio."))
        self.log_signal.emit(_("Measuring the noise..."))
        levels = self._levels(sample_rate, duration)
        floor = noise_floor(levels)
        if floor < NO_NOISE:
            raise ValueError(_("No noise to remove: the quiet moments are already silent."))
        if not has_quiet_moments(levels):
            self.log_signal.emit(_("No quiet moment was found (music from start to end?): listen to the result, "
                                   "it may sound dull."))
        self.log_signal.emit(_("The noise is at {level} dB; removing it...").format(level=f"{floor:.0f}"))
        self._encode(build_command(self.video_path, self.output_path, self.level, floor, pick_audio_bitrate(bitrate)),
                     duration)
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, self.output_path)

    def _levels(self, sample_rate, duration) -> list:
        size = int(sample_rate * WINDOW) * 4
        levels = []
        process = subprocess.Popen(build_measure_command(self.video_path), stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        with process.stdout:
            while len(chunk := process.stdout.read(size)) == size:
                power = float(np.mean(np.frombuffer(chunk, np.float32) ** 2))
                levels.append(10 * np.log10(power) if power > 1e-12 else -120.0)
                if duration and len(levels) % 200 == 0:
                    self.progress.emit(min(50, int(len(levels) * WINDOW / duration * 50)))
        process.wait()
        self.job.check()
        return levels

    def _encode(self, cmd, duration):
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, duration)
            if percent is not None:
                self.progress.emit(50 + percent // 2)
        process.wait()
        self.job.check()
        if process.returncode != 0:
            raise RuntimeError(_("FFmpeg process exited with code {code}").format(code=process.returncode)
                               + "\n" + "\n".join(tail))
