# Author: Banh Vinh (@apacheservices68)
"""Give a silent video an audio track so Telegram does not turn it into a GIF."""
import os
import subprocess

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.ffmpeg_config import FFMPEG_PATH
from app.core.helpers import parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import ffmpeg_service

MODE_PREVENT_GIF = "prevent_gif"
MODE_REPLACE_AUDIO = "replace_audio"
SILENCE_SOURCE = "anullsrc=channel_layout=stereo:sample_rate=44100"
SUFFIXES = {MODE_PREVENT_GIF: "_nogif", MODE_REPLACE_AUDIO: "_audio"}


def unique_output_path(video_path: str, mode: str) -> str:
    """12062026 <name>_nogif.<ext> or <name>_audio.<ext>; a number is added instead of overwriting."""
    base, ext = os.path.splitext(video_path)
    candidate = f"{base}{SUFFIXES[mode]}{ext}"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{base}{SUFFIXES[mode]}_{number}{ext}"
        number += 1
    return candidate


def build_command(video_path: str, output_path: str, mode: str, audio_path: str = None, duration: float = 0,
                  audio_bitrate: int = 0) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    ext = os.path.splitext(output_path)[1].lower()
    cmd = [FFMPEG_PATH, "-y", "-i", video_path]
    if mode == MODE_PREVENT_GIF:
        cmd += ["-f", "lavfi", "-i", SILENCE_SOURCE]
    elif mode == MODE_REPLACE_AUDIO:
        if not audio_path:
            raise ValueError(_("No audio file selected."))
        # 12062026 Endless loop, so audio shorter than the video repeats; the video length ends the output
        cmd += ["-stream_loop", "-1", "-i", audio_path]
    else:
        raise ValueError(f"Unknown mode: {mode}")
    cmd += ["-map", "0:v", "-map", "1:a", "-c:v", "copy",
            "-c:a", "libopus" if ext == ".webm" else "aac", "-shortest"]
    if audio_bitrate > 0:
        # 12272026 Opus takes at most 256k for one channel
        cmd += ["-b:a", str(min(audio_bitrate, 256_000) if ext == ".webm" else audio_bitrate)]
    if duration > 0:
        cmd += ["-t", f"{duration:.3f}"]
    if ext in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    return cmd + [output_path]


def probe_duration(video_path: str) -> float:
    try:
        return float(ffmpeg_service.get_video_info(video_path).get("format", {}).get("duration", 0))
    except (TypeError, ValueError):
        return 0.0


class AudioFixWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, video_path: str, mode: str, audio_path: str = None):
        super().__init__()
        self.video_path = video_path
        self.mode = mode
        self.audio_path = audio_path
        self.output_path = unique_output_path(video_path, mode)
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

    def _audio_bitrate(self) -> int:
        """12272026 As the new sound has it; silence needs none."""
        if self.mode != MODE_REPLACE_AUDIO:
            return 0
        from app.services.loudness_service import pick_audio_bitrate, source_audio_params  # it imports this module
        return pick_audio_bitrate(source_audio_params(self.audio_path)[1])

    def _process(self):
        duration = probe_duration(self.video_path)
        cmd = build_command(self.video_path, self.output_path, self.mode, self.audio_path, duration, self._audio_bitrate())
        self.log_signal.emit(_("Adding an audio track..."))
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, duration)
            if percent is not None:
                self.progress.emit(percent)
        process.wait()
        if self.job.cancelled:
            raise JobCancelled(_("Cancelled by user."))
        if process.returncode != 0:
            raise Exception(_("FFmpeg process exited with code {code}").format(code=process.returncode) + "\n" + "\n".join(tail))
        self.job.completed = True
        self.finished_signal.emit(True, self.output_path)
