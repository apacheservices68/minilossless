# Author: Banh Vinh (@apacheservices68)
"""Prepare the runtime environment, mainly for the packaged build on Windows."""
import os
import subprocess
import sys
import tempfile

from app.core.ffmpeg_resolver import get_ffmpeg_path

CREATE_NO_WINDOW = 0x08000000
LOG_FILE_NAME = "app.log"
HW_DECODE_VARIABLE = "QT_FFMPEG_DECODING_HW_DEVICE_TYPES"


def _default_log_dir() -> str:
    root = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    return os.path.join(root, "minilossless")


def _open_log(log_dir: str):
    try:
        os.makedirs(log_dir, exist_ok=True)
        return open(os.path.join(log_dir, LOG_FILE_NAME), "w", encoding="utf-8", buffering=1)
    except OSError:
        return open(os.devnull, "w", encoding="utf-8")


def ensure_std_streams(log_dir: str = None) -> None:
    """--windowed builds have sys.stdout/stderr = None; the Windows console is not UTF-8."""
    log = None
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if stream is None:
            log = log or _open_log(log_dir or _default_log_dir())
            setattr(sys, name, log)
        elif hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def hide_console_windows(module=subprocess) -> None:
    """Keep ffmpeg/ffprobe calls (including via ffmpeg-python) from opening a console window."""
    base = module.Popen
    if getattr(base, "hides_console", False):
        return

    class NoConsolePopen(base):
        hides_console = True

        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | CREATE_NO_WINDOW
            super().__init__(*args, **kwargs)

    module.Popen = NoConsolePopen


def disable_player_hw_decoding() -> None:
    """
    12102026 The players decode on the CPU on Windows: with several tabs holding a video, GPU decoding blacked the
    screen out and crashed Qt6Gui.dll. FFmpeg exports still use the GPU. A value set by the user is kept.
    """
    if sys.platform == "win32":
        os.environ.setdefault(HW_DECODE_VARIABLE, "none")  # an unknown name leaves Qt no hardware device


def setup_runtime() -> None:
    ensure_std_streams()
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        hide_console_windows()
    disable_player_hw_decoding()  # before Qt Multimedia opens a video
    # Add assets/bin to PATH for bare "ffmpeg"/"ffprobe" calls
    get_ffmpeg_path()
