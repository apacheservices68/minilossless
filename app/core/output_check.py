# Author: Banh Vinh (@apacheservices68)
"""14122026 Checks after a write: FFmpeg can exit 0 on a cut-off input or write a file with a missing stream."""
import json
import os
import subprocess

from app.core.ffmpeg_resolver import get_ffprobe_path
from app.core.i18n import _

# 14122026 What FFmpeg logs when the input ends early; the exit code stays 0 in that case
TRUNCATION_MARKERS = ("premature eof", "premature end of file", "truncating packet")
DURATION_TOLERANCE_SECONDS = 1.0
DURATION_TOLERANCE_RATIO = 0.05

_listener = None


def set_listener(callback):
    """14122026 Send warnings to the UI log; with no listener they are printed."""
    global _listener
    _listener = callback


def warn(message: str) -> None:
    if _listener is not None:
        try:
            _listener(message)
            return
        except Exception:
            pass
    print(message)


def is_input_truncated(stderr) -> bool:
    text = (stderr or "").lower()
    return any(marker in text for marker in TRUNCATION_MARKERS)


def _probe(path: str) -> dict:
    ffprobe = get_ffprobe_path()
    if not ffprobe or not os.path.isfile(path):
        return {}
    cmd = [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path]
    try:
        result = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, text=True,
                                encoding="utf-8", errors="replace", check=True, timeout=60)
        return json.loads(result.stdout)
    except Exception:
        return {}


def _streams(info: dict, kind: str) -> list:
    return [s for s in info.get("streams", [])
            if s.get("codec_type") == kind and s.get("disposition", {}).get("attached_pic") != 1]


def _duration(info: dict) -> float:
    try:
        return float(info.get("format", {}).get("duration") or 0)
    except (TypeError, ValueError):
        return 0.0


def check_output(path: str, expected_duration: float = None, source_path: str = None,
                 check_audio: bool = False) -> list:
    """
    14122026 Return the problems found in a written file; an empty list means it looks right.
    A copy cut may run longer than asked (it starts on a keyframe), so only a shorter file is a problem.
    """
    if not path or not os.path.isfile(path) or os.path.getsize(path) == 0:
        return [_("Output file is missing or empty: {path}").format(path=path)]
    info = _probe(path)
    if not info:
        return [_("Output file cannot be read: {path}").format(path=path)]

    name = os.path.basename(path)
    problems = []
    if not _streams(info, "video"):
        problems.append(_("{name} has no video stream.").format(name=name))
    if check_audio and not _streams(info, "audio") and source_path and _streams(_probe(source_path), "audio"):
        problems.append(_("{name} has no audio, but the source has audio.").format(name=name))
    actual = _duration(info)
    if expected_duration and actual:
        margin = max(DURATION_TOLERANCE_SECONDS, expected_duration * DURATION_TOLERANCE_RATIO)
        if actual < expected_duration - margin:
            problems.append(_("{name} is {actual:.1f}s long, expected about {expected:.1f}s.").format(
                name=name, actual=actual, expected=expected_duration))
    return problems


def report_output(path: str, expected_duration: float = None, source_path: str = None,
                  check_audio: bool = False, stderr: str = "") -> list:
    """14122026 Run the checks and send every problem to the listener; never raises."""
    problems = []
    try:
        if is_input_truncated(stderr):
            problems.append(_("The input file looks cut off (FFmpeg reported an early end of file). "
                              "The output may be incomplete."))
        problems += check_output(path, expected_duration, source_path, check_audio)
    except Exception as e:
        print(f"[output_check] {e}")
    for problem in problems:
        warn(_("[Warning] {problem}").format(problem=problem))
    return problems
