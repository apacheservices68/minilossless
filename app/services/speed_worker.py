# Author: Banh Vinh (@apacheservices68)
"""Background job for speed_service: probes the video, encodes on the GPU when it can, else on the CPU."""
import subprocess

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.helpers import check_cuda_support, parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import export_options, speed_service


class SpeedWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, input_path: str, options: speed_service.SpeedOptions):
        super().__init__()
        self.input_path = input_path
        self.options = options
        self.output_path = speed_service.output_path(input_path, options.video_speed)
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
        info = speed_service.probe(self.input_path)
        total = speed_service.output_duration(info, self.options)
        # 12062026 Checked here, in the worker thread: the check encodes one test frame
        use_gpu = check_cuda_support()
        self.log_signal.emit(_("Starting speed change using: {mode}").format(
            mode="GPU (NVIDIA CUDA)" if use_gpu else "CPU (libx264)"))
        error = self._encode(info, total, use_gpu)
        if error and use_gpu and not self.job.cancelled:
            self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
            error = self._encode(info, total, False)
        if self.job.cancelled:
            raise JobCancelled(_("Cancelled by user."))
        if error:
            raise Exception(error)
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, self.output_path)

    def _encode(self, info, total, use_gpu) -> str:
        """Run FFmpeg once; return an error text, or "" when it succeeded."""
        cmd = speed_service.build_command(self.input_path, self.output_path, self.options, info, use_gpu)
        cmd = export_options.adapt(cmd, self.export, self.input_path)
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, total)
            if percent is not None:
                self.progress.emit(percent)
        process.wait()
        if process.returncode == 0:
            return ""
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)
