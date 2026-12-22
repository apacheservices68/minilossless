# Author: Banh Vinh (@apacheservices68)
"""12222026 Background jobs for crop_follow_service: find the face, and export the video with the moving crop box."""
import os
import shutil
import subprocess
import tempfile

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.helpers import check_cuda_support, parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import crop_follow_service, export_options, face_follow_service, speed_service


class CropFaceSearchWorker(QThread):
    """Looks at the whole video once. The outcome is in `done`, `error` and `runs`."""
    progress = pyqtSignal(int)
    finished_signal = pyqtSignal()

    def __init__(self, input_path: str, playhead: float, center: tuple, frame_size: tuple):
        super().__init__()
        self.input_path = input_path
        self.playhead = playhead
        self.center = center
        self.frame_size = frame_size
        self.runs = []
        self.done = False
        self.error = ""
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        try:
            duration = speed_service.probe(self.input_path).duration
            frames = list(face_follow_service.scan_faces(
                self.input_path, 0.0, duration + 1, self.frame_size, self.progress.emit, self.job.check,
                tilt=False, max_fps=60.0))
            self.runs = crop_follow_service.faces_path(frames, self.playhead, self.center)
            if not self.runs:
                self.error = _("No face was found in the video.")
        except JobCancelled:
            self.error = _("Cancelled by user.")
        except Exception as error:
            self.error = str(error) or type(error).__name__
        self.done = True
        self.finished_signal.emit()


class CropFollowWorker(QThread):
    """Same signals as CropWorker, so the page handles both alike."""
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, input_path: str, output_path: str, camera, frame_size: tuple):
        super().__init__()
        self.input_path = input_path
        self.output_path = output_path
        self.camera = camera
        self.frame_size = frame_size
        self.job = Job()
        self.export = export_options.current()

    def cancel(self):
        self.job.cancel()

    def run(self):
        work_dir = tempfile.mkdtemp(prefix="crop_")
        try:
            with self.job.running(self.output_path):
                try:
                    self._process(work_dir)
                except JobCancelled:
                    self.finished_signal.emit(False, _("Cancelled by user."))
                except Exception as error:
                    self.finished_signal.emit(False, str(error))
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    def _process(self, work_dir):
        info = speed_service.probe(self.input_path)
        moves = self.camera.moves(float(info.fps))
        with open(os.path.join(work_dir, crop_follow_service.COMMANDS_FILE), "w", encoding="ascii") as file:
            file.write(crop_follow_service.commands_text(moves, crop_follow_service.video_offset(self.input_path)))
        use_gpu = check_cuda_support()  # checked here, in the worker thread: it encodes one test frame
        self.log_signal.emit(_("Starting Crop process using: {mode}").format(
            mode="GPU (NVIDIA CUDA)" if use_gpu else "CPU (libx264)"))
        error = self._encode(work_dir, moves, info, use_gpu)
        if error and use_gpu:
            self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
            error = self._encode(work_dir, moves, info, False)
        if error:
            raise RuntimeError(error)
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, self.output_path)

    def _encode(self, work_dir, moves, info, use_gpu) -> str:
        """Run FFmpeg inside work_dir, where the moves are; return an error text, or "" when it succeeded."""
        cmd = crop_follow_service.build_command(self.input_path, self.output_path, self.camera.size, self.frame_size,
                                                moves[0][1:], use_gpu, info.fps)
        cmd = export_options.adapt(cmd, self.export, self.input_path, self.camera.size)
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   cwd=work_dir, text=True, encoding="utf-8", errors="replace")
        tail = []
        for line in process.stdout:
            tail = (tail + [line.strip()])[-8:]
            percent = parse_ffmpeg_progress(line, info.duration)
            if percent is not None:
                self.progress.emit(percent)
        process.wait()
        self.job.check()
        if process.returncode == 0:
            return ""
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)
