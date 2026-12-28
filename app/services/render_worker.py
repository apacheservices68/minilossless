# Author: Banh Vinh (@apacheservices68)
"""12262026 Background job of render_service: feeds FFmpeg what Python draws, reports progress, replaces the output last."""
import os
import shutil
import subprocess
import tempfile

import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from app.ai.detectors import get_face_detector, get_selfie_segmenter
from app.ai.pipeline import AIPipeline
from app.core import output_check
from app.core.helpers import check_cuda_support, parse_ffmpeg_progress
from app.core.i18n import _
from app.core.process_control import Job, JobCancelled
from app.services import crop_follow_service, ffmpeg_service, render_painter, render_service, subtitle_service
from app.services import keyframe_service as kf
from app.services.audio_service import AudioService
from app.services.render_service import RenderPlan

SPARE_SPACE = 50_000_000  # bytes


class RenderWorker(QThread):
    progress = pyqtSignal(int)
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)  # success, output path or error

    def __init__(self, plan: RenderPlan):
        super().__init__()
        self.plan = plan
        self.input_path, self.output_path = plan.source, plan.output
        base, extension = os.path.splitext(plan.output)
        self.part_path = f"{base}.rendering{extension}"  # an older file with the wanted name stays until this one is whole
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        work_dir = tempfile.mkdtemp(prefix="render_")
        try:
            with self.job.running(self.part_path):
                try:
                    self._process(work_dir)
                except JobCancelled:
                    self.finished_signal.emit(False, _("Cancelled by user."))
                except Exception as error:
                    message = _("Cancelled by user.") if self.job.cancelled else str(error)
                    self._remove_part()
                    self.finished_signal.emit(False, message)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    def _remove_part(self):
        if not self.job.cancelled:  # a cancelled job is cleaned up by Job
            try:
                os.remove(self.part_path)
            except OSError:
                pass

    def _process(self, work_dir):
        plan = self.plan
        info = render_service.probe(plan.source)
        needed = render_service.bitrate_of(plan, info) / 8 * render_service.output_duration(plan, info)
        if shutil.disk_usage(os.path.dirname(os.path.abspath(plan.output))).free < needed + SPARE_SPACE:
            raise RuntimeError(_("Not enough free space on the disk of the output file."))
        if plan.only_cuts:
            self._cut()
        else:
            self._render(work_dir, info)
        self.job.check()
        output_check.report_output(self.part_path, None if plan.only_cuts else render_service.output_duration(plan, info))
        os.replace(self.part_path, plan.output)
        self.job.completed = True
        self.progress.emit(100)
        self.finished_signal.emit(True, plan.output)

    def _cut(self):
        """The steps of the Cut page: every segment is copied out, then they are joined. The parts lie beside the output."""
        plan = self.plan
        self.log_signal.emit(_("Only segments to cut: the picture is not encoded again."))
        folder = tempfile.mkdtemp(prefix=".render_", dir=os.path.dirname(os.path.abspath(plan.output)))
        sound = plan.audio and not (plan.mute or {}).get("mute_all")
        try:
            segments, parts = sorted(plan.segments), []
            for i, (start, end) in enumerate(segments):
                self.job.check()
                path = self.part_path if len(segments) == 1 else os.path.join(
                    folder, f"{i}{os.path.splitext(plan.output)[1]}")
                ffmpeg_service.cut_video(plan.source, path, ffmpeg_service.format_seconds_to_time(start),
                                         ffmpeg_service.format_seconds_to_time(end), end - start,
                                         audio_codec="copy" if sound else None)
                parts.append(path)
                self.progress.emit(90 * (i + 1) // len(segments))
            if len(parts) > 1:
                ffmpeg_service.merge_videos(parts, self.part_path)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def _render(self, work_dir, info):
        plan = self.plan
        self._find_speech(info)
        self._write_files(work_dir, info)
        # Checked here, in the worker thread: the check encodes one test frame
        use_gpu = plan.changes_picture and check_cuda_support()
        self.log_signal.emit(_("Rendering using: {mode}").format(
            mode="GPU (NVIDIA CUDA)" if use_gpu else "CPU (libx264)"))
        error = self._encode(work_dir, info, use_gpu)
        self.job.check()
        if error and use_gpu:
            self.log_signal.emit(_("GPU encoding failed, trying the CPU instead..."))
            error = self._encode(work_dir, info, False)
            self.job.check()
        if error:
            raise RuntimeError(error)

    def _find_speech(self, info):
        """Smart Mute without a list of segments: look for the speech now, as the Audio page does."""
        mute = self.plan.mute or {}
        if not mute.get("smart_mute") or mute.get("segments") or mute.get("mute_all") or not info.audio_duration:
            return
        self.log_signal.emit(_("[INFO] Analyzing the audio track with AI..."))
        service = AudioService()
        sound = service.extract_audio(self.plan.source)
        self.job.check()
        if not sound:
            raise RuntimeError(_("Audio extraction failed or was cancelled."))
        try:
            found = service.find_speech_intervals(
                sound, mute["threshold"], mute["min_duration"], mute["padding"],
                speech_only=mute.get("speech_only", False), include_whispers=mute.get("include_whispers", False))
        finally:
            os.remove(sound)
        self.plan.mute = {**mute, "segments": found}

    def _write_files(self, work_dir, info):
        plan = self.plan
        if plan.watermark is not None:
            plan.watermark.save(os.path.join(work_dir, render_service.WATERMARK_FILE))
        if plan.subtitles is not None:
            subtitle_service.write_ass_file(os.path.join(work_dir, render_service.SUBTITLE_FILE), plan.subtitles.lines,
                                            plan.subtitles.style, subtitle_service.VideoSize(*plan.geometry.output))
        if plan.follows:
            moves = crop_follow_service.commands_text(plan.camera.moves(float(info.fps)),
                                                      crop_follow_service.video_offset(plan.source))
            with open(os.path.join(work_dir, crop_follow_service.COMMANDS_FILE), "w", encoding="ascii") as file:
                file.write(moves)

    def _encode(self, work_dir, info, use_gpu) -> str:
        """Run FFmpeg once; return an error text, or "" when it succeeded."""
        plan = self.plan
        layout = render_service.layout_of(plan)
        cmd = render_service.build_command(plan, info, layout, self.part_path, use_gpu)
        cmd = render_service.move_long_graph(cmd, work_dir)
        # The messages go to a file: nothing has to read them while the frames are written
        log_path = os.path.join(work_dir, "ffmpeg.log")
        with open(log_path, "wb") as log:
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE if layout else subprocess.DEVNULL, cwd=work_dir,
                                       stdout=subprocess.DEVNULL, stderr=log)
        try:
            if layout:
                self._feed(process.stdin, info, layout)
            else:
                self._watch(process, log_path, render_service.output_duration(plan, info))
        finally:
            if layout:
                try:
                    process.stdin.close()
                except OSError:
                    pass
            process.wait()
        if process.returncode == 0:
            return ""
        tail = [line.strip() for line in self._end_of(log_path, 4000).splitlines() if line.strip()][-8:]
        return _("FFmpeg failed with exit code {returncode}").format(returncode=process.returncode) + "\n" + "\n".join(tail)

    def _watch(self, process, log_path, duration):
        while True:
            try:
                process.wait(0.5)
                return
            except subprocess.TimeoutExpired:
                pass
            for line in reversed(self._end_of(log_path, 400).splitlines()):
                percent = parse_ffmpeg_progress(line, duration)
                if percent is not None:
                    self.progress.emit(min(99, percent))
                    break

    @staticmethod
    def _end_of(path, length) -> str:
        with open(path, "rb") as file:
            file.seek(max(0, os.path.getsize(path) - length))
            return file.read().decode("utf-8", "replace").replace("\r", "\n")

    def _feed(self, pipe, info, layout):
        """Write one picture per frame of the video."""
        plan = self.plan
        width, height = layout.size
        canvas = np.zeros((height, width, 4), np.uint8)
        areas = {name: canvas[top:top + size[1], :size[0]] for name, size, top in layout.parts}
        painter = None
        if plan.layers:
            painter = render_painter.LayerPainter(plan.layers, layout, None if plan.follows else plan.geometry)
            for layer in painter.missing():
                self.log_signal.emit(_("Skipped a layer whose picture cannot be read: {path}").format(
                    path=layer.static.get("path", "")))
        frames = self._blurred(info, areas["blur"]) if layout.blur else range(info.frames)
        last = None
        for index, _frame in enumerate(frames):
            self.job.check()
            if painter is not None:
                t = float(index / info.fps)
                signature = kf.signature(plan.layers, t)
                if signature != last:  # an unchanged picture is not drawn again
                    self._draw_layers(painter, areas, layout, t)
                    last = signature
            try:
                pipe.write(memoryview(canvas).cast("B"))
            except OSError:
                return  # FFmpeg stopped early; its message says why
            if index % 5 == 0:
                self.progress.emit(min(99, index * 100 // info.frames))

    @staticmethod
    def _draw_layers(painter, areas, layout, t):
        if layout.layers:
            areas["layers"][:] = render_painter.pixels(painter.render(t))
        if layout.blocks:
            width, height = layout.source
            masks = np.frombuffer(painter.masks(t), np.uint8).reshape(len(layout.blocks), height, width, 4)
            for i, mask in enumerate(masks):
                areas[f"mask{i}"][:] = mask

    def _blurred(self, info, target):
        """Yields once per frame, after its blur was put into `target`."""
        options, (width, height) = self.plan.filters, self.plan.geometry.source
        pipeline = AIPipeline(detector=get_face_detector() if options["face_blur_enabled"] else None,
                              segmenter=get_selfie_segmenter() if options["bg_blur_enabled"] else None)
        pipeline.check_models(options["face_blur_enabled"], options["bg_blur_enabled"])
        decoder = subprocess.Popen(render_service.decode_command(self.plan.source, info.fps), stdout=subprocess.PIPE,
                                   stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        size = width * height * 3
        try:
            while len(data := decoder.stdout.read(size)) == size:
                frame = np.frombuffer(data, np.uint8).reshape(height, width, 3)
                render_painter.blur_cutout(frame, pipeline.process_frame(frame=frame, **options), target)
                yield
        finally:
            decoder.kill()
            decoder.stdout.close()
            decoder.wait()
            for tool in (pipeline.detector, pipeline.segmenter):
                if hasattr(tool, "close"):
                    tool.close()
