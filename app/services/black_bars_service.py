# Author: Banh Vinh (@apacheservices68)
"""
12222026 Find the black bars around a video with FFmpeg's cropdetect. A few short pieces along the video are looked at
and the box that holds the picture of all of them is taken, so a dark scene cannot make the crop too tight.
"""
import re
import subprocess

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.ffmpeg_config import FFMPEG_PATH
from app.core.process_control import Job, JobCancelled

PIECES = (0.08, 0.25, 0.42, 0.58, 0.75, 0.92)  # of the duration
FRAMES = 12  # per piece
MIN_BAR = 4  # pixels; less is noise at the edge of the picture
CROP_LINE = re.compile(r"crop=(-?\d+):(-?\d+):(-?\d+):(-?\d+)")


def build_detect_command(path: str, seconds: float) -> list:
    return [FFMPEG_PATH, "-hide_banner", "-nostdin", "-threads", "2", "-ss", f"{seconds:.3f}", "-i", path,
            "-map", "0:v:0", "-an", "-sn", "-frames:v", str(FRAMES), "-vf", "cropdetect=round=2:reset=0",
            "-f", "null", "-"]


def parse_box(text: str):
    """(x, y, w, h) of the last line cropdetect printed; None for a black piece, which has no picture."""
    found = CROP_LINE.findall(text or "")
    if not found:
        return None
    w, h, x, y = map(int, found[-1])
    return (x, y, w, h) if w > 0 and h > 0 and x >= 0 and y >= 0 else None


def picture_box(boxes: list, width: int, height: int):
    """The box around the picture, or None when there are no bars worth a cut."""
    boxes = [box for box in boxes if box is not None]
    if not boxes:
        return None
    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right = min(width, max(b[0] + b[2] for b in boxes))
    bottom = min(height, max(b[1] + b[3] for b in boxes))
    if max(left, top, width - right, height - bottom) < MIN_BAR:
        return None
    return left, top, right - left, bottom - top


class BlackBarsWorker(QThread):
    done = pyqtSignal(str, object)  # video path, (x, y, w, h) or None
    failed = pyqtSignal(str, str)  # video path, error

    def __init__(self, path: str, width: int, height: int, duration_sec: float):
        super().__init__()
        self.path = path
        self.size = (width, height)
        self.duration = duration_sec
        self.job = Job()

    def run(self):
        try:
            boxes = []
            for part in PIECES:
                self.job.check()
                process = subprocess.Popen(
                    build_detect_command(self.path, self.duration * part), stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
                self.job.add(process)
                output = process.communicate()[1]
                self.job.check()
                if process.returncode != 0:
                    raise RuntimeError(output.strip().splitlines()[-1] if output.strip() else "FFmpeg")
                boxes.append(parse_box(output))
            self.done.emit(self.path, picture_box(boxes, *self.size))
        except JobCancelled:
            pass
        except (OSError, RuntimeError) as error:
            self.failed.emit(self.path, str(error))

    def cancel(self):
        self.job.cancel()
