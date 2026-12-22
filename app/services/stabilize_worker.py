# Author: Banh Vinh (@apacheservices68)
"""14122026 Background job for stabilize_service: measure the shake, then correct it (GPU encode when possible)."""
import shutil
import subprocess
import tempfile

from PyQt6.QtCore import QThread, pyqtSignal

from app.core import output_check
from app.core.helpers import check_cuda_support, parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import export_options, speed_service, stabilize_service


class StabilizeWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, input_path: str, level: str, zoom: int):
        super().__init__()
        self.input_path = input_path
        self.level = level
        self.zoom = zoom
        self.output_path = stabilize_service.output_path(input_path)
        self.job = Job()
        self.export = export_options.current()  # 12222026 as the source, unless v2 set something else

    def cancel(self):
        self.job.cancel()

    def run(self):
        work_dir = tempfile.mkdtemp(prefix="stab_")
        try:
            with self.job.running(self.output_path):
                try:
                    self._process(work_dir)
                except JobCancelled:
                    self.finished_signal.emit(False, _("Cancelled by user."))
                except Exception as e:
                    self.finished_signal.emit(False, str(e))
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    def _process(self, work_dir):
        info = speed_service.probe(self.input_path)
        self.log_signal.emit(_("Measuring the shake (pass 1 of 2)..."))
        error = self._run(stabilize_service.build_detect_command(self.input_path, self.level), work_dir, 0, 50, info.duration)
        if error:
            raise Exception(error)
        # 14122026 Checked here, in the worker thread: the check encodes one test frame
        use_gpu = check_cuda_support()
        self.log_signal.emit(_("Correcting the picture (pass 2 of 2) using: {mode}").format(
            mode="GPU (NVIDIA CUDA)" if use_gpu else "CPU (libx264)"))
        error = self._transform(work_dir, info, use_gpu)
        if error and use_gpu and not self.job.cancelled:
            self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
            error = self._transform(work_dir, info, False)
        if self.job.cancelled:
            raise JobCancelled(_("Cancelled by user."))
        if error:
            raise Exception(error)
        self.job.completed = True
        self.progress.emit(100)
        output_check.report_output(self.output_path, info.duration, self.input_path, check_audio=True)
        self.finished_signal.emit(True, self.output_path)

    def _transform(self, work_dir, info, use_gpu) -> str:
        cmd = stabilize_service.build_transform_command(
            self.input_path, self.output_path, self.level, self.zoom, use_gpu, info.fps)
        cmd = export_options.adapt(cmd, self.export, self.input_path)
        return self._run(cmd, work_dir, 50, 100, info.duration)

    def _run(self, cmd, work_dir, scale_from, scale_to, duration) -> str:
        """Run FFmpeg inside work_dir (where transforms.trf lives); return an error text, or "" when it succeeded."""
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   cwd=work_dir, text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, duration)
            if percent is not None:
                self.progress.emit(scale_from + percent * (scale_to - scale_from) // 100)
        process.wait()
        if self.job.cancelled:
            raise JobCancelled(_("Cancelled by user."))
        if process.returncode == 0:
            return ""
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)
