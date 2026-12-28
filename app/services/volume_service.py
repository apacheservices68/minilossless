# Author: Banh Vinh (@apacheservices68)
"""Raise or lower the volume of a video's audio, the video stream is copied."""
import os
import subprocess

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.ffmpeg_config import FFMPEG_PATH
from app.core.helpers import parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services.audio_fix_service import probe_duration
from app.services.loudness_service import DEFAULT_AUDIO_BITRATE, pick_audio_bitrate, source_audio_params

DB_MIN = 0.001  # 12062026 Boost only: no 0 and no negative values
DB_MAX = 30.0


def clamp_db(value: float) -> float:
    return max(DB_MIN, min(DB_MAX, value))


def unique_output_path(video_path: str) -> str:
    """12062026 <name>_vol.<ext>; a number is added instead of overwriting."""
    base, ext = os.path.splitext(video_path)
    candidate = f"{base}_vol{ext}"
    number = 2
    while os.path.exists(candidate):
        candidate = f"{base}_vol_{number}{ext}"
        number += 1
    return candidate


def build_command(video_path: str, output_path: str, db: float, audio_bitrate: int = DEFAULT_AUDIO_BITRATE) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    ext = os.path.splitext(output_path)[1].lower()
    # 12062026 alimiter stops boosted peaks from clipping into distortion
    audio_filter = f"volume={clamp_db(db):.3f}dB"
    audio_filter += ",alimiter=limit=0.98"
    cmd = [FFMPEG_PATH, "-y", "-i", video_path, "-map", "0:v?", "-map", "0:a?", "-c:v", "copy",
           "-af", audio_filter, "-c:a", "libopus" if ext == ".webm" else "aac", "-b:a", str(audio_bitrate)]
    if ext in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    return cmd + [output_path]


class VolumeWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, video_path: str, db: float):
        super().__init__()
        self.video_path = video_path
        self.db = db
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

    def _process(self):
        duration = probe_duration(self.video_path)
        cmd = build_command(self.video_path, self.output_path, self.db,
                            pick_audio_bitrate(source_audio_params(self.video_path)[1]))
        self.log_signal.emit(_("Changing the volume by {db} dB...").format(db=f"{self.db:+.3f}"))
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
