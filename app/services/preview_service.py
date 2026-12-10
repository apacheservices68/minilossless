# Author: Banh Vinh (@apacheservices68)
"""
H.264 copies for the players of videos Qt cannot show. Qt's FFmpeg decodes AV1 on the GPU only, so without an
AV1-capable GPU the picture stays black. Only the players use the copy; processing keeps the original file.
No Qt in this module.
"""
import hashlib
import os
import subprocess

from app.core import user_cache
from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.core.helpers import FALLBACK_QUALITY, MP4_AUDIO_CODECS, get_source_streams

PREVIEW_CODECS = ("av1",)
KEPT_PREVIEWS = 5

_previews = {}  # original path -> preview path


class PreviewCancelled(Exception):
    pass


def _probe(path: str, entries: str, *stream) -> str:
    result = subprocess.run(
        [get_ffprobe_path(), "-v", "error", *stream, "-show_entries", entries, "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return result.stdout.strip()


def needs_preview(path: str) -> bool:
    try:
        return _probe(path, "stream=codec_name", "-select_streams", "v:0") in PREVIEW_CODECS
    except OSError:
        return False


def preview_dir() -> str:
    return os.path.join(user_cache.cache_dir(), "previews")


def preview_file(path: str) -> str:
    """The name depends on the file's size and time, so a changed video gets a new copy."""
    info = os.stat(path)
    key = f"{os.path.abspath(path)}|{info.st_size}|{info.st_mtime_ns}"
    return os.path.join(preview_dir(), hashlib.sha256(key.encode("utf-8")).hexdigest()[:24] + ".mp4")


def use_preview(original: str, preview: str) -> None:
    _previews[os.path.abspath(original)] = preview


def playback_path(path: str) -> str:
    """The file a player should open for `path`."""
    preview = _previews.get(os.path.abspath(path))
    return preview if preview and os.path.isfile(preview) else path


def _drop_old(keep: str) -> None:
    folder = preview_dir()
    files = [os.path.join(folder, name) for name in os.listdir(folder)]
    files = sorted((f for f in files if f != keep), key=os.path.getmtime, reverse=True)
    for old in files[KEPT_PREVIEWS - 1:]:
        try:
            os.remove(old)
        except OSError:
            pass  # still open in a player


def build_preview(path: str, on_progress=lambda percent: None, is_cancelled=lambda: False) -> str:
    """Make (or reuse) the copy: same size and timing as the original, so positions on screen still match."""
    output = preview_file(path)
    if os.path.isfile(output):
        return output
    os.makedirs(preview_dir(), exist_ok=True)
    try:
        duration = float(_probe(path, "format=duration"))
    except ValueError:
        duration = 0.0
    part = output[:-4] + ".part.mp4"
    # 12102026 Same size as the source, so the same video bitrate; the audio is only copied
    bitrate, audio_codecs = get_source_streams(path)
    rate = ["-b:v", str(bitrate)] if bitrate else ["-crf", FALLBACK_QUALITY]
    audio = "copy" if all(codec in MP4_AUDIO_CODECS for codec in audio_codecs) else "aac"
    command = [
        get_ffmpeg_path(), "-y", "-v", "error", "-nostats", "-progress", "pipe:1", "-i", path,
        "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-c:v", "libx264", "-preset", "veryfast", *rate, "-pix_fmt", "yuv420p",
        "-c:a", audio, "-movflags", "+faststart", part,
    ]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               text=True, encoding="utf-8", errors="replace")
    try:
        for line in process.stdout:
            if is_cancelled():
                raise PreviewCancelled()
            name, _sep, value = line.strip().partition("=")
            if name == "out_time_us" and duration > 0 and value.isdigit():
                on_progress(min(99, int(int(value) / 1e6 / duration * 100)))
        if process.wait() != 0:
            raise OSError(f"FFmpeg exit code {process.returncode}")
        os.replace(part, output)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()
        if os.path.exists(part):
            os.remove(part)
    _drop_old(output)
    return output
