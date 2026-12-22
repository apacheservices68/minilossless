# Author: Banh Vinh (@apacheservices68)
"""12222026 Basic colour (brightness, contrast, saturation, warmth) and a fade at the start and the end."""
import os
import subprocess
from dataclasses import dataclass
from fractions import Fraction

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.helpers import (
    FALLBACK_QUALITY, MP4_AUDIO_CODECS, check_cuda_support, get_media_info, get_source_streams, parse_ffmpeg_progress,
)
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import export_options, speed_service

MP4_EXTENSIONS = (".mp4", ".mov", ".m4v")
FADE_MAX = 3.0
NEUTRAL_KELVIN = 6500
PREVIEW_WIDTH = 480


@dataclass(frozen=True)
class ColorOptions:
    """The colours go from -100 to 100, 0 changes nothing. The fades are in seconds."""
    brightness: int = 0
    contrast: int = 0
    saturation: int = 0
    warmth: int = 0
    fade_in: float = 0.0
    fade_out: float = 0.0


def output_path(video_path: str) -> str:
    """<name>_color.<ext>; a number is added instead of overwriting. Not an MP4 family file becomes .mp4."""
    base, ext = os.path.splitext(video_path)
    if ext.lower() not in MP4_EXTENSIONS:
        ext = ".mp4"
    candidate, number = f"{base}_color{ext}", 2
    while os.path.exists(candidate):
        candidate = f"{base}_color_{number}{ext}"
        number += 1
    return candidate


def color_filter(options: ColorOptions) -> str:
    """Only what was changed; "" when nothing was. The ends of the ranges are strong but still a usable picture."""
    parts = []
    if options.brightness or options.contrast or options.saturation:
        parts.append(f"eq=brightness={options.brightness * 0.003:.3f}:contrast={1 + options.contrast * 0.006:.3f}"
                     f":saturation={1 + options.saturation * 0.01:.2f}")
    if options.warmth:
        # The eye sees ratios, not differences, of the colour temperature; pl keeps the brightness
        kelvin = NEUTRAL_KELVIN * 2 ** (-options.warmth / 100)
        parts.append(f"colortemperature=temperature={kelvin:.0f}:pl=1")
    return ",".join(parts)


def fade_filter(name: str, options: ColorOptions, duration: float) -> str:
    """`name`: fade for the picture, afade for the sound. In a very short video each fade takes half at most."""
    parts = []
    if options.fade_in > 0:
        parts.append(f"{name}=t=in:st=0:d={min(options.fade_in, duration / 2):.3f}")
    if options.fade_out > 0:
        length = min(options.fade_out, duration / 2)
        parts.append(f"{name}=t=out:st={duration - length:.3f}:d={length:.3f}")
    return ",".join(parts)


def picture_duration(video_path: str, whole: float) -> float:
    """The picture may end before the sound, and it has to be black by then."""
    info = get_media_info(video_path) or {}
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    try:
        return min(whole, float(video.get("duration") or whole))
    except ValueError:
        return whole


def build_command(video_path: str, out_path: str, options: ColorOptions, duration: float, use_gpu: bool,
                  fps: Fraction = Fraction(30)) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    if options == ColorOptions():
        raise ValueError(_("Nothing to do: change a colour or set a fade first."))
    picture = ",".join(filter(None, (color_filter(options), fade_filter("fade", options, duration))))
    sound = fade_filter("afade", options, duration)
    cmd = [FFMPEG_PATH, "-y", "-i", video_path, "-map", "0:v:0", "-map", "0:a?", "-vf", picture]
    # The size stays, so the video bitrate of the source is kept
    bitrate, audio_codecs = get_source_streams(video_path)
    rate = ["-b:v", str(bitrate), "-maxrate", str(bitrate * 3 // 2), "-bufsize", str(bitrate * 2)]
    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"]]
        cmd += rate if bitrate else ["-cq", FALLBACK_QUALITY, "-b:v", "0"]
        if fps.denominator != 1:
            # NVENC B-frames push the first DTS back with a fractional fps; no B-frames keeps DTS == PTS
            cmd += ["-bf", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"]]
        cmd += rate if bitrate else ["-crf", FALLBACK_QUALITY]
    cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"]]
    if not sound and all(codec in MP4_AUDIO_CODECS for codec in audio_codecs):
        cmd += ["-c:a", "copy"]
    else:
        cmd += (["-af", sound] if sound else []) + [
            "-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]
    return cmd + ["-movflags", "+faststart", out_path]


def preview_command(video_path: str, seconds: float, options: ColorOptions) -> list[str]:
    """One picture of the video with the colours (not the fades), as PNG on the standard output."""
    filters = ",".join(filter(None, (f"scale={PREVIEW_WIDTH}:-2", color_filter(options))))
    return [FFMPEG_PATH, "-v", "error", "-ss", f"{max(0.0, seconds):.3f}", "-i", video_path, "-map", "0:v:0",
            "-vf", filters, "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "-"]


class ColorPreviewWorker(QThread):
    """The picture is in `png` when the thread has finished; empty when there is none."""

    def __init__(self, video_path: str, seconds: float, options: ColorOptions):
        super().__init__()
        self.args = (video_path, seconds, options)
        self.png = b""

    def run(self):
        try:
            self.png = subprocess.run(preview_command(*self.args), capture_output=True, stdin=subprocess.DEVNULL,
                                      timeout=20).stdout
        except (OSError, subprocess.SubprocessError):
            pass


class ColorWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, input_path: str, options: ColorOptions):
        super().__init__()
        self.input_path = input_path
        self.options = options
        self.output_path = output_path(input_path)
        self.job = Job()
        self.export = export_options.current()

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
        info = speed_service.probe(self.input_path)
        duration = picture_duration(self.input_path, info.duration)
        use_gpu = check_cuda_support()  # checked here, in the worker thread: it encodes one test frame
        self.log_signal.emit(_("Changing colours and fades using: {mode}").format(
            mode="GPU (NVIDIA CUDA)" if use_gpu else "CPU (libx264)"))
        error = self._encode(info, duration, use_gpu)
        if error and use_gpu:
            self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
            error = self._encode(info, duration, False)
        if error:
            raise RuntimeError(error)
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, self.output_path)

    def _encode(self, info, duration, use_gpu) -> str:
        """Run FFmpeg once; return an error text, or "" when it succeeded."""
        cmd = build_command(self.input_path, self.output_path, self.options, duration, use_gpu, info.fps)
        cmd = export_options.adapt(cmd, self.export, self.input_path)
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, info.duration)
            if percent is not None:
                self.progress.emit(percent)
        process.wait()
        self.job.check()
        if process.returncode == 0:
            return ""
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)
