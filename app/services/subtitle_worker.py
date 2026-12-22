# Author: Banh Vinh (@apacheservices68)
"""Background job for subtitle_service: writes the ASS file, then burns it in on the GPU, else on the CPU."""
import os
import subprocess
import tempfile

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.helpers import check_cuda_support, parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import export_options, subtitle_service


class SubtitleWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, input_path: str, options: subtitle_service.SubtitleOptions):
        super().__init__()
        self.input_path = input_path
        self.options = options
        self.output_path = subtitle_service.output_path(input_path)
        self.job = Job()
        self.export = export_options.current()  # 12222026 as the source, unless v2 set something else

    def cancel(self):
        self.job.cancel()

    def run(self):
        with self.job.running(self.output_path):
            try:
                self._process()
            except JobCancelled:
                self.finished_signal.emit(False, _("Cancelled by user."))
            except Exception as e:
                self.finished_signal.emit(False, str(e))

    def _process(self):
        subtitle_service.validate_lines(self.options.lines)
        size = subtitle_service.probe(self.input_path)
        # 12062026 Checked here, in the worker thread: the check encodes one test frame
        use_gpu = check_cuda_support()
        self.log_signal.emit(_("Starting subtitle burn using: {mode}").format(
            mode="GPU (NVIDIA CUDA)" if use_gpu else "CPU (libx264)"))
        handle, ass_path = tempfile.mkstemp(suffix=".ass", prefix="sub_")
        os.close(handle)
        try:
            subtitle_service.write_ass_file(ass_path, self.options.lines, self.options.style, size)
            error = self._encode(ass_path, size, use_gpu)
            if error and use_gpu and not self.job.cancelled:
                self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
                error = self._encode(ass_path, size, False)
        finally:
            try:
                os.remove(ass_path)
            except OSError:
                pass
        if self.job.cancelled:
            raise JobCancelled(_("Cancelled by user."))
        if error:
            raise Exception(error)
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, self.output_path)

    def _encode(self, ass_path, size, use_gpu) -> str:
        """Run FFmpeg once; return an error text, or "" when it succeeded."""
        cmd = subtitle_service.build_command(self.input_path, self.output_path, ass_path,
                                             subtitle_service.bundled_fonts_dir(), use_gpu, size.fps)
        cmd = export_options.adapt(cmd, self.export, self.input_path)
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, size.duration)
            if percent is not None:
                self.progress.emit(percent)
        process.wait()
        if process.returncode == 0:
            return ""
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)
