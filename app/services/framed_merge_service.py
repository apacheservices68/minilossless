# Author: Banh Vinh (@apacheservices68)
"""
12232026 Join vertical and horizontal videos: every picture is fitted into the frame of the first video, with black bars.
12252026 Or into the frame of the widest video or a square, the space around it filled with a blurred copy of the same picture.

A join without encoding cannot do this (one file has one picture size), so everything is encoded again.
"""
import subprocess
from dataclasses import dataclass

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.helpers import (
    FALLBACK_QUALITY, check_cuda_support, get_display_size, get_source_streams, parse_ffmpeg_progress,
)
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import ffmpeg_service
from app.services.steady_fps import even_fps

SAMPLE_RATE = 48000
# 12252026 The frame: of the first video with black bars, or of the widest video / a square with blurred sides
BLACK, WIDEST, SQUARE = "black", "widest", "square"
# 12252026 Longest side of the square: 4K sources would give 3840x3840, too heavy for most players
MAX_SQUARE = 1920
BLUR_SHRINK = 8  # the background is blurred this many times smaller, it looks the same and costs little


@dataclass(frozen=True)
class Clip:
    path: str
    width: int   # as shown, a phone video is already turned
    height: int
    fps: int
    duration: float
    has_audio: bool


def read_clip(path: str) -> Clip | None:
    """None when the file has no picture that can be read."""
    info = ffmpeg_service.get_video_info(path)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and s.get("disposition", {}).get("attached_pic") != 1), None)
    try:
        width, height = get_display_size(video)
    except (TypeError, KeyError, ValueError):
        return None
    try:
        duration = float(info.get("format", {}).get("duration") or video.get("duration") or 0)
    except ValueError:
        duration = 0.0
    return Clip(path, width, height, even_fps(video.get("avg_frame_rate"), video.get("r_frame_rate")), duration,
                any(s.get("codec_type") == "audio" for s in streams))


def split_by_direction(paths: list[str]) -> tuple[list[str], list[str]]:
    """(horizontal files, vertical files) as the viewer sees them. Square and unreadable files are in neither."""
    clips = [clip for clip in map(read_clip, paths) if clip]
    return [c.path for c in clips if c.width > c.height], [c.path for c in clips if c.height > c.width]


def target_bitrate(clips: list[Clip], width: int, height: int) -> int:
    """The highest bitrate of the sources, less for a source with a bigger picture than the result; 0 when unknown."""
    return max(int(get_source_streams(c.path)[0] * min(1.0, width * height / (c.width * c.height))) for c in clips)


def frame_size(clips: list[Clip], framing: str) -> tuple[int, int]:
    """The size of the first or the widest video, or a square as long as the longest side of all videos."""
    if framing != SQUARE:
        clip = max(clips, key=lambda c: (c.width, c.height)) if framing == WIDEST else clips[0]
        return clip.width // 2 * 2, clip.height // 2 * 2
    side = min(MAX_SQUARE, max(max(clip.width, clip.height) for clip in clips)) // 2 * 2
    return side, side


def fit_filter(i: int, width: int, height: int, blurred: bool) -> str:
    """Fit picture `i` into the frame and fill the space that is left."""
    fit = f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2:out_range=tv"
    if not blurred:
        return f"{fit},pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black"
    small_w, small_h = max(width // BLUR_SHRINK, 2), max(height // BLUR_SHRINK, 2)
    return (f"split[back{i}][front{i}];"
            f"[back{i}]scale={small_w}:{small_h}:force_original_aspect_ratio=increase:out_range=tv,"
            f"crop={small_w}:{small_h},format=yuv420p,gblur=sigma={max(small_w / 40, 1):.1f},"
            f"lutyuv=y=16+(val-16)*0.7,scale={width}:{height},setsar=1[blur{i}];"
            f"[front{i}]{fit},setsar=1[fit{i}];[blur{i}][fit{i}]overlay=(W-w)/2:(H-h)/2")


def build_command(clips: list[Clip], out_path: str, use_gpu: bool, discard_audio: bool = False,
                  framing: str = BLACK) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    width, height = frame_size(clips, framing)
    fps = max(clip.fps for clip in clips)
    sound = not discard_audio and any(clip.has_audio for clip in clips)
    cmd, chains, pads = [FFMPEG_PATH, "-y"], [], ""
    for i, clip in enumerate(clips):
        cmd += ["-i", clip.path]
        chains.append(
            f"[{i}:V:0]fps={fps}:start_time=0,scale=trunc(iw*sar/2)*2:ih,"
            f"{fit_filter(i, width, height, framing != BLACK)},setsar=1,format={FFMPEG_CONFIGS['PIX_FMT']}[v{i}]")
        pads += f"[v{i}]"
        if sound:
            shape = f"aformat=sample_fmts=fltp:sample_rates={SAMPLE_RATE}:channel_layouts=stereo[a{i}]"
            if clip.has_audio:
                chains.append(f"[{i}:a:0]aresample={SAMPLE_RATE}:async=1:first_pts=0,{shape}")
            else:  # a silent video between two with sound
                chains.append(f"anullsrc=r={SAMPLE_RATE}:cl=stereo,atrim=duration={max(clip.duration, 0.1):.3f},{shape}")
            pads += f"[a{i}]"
    chains.append(f"{pads}concat=n={len(clips)}:v=1:a={int(sound)}[v]" + ("[a]" if sound else ""))
    cmd += ["-filter_complex", ";".join(chains), "-map", "[v]"] + (["-map", "[a]"] if sound else [])

    bitrate = target_bitrate(clips, width, height)
    rate = ["-b:v", str(bitrate), "-maxrate", str(bitrate * 3 // 2), "-bufsize", str(bitrate * 2)]
    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"], "-bf", "0"]
        cmd += rate if bitrate else ["-cq", FALLBACK_QUALITY, "-b:v", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"]]
        cmd += rate if bitrate else ["-crf", FALLBACK_QUALITY]
    if sound:
        cmd += ["-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]
    return cmd + ["-r", str(fps), "-movflags", "+faststart", out_path]


class FramedMergeWorker(QThread):
    """Same signals as MergeWorker, and the progress."""
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)   # output path
    error_signal = pyqtSignal(str)

    def __init__(self, input_paths: list[str], output_path: str, discard_audio: bool = False, framing: str = BLACK):
        super().__init__()
        self.input_paths = list(input_paths)
        self.output_path = output_path
        self.discard_audio = discard_audio
        self.framing = framing
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        self.log_signal.emit(_("Merging {count} videos...").format(count=len(self.input_paths)))
        with self.job.running(self.output_path):
            try:
                self._process()
            except JobCancelled:
                return
            except Exception as e:
                if not self.job.cancelled:
                    self.error_signal.emit(str(e))
                return
            self.job.completed = True
        self.finished_signal.emit(self.output_path)

    def _process(self):
        clips = [read_clip(path) for path in self.input_paths]
        for path, clip in zip(self.input_paths, clips):
            if clip is None:
                raise RuntimeError(_("Cannot read this file: {path}").format(path=path))
        self.job.check()
        use_gpu = check_cuda_support()  # checked here, in the worker thread: it encodes one test frame
        error = self._encode(clips, use_gpu)
        if error and use_gpu:
            self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
            error = self._encode(clips, False)
        if error:
            raise RuntimeError(error)

    def _encode(self, clips, use_gpu) -> str:
        """Run FFmpeg once; return an error text, or "" when it succeeded."""
        duration = sum(clip.duration for clip in clips)
        process = subprocess.Popen(build_command(clips, self.output_path, use_gpu, self.discard_audio, self.framing),
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, duration)
            if percent is not None:
                self.progress.emit(percent)
        process.wait()
        self.job.check()
        if process.returncode == 0:
            return ""
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)
