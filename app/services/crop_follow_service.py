# Author: Banh Vinh (@apacheservices68)
"""
12222026 A crop box that follows a face through the whole video, like a calm camera operator: it stands still while the
face stays near the middle, moves softly when it leaves, and jumps where the shot changes. No Qt in this module.
"""
import bisect
import os
from fractions import Fraction

import numpy as np

from app.core.ffmpeg_config import FFMPEG_CONFIGS, FFMPEG_PATH
from app.core.helpers import (
    FALLBACK_QUALITY, MP4_AUDIO_CODECS, calculate_cropped_bitrate, get_source_streams,
)
from app.core.i18n import _
from app.services import face_follow_service as follow
from app.services.ffmpeg_service import get_video_info

MP4_EXTENSIONS = (".mp4", ".mov", ".m4v")
COMMANDS_FILE = "crop.txt"  # relative: FFmpeg runs in the work folder, no drive letter in a filter
STEP = 1 / 60  # seconds between the points of a camera path
STILL_ZONE = 0.07  # of the box: the face may move this far from the middle before the camera follows
SMOOTH_SECONDS = 0.35  # sigma of the camera movement
HEADROOM = 0.08  # of the box height: the face sits this much above the middle
JOIN_GAP = 0.5  # seconds: the parts found before and after the playhead are one if they meet


def faces_path(frames: list, playhead: float, center: tuple) -> list:
    """
    Lists of samples of one face, in the order of time; the face moves within a list and jumps between lists.
    `frames`: (time, faces) of the whole video. The face is the one nearest to `center` at the playhead, and it is
    followed from there to the end and back to the beginning.
    """
    times = [time for time, _faces in frames]
    split = min(bisect.bisect_left(times, playhead), max(0, len(frames) - 1))
    forward = _follow(frames[split:], center)
    # A face counts only after a few frames: with the playhead at the end of a shot the forward part starts later, and
    # the frames in between belong to the way back
    meet = bisect.bisect_left(times, forward[0][0].time) if forward else len(frames)
    if meet == split and forward:
        center = (forward[0][0].x, forward[0][0].y)
    backward = [run[::-1] for run in _follow(frames[:meet][::-1], center)][::-1]
    if backward and forward:
        last, first = backward[-1][-1], forward[0][0]
        near = follow.NEAR * max(last.w, last.h)
        if first.time - last.time <= JOIN_GAP and abs(first.x - last.x) <= near and abs(first.y - last.y) <= near:
            forward[0] = backward.pop() + forward[0]
    return backward + forward


def _follow(frames, center) -> list:
    follower = follow.FaceFollower(center[0], center[1], 0.0)
    for time, faces in frames:
        follower.add(time, faces)
    return follower.runs


class Camera:
    """Where the top left corner of a box of a fixed size is at every moment."""

    def __init__(self, runs: list, size: tuple, frame_size: tuple, offset: tuple = (0, 0)):
        self.size = size
        self.offset = offset
        self.limits = (max(0, frame_size[0] - size[0]), max(0, frame_size[1] - size[1]))
        self.parts = [self._part(run) for run in runs]  # (times, x of the corner, y of the corner)
        self.starts = [part[0][0] for part in self.parts]

    def _part(self, run) -> tuple:
        times = np.array([sample.time for sample in run])
        grid = np.arange(times[0], times[-1] + STEP / 2, STEP)
        corners = []
        for axis, values in enumerate(([s.x for s in run], [s.y for s in run])):
            side = self.size[axis]
            wanted = follow._smooth(np.interp(grid, times, values), 0.1 / STEP)  # the detector jitters
            path = follow._smooth(_lazy(wanted, STILL_ZONE * side), SMOOTH_SECONDS / STEP)
            shift = side / 2 - (HEADROOM * side if axis else 0) - self.offset[axis]
            corners.append(np.clip(path - shift, 0, self.limits[axis]))
        return grid, corners[0], corners[1]

    def corner_at(self, time: float) -> tuple:
        """(x, y) in whole pixels. Without the face the camera waits where it was."""
        times, xs, ys = self.parts[max(0, bisect.bisect_right(self.starts, time + 1e-6) - 1)]
        return int(round(np.interp(time, times, xs))), int(round(np.interp(time, times, ys)))

    def moves(self, fps: float) -> list:
        """(time, x, y) of every change, half a frame early so it is there when its frame comes."""
        half = 0.5 / fps
        result = [(0.0, *self.corner_at(0.0))]
        for times, xs, ys in self.parts:
            for i in range(0, len(times), max(1, int(round(1 / fps / STEP)))):
                x, y = int(round(xs[i])), int(round(ys[i]))
                if (x, y) != result[-1][1:]:
                    result.append((max(0.0, float(times[i]) - half), x, y))
        return result


def _lazy(values: np.ndarray, zone: float) -> np.ndarray:
    """The values followed only when they get further than `zone` away."""
    result = np.empty_like(values)
    here = float(np.median(values[:max(1, int(1 / STEP))]))
    for i, value in enumerate(values):
        here = min(max(here, value - zone), value + zone)
        result[i] = here
    return result


# ---- export ----
def output_path(video_path: str) -> str:
    """<name>_cropped.<ext>; a number is added instead of overwriting. A file that cannot hold H.264 becomes .mp4."""
    base, ext = os.path.splitext(video_path)
    if ext.lower() not in (*MP4_EXTENSIONS, ".mkv"):
        ext = ".mp4"
    candidate, number = f"{base}_cropped{ext}", 2
    while os.path.exists(candidate):
        candidate = f"{base}_cropped_{number}{ext}"
        number += 1
    return candidate


def video_offset(video_path: str) -> float:
    """OpenCV counts from the first picture, FFmpeg from the first packet of any stream: the difference in seconds."""
    info = get_video_info(video_path) or {}  # 12272026 get_media_info has no start time of the file
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    try:
        return max(0.0, float(video.get("start_time") or 0) - float(info.get("format", {}).get("start_time") or 0))
    except ValueError:
        return 0.0


def commands_text(moves: list, offset: float = 0.0) -> str:
    """The moves for the sendcmd filter."""
    return "".join(f"{time + offset if time > 0 else 0:.4f} crop x {x}, crop y {y};\n" for time, x, y in moves)


def build_command(video_path: str, out_path: str, size: tuple, frame_size: tuple, first: tuple, use_gpu: bool,
                  fps: Fraction = Fraction(30)) -> list[str]:
    if not FFMPEG_PATH:
        raise FileNotFoundError(_("FFmpeg executable not found. Please install it and add to your PATH."))
    # exact=1: without it the box moves in steps of two pixels, which shows in a slow pan
    crop = f"sendcmd=f={COMMANDS_FILE},crop=w={size[0]}:h={size[1]}:x={first[0]}:y={first[1]}:exact=1"
    cmd = [FFMPEG_PATH, "-y", "-i", os.path.abspath(video_path), "-map", "0:v:0", "-map", "0:a?", "-vf", crop]
    bitrate, audio_codecs = get_source_streams(video_path)
    # A smaller picture needs a smaller bitrate, by the same rule as the plain crop
    rate = calculate_cropped_bitrate(*frame_size, *size, bitrate) if bitrate else None
    if use_gpu:
        cmd += ["-c:v", FFMPEG_CONFIGS["NVENC_H264_CODEC"], "-preset", FFMPEG_CONFIGS["NVENC_PRESET"],
                "-rc", FFMPEG_CONFIGS["RC_VALUE"]]
        cmd += ["-b:v", rate] if rate else ["-cq", FALLBACK_QUALITY, "-b:v", "0"]
        if fps.denominator != 1:
            # NVENC B-frames push the first DTS back with a fractional fps; no B-frames keeps DTS == PTS
            cmd += ["-bf", "0"]
    else:
        cmd += ["-c:v", FFMPEG_CONFIGS["CPU_CODEC"], "-preset", FFMPEG_CONFIGS["CPU_PRESET"]]
        cmd += ["-b:v", rate] if rate else ["-crf", FALLBACK_QUALITY]
    cmd += ["-pix_fmt", FFMPEG_CONFIGS["PIX_FMT"]]
    # The audio is not touched: copy it, unless the output container cannot hold that codec
    if os.path.splitext(out_path)[1].lower() not in MP4_EXTENSIONS:
        return cmd + ["-c:a", "copy", os.path.abspath(out_path)]
    if all(codec in MP4_AUDIO_CODECS for codec in audio_codecs):
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-c:a", FFMPEG_CONFIGS["AUDIO_CODEC_AAC"], "-b:a", FFMPEG_CONFIGS["AUDIO_BITRATE_192K"]]
    return cmd + ["-movflags", "+faststart", os.path.abspath(out_path)]
