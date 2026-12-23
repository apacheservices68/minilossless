# Author: Banh Vinh (@apacheservices68)
"""Check that videos can be concatenated without re-encoding, and merge them in the background."""
import os

from PyQt6.QtCore import QThread, pyqtSignal

import app.services.ffmpeg_service as ffmpeg_service
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled


def picture_turn(stream: dict) -> int:
    """12232026 Degrees a player turns the stored picture before showing it: 0, 90, 180 or 270."""
    turns = [side.get("rotation") for side in stream.get("side_data_list", []) if side.get("rotation") is not None]
    try:
        return round(float(turns[0] if turns else stream.get("tags", {}).get("rotate", 0)) / 90) * 90 % 360
    except (TypeError, ValueError):
        return 0


def direction(stream: dict) -> str:
    """How the picture looks to the viewer. Phones store a vertical video as a horizontal one that has to be turned."""
    width, height = stream.get("width") or 0, stream.get("height") or 0
    if picture_turn(stream) in (90, 270):
        width, height = height, width
    return _("vertical") if height > width else _("horizontal") if width > height else _("square")


def stream_signature(path: str) -> dict:
    """12062026 The parameters that must match for a lossless concat; {} if the file cannot be read."""
    info = ffmpeg_service.get_video_info(path)
    signature = {}
    for stream in info.get("streams", []):
        kind = stream.get("codec_type")
        if kind == "video" and "video" not in signature and stream.get("disposition", {}).get("attached_pic") != 1:
            signature["video"] = {
                _("video codec"): stream.get("codec_name"),
                _("resolution"): "{}x{}".format(stream.get("width"), stream.get("height")),
                _("direction"): direction(stream),
                _("rotation"): "{}°".format(picture_turn(stream)),
                _("pixel format"): stream.get("pix_fmt"),
                _("frame rate"): stream.get("r_frame_rate"),
            }
        elif kind == "audio" and "audio" not in signature:
            signature["audio"] = {
                _("audio codec"): stream.get("codec_name"),
                _("sample rate"): stream.get("sample_rate"),
                _("channels"): stream.get("channels"),
            }
    return signature


def check_compatibility(paths: list[str]) -> list[list[str]]:
    """
    Compare every file with the first one. Return one list of problems per file;
    an empty list means the file matches.
    """
    signatures = [stream_signature(path) for path in paths]
    reference = signatures[0] if signatures else {}
    results = []
    for index, signature in enumerate(signatures):
        problems = []
        if not signature:
            problems.append(_("cannot read this file"))
        elif index > 0:
            for kind in ("video", "audio"):
                ref_group, group = reference.get(kind), signature.get(kind)
                if ref_group is None and group is None:
                    continue
                if (ref_group is None) != (group is None):
                    problems.append(_("{kind} stream differs from the first file").format(kind=kind))
                    continue
                for key, value in group.items():
                    if value != ref_group[key]:
                        problems.append(_("{key}: {value} (first file: {expected})").format(
                            key=key, value=value, expected=ref_group[key]))
        results.append(problems)
    return results


def default_output_path(paths: list[str]) -> str:
    base, ext = os.path.splitext(paths[0])
    return f"{base}_merged{ext}"


class MergeWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)   # output path
    error_signal = pyqtSignal(str)

    def __init__(self, input_paths: list[str], output_path: str, discard_audio: bool = False):
        super().__init__()
        self.input_paths = list(input_paths)
        self.output_path = output_path
        self.discard_audio = discard_audio
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        self.log_signal.emit(_("Merging {count} videos...").format(count=len(self.input_paths)))
        with self.job.running(self.output_path):
            try:
                ffmpeg_service.merge_videos(self.input_paths, self.output_path, discard_audio=self.discard_audio)
            except JobCancelled:
                return
            except Exception as e:
                if not self.job.cancelled:
                    self.error_signal.emit(str(e))
                return
            self.job.completed = True
        self.finished_signal.emit(self.output_path)
