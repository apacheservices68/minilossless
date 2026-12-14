# Author: Banh Vinh (@apacheservices68)
"""14122026 Bring the audio to a standard loudness (EBU R128, two passes); the video stream is copied."""
import json
import os
import re
import subprocess

from PyQt6.QtCore import QThread, pyqtSignal

from app.core import output_check
from app.core.ffmpeg_config import FFMPEG_PATH
from app.core.helpers import parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services.audio_fix_service import probe_duration
from app.services.ffmpeg_service import get_video_info

# Name shown in the list -> (integrated loudness in LUFS, true peak ceiling in dBTP)
TARGETS = {
    "video": (-14.0, -1.0),
    "podcast": (-16.0, -1.5),
    "broadcast": (-23.0, -1.0),
}
LOUDNORM_RANGE = 11.0
SILENT_BELOW_LUFS = -60.0  # 14122026 Quieter than this there is nothing to normalise: it would only lift the noise
DEFAULT_AUDIO_BITRATE = 192_000
MIN_AUDIO_BITRATE = 128_000
MAX_AUDIO_BITRATE = 320_000


def unique_output_path(video_path: str) -> str:
    """<name>_loud.<ext>; a number is added instead of overwriting."""
    base, ext = os.path.splitext(video_path)
    candidate = f"{base}_loud{ext}"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{base}_loud_{number}{ext}"
        number += 1
    return candidate


def build_measure_command(video_path: str, target: str) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    lufs, peak = TARGETS[target]
    audio_filter = f"loudnorm=I={lufs}:TP={peak}:LRA={LOUDNORM_RANGE}:print_format=json"
    return [FFMPEG_PATH, "-hide_banner", "-i", video_path, "-map", "0:a:0", "-vn",
            "-af", audio_filter, "-f", "null", "-"]


def parse_measurement(text: str) -> dict:
    """The JSON block loudnorm prints at the end of the first pass."""
    blocks = re.findall(r"\{[^{}]*\}", text or "", re.DOTALL)
    for block in reversed(blocks):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        if "input_i" in data:
            return data
    raise ValueError(_("Could not read the loudness measurement from FFmpeg."))


def _number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("-inf")


def is_silent(measured: dict) -> bool:
    return _number(measured.get("input_i")) < SILENT_BELOW_LUFS


def pick_audio_bitrate(source_bitrate: int) -> int:
    """The audio is encoded again: keep about the source bitrate, within a sane range."""
    if source_bitrate <= 0:
        return DEFAULT_AUDIO_BITRATE
    return max(MIN_AUDIO_BITRATE, min(MAX_AUDIO_BITRATE, source_bitrate))


def build_apply_command(video_path: str, output_path: str, target: str, measured: dict,
                        sample_rate: int = 48000, audio_bitrate: int = DEFAULT_AUDIO_BITRATE) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    lufs, peak = TARGETS[target]
    # 14122026 Second pass with the measured values: linear gain only, no dynamic squeezing
    audio_filter = (
        f"loudnorm=I={lufs}:TP={peak}:LRA={LOUDNORM_RANGE}"
        f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true"
    )
    ext = os.path.splitext(output_path)[1].lower()
    cmd = [FFMPEG_PATH, "-y", "-i", video_path, "-map", "0:v?", "-map", "0:a?", "-c:v", "copy",
           "-af", audio_filter, "-ar", str(sample_rate),  # loudnorm itself outputs 192 kHz
           "-c:a", "libopus" if ext == ".webm" else "aac", "-b:a", str(audio_bitrate)]
    if ext in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    return cmd + [output_path]


def source_audio_params(video_path: str) -> tuple[int, int]:
    """(sample rate, bit rate) of the first audio stream; (0, 0) when unknown."""
    info = get_video_info(video_path)
    for stream in info.get("streams", []):
        if stream.get("codec_type") == "audio":
            try:
                return int(stream.get("sample_rate") or 0), int(stream.get("bit_rate") or 0)
            except ValueError:
                return 0, 0
    return 0, 0


class LoudnessWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, video_path: str, target: str):
        super().__init__()
        self.video_path = video_path
        self.target = target
        self.output_path = unique_output_path(video_path)
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        with self.job.running(self.output_path):
            try:
                self._process()
            except JobCancelled:
                self.finished_signal.emit(False, _("Cancelled by user."))
            except Exception as e:
                self.finished_signal.emit(False, str(e))

    def _run(self, cmd, scale_from, scale_to, duration):
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   text=True, encoding="utf-8", errors="replace")
        lines = []
        for line in process.stdout:
            lines.append(line)
            percent = parse_ffmpeg_progress(line, duration)
            if percent is not None:
                self.progress.emit(scale_from + percent * (scale_to - scale_from) // 100)
        process.wait()
        text = "".join(lines)
        if self.job.cancelled:
            raise JobCancelled(_("Cancelled by user."))
        if process.returncode != 0:
            raise Exception(_("FFmpeg process exited with code {code}").format(code=process.returncode)
                            + "\n" + "".join(lines[-8:]))
        return text

    def _process(self):
        duration = probe_duration(self.video_path)
        lufs, peak = TARGETS[self.target]
        self.log_signal.emit(_("Measuring the loudness (pass 1 of 2)..."))
        measured = parse_measurement(self._run(build_measure_command(self.video_path, self.target), 0, 50, duration))
        if is_silent(measured):
            raise Exception(_("The audio is too quiet to normalise (about {level} LUFS).").format(level=measured["input_i"]))
        self.log_signal.emit(_("Measured {level} LUFS; moving it to {target} LUFS (pass 2 of 2)...").format(
            level=measured["input_i"], target=f"{lufs:g}"))
        sample_rate, bitrate = source_audio_params(self.video_path)
        cmd = build_apply_command(self.video_path, self.output_path, self.target, measured,
                                  sample_rate or 48000, pick_audio_bitrate(bitrate))
        self._run(cmd, 50, 100, duration)
        self.job.completed = True
        output_check.report_output(self.output_path, duration, self.video_path, check_audio=True)
        self.finished_signal.emit(True, self.output_path)
