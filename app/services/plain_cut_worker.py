# Author: Banh Vinh (@apacheservices68)
"""
12272026 The lossless cut without Smart Cut, as a background job: the window stays usable and the cut can be cancelled.

It has the signals and attributes of SmartCutWorkerV2, so the Cut page handles both in the same way.
"""
import os
import shutil
import tempfile
import traceback

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.i18n import _
from app.core.process_control import Job
from app.services import ffmpeg_service


class PlainCutWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)
    segment_started = pyqtSignal(int, int)  # segment number, total

    def __init__(self, input_path: str, segments: list, options: dict, merged_path: str, parent=None):
        super().__init__(parent)
        self.input_path = input_path
        self.dest_dir = os.path.dirname(input_path)
        # 12272026 Copies: the lists can be edited in the window while the job runs
        self.segments = [dict(segment) for segment in segments]
        self.options = {**options, "tracks": [dict(track) for track in options.get("tracks") or []]}
        self.merged_path = merged_path
        self.output_files = []
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        work_dir = message = error = None
        with self.job.running():
            try:
                # 12272026 A private folder: nothing half-written or temporary is ever left beside the video
                work_dir = tempfile.mkdtemp(prefix=".cut_tmp_", dir=self.dest_dir or ".")
                message = self._export(work_dir)
            except Exception as e:
                if self.job.cancelled:
                    self.log_signal.emit(_("Cancelled by user."))
                else:
                    print(traceback.format_exc())
                    error = _("An error occurred during export: {error}").format(error=str(e))
            finally:
                if work_dir:
                    shutil.rmtree(work_dir, ignore_errors=True)
        if error:
            self.log_signal.emit(error)
            self.error_signal.emit(error)
        elif message:
            self.finished_signal.emit(message)

    def _export(self, work_dir) -> str:
        """Cut into work_dir, then move the finished files beside the video. Returns the final message."""
        mode, tracks = self.options.get("export_mode", "separate"), self.options["tracks"]
        base, ext = os.path.splitext(os.path.basename(self.input_path))
        count = len(self.segments)
        self.log_signal.emit(_("Starting export in '{export_mode}' mode...").format(export_mode=mode))
        parts = []
        for i, segment in enumerate(self.segments):
            self.job.check()
            self.segment_started.emit(i + 1, count)
            start = ffmpeg_service.format_seconds_to_time(segment["start"])
            end = ffmpeg_service.format_seconds_to_time(segment["end"])
            if mode == "merge":
                name = f"temp_{base}_{i}{ext}"
                self.log_signal.emit(_("Cutting segment {number}/{count} for merge...").format(number=i + 1, count=count))
            else:
                name = f"{base}_{i + 1}_{start.replace(':', '-')}_{end.replace(':', '-')}{ext}"
                self.log_signal.emit(_("Exporting segment {number}/{count} to {output_path}...").format(
                    number=i + 1, count=count, output_path=os.path.join(self.dest_dir, name)))
            part = os.path.join(work_dir, name)
            ffmpeg_service.cut_video(self.input_path, part, start, end, segment["end"] - segment["start"], tracks=tracks)
            parts.append(part)

        merged = None
        if mode == "merge":
            self.log_signal.emit(_("Merging {count} segments into {output_path}...").format(
                count=count, output_path=self.merged_path))
            merged = os.path.join(work_dir, f"merged{ext}")
            ffmpeg_service.merge_videos(parts, merged, tracks=tracks)
        self.job.check()

        if mode != "merge" or not self.options.get("do_cleanup", False):
            for part in parts:
                os.replace(part, os.path.join(self.dest_dir, os.path.basename(part)))
        if merged is None:
            return _("Successfully exported {count} separate files.").format(count=count)
        os.replace(merged, self.merged_path)
        self.output_files.append(self.merged_path)
        return _("Successfully merged segments into {output_filename}.").format(
            output_filename=os.path.basename(self.merged_path))
