# Author: Banh Vinh (@apacheservices68)
"""
12232026 A round, even frame rate for the exports that push raw frames into FFmpeg.

Raw frames carry no time, so FFmpeg shows them at one fixed rate. The rate is rounded (59.96 becomes 60) by repeating
a frame now and then; every frame stays at the moment it had in the source, and the sound is not touched.
"""
from app.core.helpers import my_round

DEFAULT_FPS = 30


def _rate(text) -> float:
    try:
        top, _sep, bottom = str(text).partition("/")
        return float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def even_fps(average, grid) -> int:
    """The rate for a video with this avg_frame_rate and r_frame_rate; an uneven video gets the rate of its fast parts."""
    average, grid = _rate(average), _rate(grid)
    if average <= 0:
        return DEFAULT_FPS
    if grid <= 0 or abs(average - grid) <= 0.005 * grid:
        return max(1, my_round(average))
    return my_round(grid) if average < grid <= 60 else max(DEFAULT_FPS, my_round(average))


def timing(info: dict, opened_fps: float) -> tuple[int, float]:
    """(frame rate, seconds the picture starts after the file) from ffprobe; `opened_fps` when it tells nothing."""
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"
                  and s.get("disposition", {}).get("attached_pic") != 1), {})
    fps = even_fps(video.get("avg_frame_rate") if _rate(video.get("avg_frame_rate")) > 0 else opened_fps,
                   video.get("r_frame_rate"))
    try:
        lead = float(video["start_time"]) - float(info["format"]["start_time"])
    except (KeyError, TypeError, ValueError):
        lead = 0.0
    return fps, max(0.0, lead)


class SteadyFrames:
    """Gives `write` the frames one by one at an even rate: repeats one until the next is due, leaves out what is too much."""

    def __init__(self, write, fps, lead=0.0):
        self.write, self.fps, self.lead = write, fps, lead
        self.held, self.seconds, self.written = None, None, 0

    def put(self, frame, seconds):
        if self.seconds is not None and seconds <= self.seconds:
            seconds = self.seconds + 1 / self.fps  # no usable time: right after the one before
        self._fill(frame if self.held is None else self.held, seconds)
        self.held, self.seconds = frame, seconds

    def _fill(self, frame, seconds):
        due = my_round((self.lead + seconds) * self.fps)
        while self.written < due:
            self.write(frame)
            self.written += 1

    def finish(self):
        """The last frame is shown for one step."""
        if self.held is not None:
            self._fill(self.held, self.seconds + 1 / self.fps)
