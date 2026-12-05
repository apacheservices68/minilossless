"""Chuẩn bị môi trường chạy, chủ yếu cho bản đóng gói trên Windows."""
import os
import subprocess
import sys
import tempfile

from app.core.ffmpeg_resolver import get_ffmpeg_path

CREATE_NO_WINDOW = 0x08000000
LOG_FILE_NAME = "app.log"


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
    """Bản --windowed có sys.stdout/stderr = None; console Windows thì không phải UTF-8."""
    log = None
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if stream is None:
            log = log or _open_log(log_dir or _default_log_dir())
            setattr(sys, name, log)
        elif hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def hide_console_windows(module=subprocess) -> None:
    """Không cho mỗi lần gọi ffmpeg/ffprobe (kể cả qua ffmpeg-python) bật cửa sổ console."""
    base = module.Popen
    if getattr(base, "hides_console", False):
        return

    class NoConsolePopen(base):
        hides_console = True

        def __init__(self, *args, **kwargs):
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | CREATE_NO_WINDOW
            super().__init__(*args, **kwargs)

    module.Popen = NoConsolePopen


def setup_runtime() -> None:
    ensure_std_streams()
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        hide_console_windows()
    # Đưa assets/bin vào PATH cho các lệnh gọi "ffmpeg"/"ffprobe" trần
    get_ffmpeg_path()
