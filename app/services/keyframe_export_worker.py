# Author: Banh Vinh (@apacheservices68)
"""Background job for keyframe_service: draws the layers frame by frame and feeds them to FFmpeg."""
import subprocess
import tempfile

from PyQt6.QtCore import QThread, pyqtSignal

from app.core.helpers import check_cuda_support
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import export_options, keyframe_renderer, keyframe_service, subtitle_service


class KeyframeExportWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, input_path: str, layers: list):
        super().__init__()
        self.input_path = input_path
        self.layers = layers
        self.output_path = keyframe_service.output_path(input_path)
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
        keyframe_service.validate_layers(self.layers)
        size = subtitle_service.probe(self.input_path)
        # 12062026 Checked here, in the worker thread: the check encodes one test frame
        use_gpu = check_cuda_support()
        self.log_signal.emit(_("Starting keyframe export using: {mode}").format(
            mode="GPU (NVIDIA CUDA)" if use_gpu else "CPU (libx264)"))
        error = self._encode(size, use_gpu)
        if error and use_gpu and not self.job.cancelled:
            self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
            error = self._encode(size, False)
        if self.job.cancelled:
            raise JobCancelled(_("Cancelled by user."))
        if error:
            raise Exception(error)
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, self.output_path)

    def _encode(self, size, use_gpu) -> str:
        """Run FFmpeg once, feeding it every frame; return an error text, or "" when it succeeded."""
        frames = keyframe_renderer.FrameRenderer(self.layers, size.width, size.height)
        for layer in frames.missing():
            self.log_signal.emit(_("Skipped a layer whose picture cannot be read: {path}").format(
                path=layer.static.get("path", "")))
        blocks = [(layer.static["block_x"], layer.static["block_y"]) for layer in frames.pixelate]
        cmd = keyframe_service.build_command(self.input_path, self.output_path, size.width, size.height,
                                             size.fps, use_gpu, blocks)
        cmd = export_options.adapt(cmd, self.export, self.input_path)
        # 12062026 The error text goes to a file, not a pipe: nothing has to read it while the frames are written
        log = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
        total = keyframe_service.frame_count(size.duration, size.fps)
        blank = bytes(size.width * size.height * 4 * (1 + len(blocks)))  # the overlay and one mask per area
        last_signature, last_bytes = None, blank
        try:
            for index in range(total):
                self.job.check()
                t = index * size.fps.denominator / size.fps.numerator
                signature = keyframe_service.signature(self.layers, t)
                if signature != last_signature:
                    # An empty picture and an unchanged picture are not drawn again
                    last_bytes = (keyframe_renderer.to_bgra_bytes(frames.render(t)) + frames.masks(t)
                                  if signature else blank)
                    last_signature = signature
                try:
                    process.stdin.write(last_bytes)
                except (BrokenPipeError, OSError):
                    break  # FFmpeg stopped early; its message says why
                if index % 5 == 0:
                    self.progress.emit(min(99, index * 100 // total))
        finally:
            try:
                process.stdin.close()
            except OSError:
                pass
            process.wait()
        if process.returncode == 0:
            log.close()
            return ""
        log.seek(0)
        tail = [line.strip() for line in log.read().splitlines() if line.strip()][-8:]
        log.close()
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)
