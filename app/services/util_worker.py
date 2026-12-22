import subprocess
import re
from PyQt6.QtCore import QThread, pyqtSignal
from app.core.helpers import parse_ffmpeg_progress
from app.core.process_control import Job
from app.services import export_options
from app.services.util_service import UtilService
from app.core.i18n import _

class UtilWorker(QThread):
    progress = pyqtSignal(int)          # % Tiến độ (0-100)
    log_signal = pyqtSignal(str)        # Log xuất ra giao diện
    finished_signal = pyqtSignal(bool, str) # (Success status, Output path hoặc Lỗi)

    def __init__(
        self, 
        input_path: str, 
        output_path: str, 
        mode: str = "rotate",              # "rotate" hoặc "resize"
        rotate_option: str = None,         # Option chọn từ Rotate Block
        target_size: tuple = (0, 0),       # (width, height) dùng cho Resize Block
        duration_sec: float = 0
    ):
        super().__init__()
        self.input_path = input_path
        self.output_path = output_path
        self.mode = mode
        self.rotate_option = rotate_option
        self.target_size = target_size
        self.duration_sec = duration_sec
        self.service = UtilService()
        self._is_cancelled = False
        self.job = Job()
        self.export = export_options.current()  # 12222026 as the source, unless v2 set something else

    def run(self):
        with self.job.running(self.output_path):
            self._process()

    def _process(self):
        mode_str = self.service.get_execution_mode_str()
        self.log_signal.emit(_("Starting resize & rotate process using: {mode_str}").format(mode_str=mode_str))

        # Kiểm tra MODE để gọi build_command tương ứng
        if self.mode == "rotate":
            cmd = self.service.build_rotate_command(
                self.input_path, self.output_path, self.rotate_option
            )
        elif self.mode == "resize":
            width, height = self.target_size
            cmd = self.service.build_resize_command(
                self.input_path, self.output_path, width, height
            )
        else:
            self.finished_signal.emit(False, _("Invalid mode: {mode}").format(mode=self.mode))
            return

        if not cmd:
            self.finished_signal.emit(False, _("Failed to build FFmpeg command."))
            return

        resizing = self.mode == "resize"  # its own size is the one that counts
        cmd = export_options.adapt(cmd, self.export, self.input_path, self.target_size if resizing else None,
                                   resize=not resizing)
        self.log_signal.emit(_("Executing Command: {command}").format(command=' '.join(cmd)))

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,  # 14122026 never inherit the app's stdin
                universal_newlines=True,
                encoding='utf-8',
                errors='replace'
            )

            for line in process.stdout:
                if self._is_cancelled:
                    process.kill()
                    self.finished_signal.emit(False, _("Process cancelled by user."))
                    return
                if (pct := parse_ffmpeg_progress(line, self.duration_sec)) is not None:
                    self.progress.emit(pct)

            process.wait()

            if process.returncode == 0:
                self.job.completed = True
                self.progress.emit(100)
                self.finished_signal.emit(True, self.output_path)
            else:
                self.finished_signal.emit(False, _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode))

        except Exception as e:
            self.finished_signal.emit(False, str(e))

    def cancel(self):
        self._is_cancelled = True
        self.job.cancel()