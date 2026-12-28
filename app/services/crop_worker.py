import subprocess
from PyQt6.QtCore import QThread, pyqtSignal
from app.core.helpers import parse_ffmpeg_progress
from app.core.process_control import Job
from app.services import export_options
from app.services.crop_service import CropService
from app.core.i18n import _

class CropWorker(QThread):
    progress = pyqtSignal(int)          # % Tiến độ (0-100)
    log_signal = pyqtSignal(str)        # Log xuất ra giao diện
    finished_signal = pyqtSignal(bool, str) # (Success status, Output path hoặc Lỗi)

    def __init__(self, input_path: str, output_path: str, x: int, y: int, w: int, h: int, duration_sec: float = 0):
        super().__init__()
        self.input_path = input_path
        self.output_path = output_path
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.duration_sec = duration_sec
        self.service = CropService()
        self._is_cancelled = False
        self.job = Job()
        self.export = export_options.current()  # 12222026 as the source, unless v2 set something else

    def run(self):
        with self.job.running(self.output_path):
            self._process()

    def _process(self):
        """12272026 The GPU can fail on a video although its test frame worked: then the CPU does it, as in the other tools."""
        try:
            error = self._encode()
            if error and self.service.use_gpu and not self.job.cancelled:
                self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
                self.service.use_gpu = False
                error = self._encode()
        except Exception as e:
            error = str(e)
        if self._is_cancelled:
            error = _("Process cancelled by user.")
        if error:
            self.finished_signal.emit(False, error)
            return
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, self.output_path)

    def _encode(self) -> str:
        """Run FFmpeg once; return an error text, or "" when it succeeded."""
        mode_str = self.service.get_execution_mode_str()
        self.log_signal.emit(_("Starting Crop process using: {mode}").format(mode=mode_str))

        cmd = self.service.build_crop_command(
            self.input_path, self.output_path, self.x, self.y, self.w, self.h
        )
        cmd = export_options.adapt(cmd, self.export, self.input_path, (self.w, self.h))
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,  # 14122026 never inherit the app's stdin
            universal_newlines=True,
            encoding='utf-8',
            errors='replace'
        )
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            if (pct := parse_ffmpeg_progress(line, self.duration_sec)) is not None:
                self.progress.emit(pct)
        process.wait()
        if process.returncode == 0:
            return ""
        return _("FFmpeg failed with exit code {code}").format(code=process.returncode) + "\n" + "\n".join(tail)

    def cancel(self):
        self._is_cancelled = True
        self.job.cancel()
