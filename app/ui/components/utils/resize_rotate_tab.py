# Author: Banh Vinh (@apacheservices68)
import os

from PyQt6.QtWidgets import QWidget, QHBoxLayout
from PyQt6.QtCore import pyqtSignal, QUrl

from app.core.control import KeyboardVolumeController
from app.core.helpers import get_media_info, get_display_size
from app.services.util_worker import UtilWorker
from app.services.speed_worker import SpeedWorker
from app.services.stabilize_worker import StabilizeWorker
from app.services.periodic_cut_worker import PeriodicCutWorker
from .timeline_segment_overlay import TimelineSegmentOverlay
from app.ui.utils import get_formatted_time_str, toggle_play_pause, handle_player_position_changed, handle_player_duration_changed

from .left_layout_widget import LeftLayoutWidget
from .right_layout_widget import RightLayoutWidget
from app.core.i18n import _

class ResizeRotateTab(QWidget):
    log_message = pyqtSignal(str)
    video_processed = pyqtSignal(str, list)  # source path, output paths

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.current_video_path = None
        self.worker = None # Placeholder for future backend worker
        self.speed_worker = None
        self.cut_worker = None
        self.stabilize_worker = None
        self.init_ui()
        self.connect_signals()
        # The volume slider is outside the player widget, so the keys are bound at tab level
        self.volume_controller = KeyboardVolumeController(
            self.left_layout.video_player_widget.player, self,
            self.left_layout.player_controls_widget.slider_volume
        )

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        
        self.left_layout = LeftLayoutWidget(self.main_window)
        self.right_layout = RightLayoutWidget()

        main_layout.addWidget(self.left_layout, 1) # Add stretch factor
        main_layout.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot
        
        self.setLayout(main_layout)
        # 13122026 Preview of the periodic cut: the removed parts are dimmed on the timeline
        self.cut_overlay = TimelineSegmentOverlay(self.left_layout.player_controls_widget.slider_timeline)

    def connect_signals(self):
        # Player controls
        player = self.left_layout.video_player_widget.player
        controls = self.left_layout.player_controls_widget
        
        controls.btn_play_pause.clicked.connect(lambda: toggle_play_pause(player, controls.btn_play_pause))
        #Add on 08282026
        player.positionChanged.connect(self.update_time_label)
        player.durationChanged.connect(self.update_time_label)
        controls.slider_timeline.sliderMoved.connect(player.setPosition)
        controls.btn_mute.toggled.connect(player.audioOutput().setMuted)
        controls.slider_volume.valueChanged.connect(lambda vol: player.audioOutput().setVolume(vol / 100.0))

        # Resize/Rotate controls
        self.right_layout.rotate_block.preview_rotate_requested.connect(self.on_preview_rotate)
        self.right_layout.rotate_block.apply_rotate_requested.connect(self.on_apply_rotate) 
        self.right_layout.resize_block.apply_button.clicked.connect(self.on_apply_resize)
        self.right_layout.speed_block.apply_button.clicked.connect(self.on_apply_speed)
        self.right_layout.cut_block.apply_button.clicked.connect(self.on_apply_cut)
        self.right_layout.stabilize_block.apply_button.clicked.connect(self.on_apply_stabilize)
        self.right_layout.cut_block.values_changed.connect(self.update_cut_overlay)
        player.durationChanged.connect(self.update_cut_overlay)

    def on_apply_rotate(self, rotate_option):
        """Start the worker with mode='rotate'"""
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return

        # 1. Pause the player to avoid a file reader conflict with FFmpeg
        self.left_layout.video_player_widget.player.pause()

        folder, filename = os.path.split(self.current_video_path)
        name, ext = os.path.splitext(filename)
        output_path = os.path.join(folder, f"{name}_rotated{ext}")
        player = self.left_layout.video_player_widget.player
        duration_sec = player.duration() / 1000.0

        self.right_layout.rotate_block.apply_button.setEnabled(False)
        self.right_layout.resize_block.apply_button.setEnabled(False)
        self.right_layout.speed_block.set_idle(False)
        self.right_layout.cut_block.set_idle(False)
        self.right_layout.stabilize_block.set_idle(False)
        self.right_layout.lbl_progress_status.setText(_("Processing..."))

        if self.worker is not None:
            self.worker.deleteLater()

        # Create the worker with mode="rotate"
        self.worker = UtilWorker(
            input_path=self.current_video_path,
            output_path=output_path,
            mode="rotate",
            rotate_option=rotate_option,
            duration_sec=duration_sec
        )
        self._start_worker()

    def on_apply_resize(self):
        """Start the worker with mode='resize'"""
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return

        self.left_layout.video_player_widget.player.pause()

        width, height = self.right_layout.resize_block.get_values()
        folder, filename = os.path.split(self.current_video_path)
        name, ext = os.path.splitext(filename)
        output_path = os.path.join(folder, f"{name}_resized.mp4")  # Always output as .mp4 for resized videos
        player = self.left_layout.video_player_widget.player
        duration_sec = player.duration() / 1000.0

        self.right_layout.rotate_block.apply_button.setEnabled(False)
        self.right_layout.resize_block.apply_button.setEnabled(False)
        self.right_layout.speed_block.set_idle(False)
        self.right_layout.cut_block.set_idle(False)
        self.right_layout.stabilize_block.set_idle(False)
        self.right_layout.lbl_progress_status.setText(_("Processing..."))

        if self.worker is not None:
            self.worker.deleteLater()

        # Create the worker with mode="resize"
        self.worker = UtilWorker(
            input_path=self.current_video_path,
            output_path=output_path,
            mode="resize",
            target_size=(width, height),
            duration_sec=duration_sec
        )
        self._start_worker()

    def on_apply_speed(self):
        """Start the speed change job (speed_service / SpeedWorker)."""
        if self.speed_worker is not None and self.speed_worker.isRunning():
            return
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return
        block = self.right_layout.speed_block
        if not block.can_apply():
            return
        self.left_layout.video_player_widget.player.pause()

        self.right_layout.rotate_block.apply_button.setEnabled(False)
        self.right_layout.resize_block.apply_button.setEnabled(False)
        block.set_idle(False)
        self.right_layout.cut_block.set_idle(False)
        self.right_layout.stabilize_block.set_idle(False)
        self.right_layout.lbl_progress_status.setText(_("Processing..."))

        worker = SpeedWorker(self.current_video_path, block.options())
        worker.log_signal.connect(self.log_message.emit)
        worker.progress.connect(self.on_progress)
        worker.finished_signal.connect(self.on_speed_finished)
        self.speed_worker = worker
        worker.start()

    def on_speed_finished(self, success, result_msg):
        worker = self.speed_worker
        self.right_layout.resize_block.apply_button.setEnabled(True)
        self.right_layout.rotate_block.apply_button.setEnabled(True)
        self.right_layout.speed_block.set_idle(True)
        self.right_layout.cut_block.set_idle(True)
        self.right_layout.stabilize_block.set_idle(True)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        if success:
            self.log_message.emit(_("Process finished successfully! Output saved to: {result_msg}").format(result_msg=result_msg))
        else:
            self.log_message.emit(_("Process failed: {result_msg}").format(result_msg=result_msg))
        if worker is not None:
            # The signal is emitted from inside run(): wait for the thread to exit before dropping the reference
            worker.wait()
            source_path = worker.input_path
            worker.deleteLater()
            self.speed_worker = None
            if success:
                self.video_processed.emit(source_path, [result_msg])

    def on_apply_stabilize(self):
        """14122026 Start the stabilization job (stabilize_service / StabilizeWorker)."""
        if self.stabilize_worker is not None and self.stabilize_worker.isRunning():
            return
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return
        block = self.right_layout.stabilize_block
        self.left_layout.video_player_widget.player.pause()

        self.right_layout.rotate_block.apply_button.setEnabled(False)
        self.right_layout.resize_block.apply_button.setEnabled(False)
        self.right_layout.speed_block.set_idle(False)
        self.right_layout.cut_block.set_idle(False)
        block.set_idle(False)
        self.right_layout.lbl_progress_status.setText(_("Processing..."))

        worker = StabilizeWorker(self.current_video_path, block.level, block.zoom)
        worker.log_signal.connect(self.log_message.emit)
        worker.progress.connect(self.on_progress)
        worker.finished_signal.connect(self.on_stabilize_finished)
        self.stabilize_worker = worker
        worker.start()

    def on_stabilize_finished(self, success, result_msg):
        worker = self.stabilize_worker
        self.right_layout.resize_block.apply_button.setEnabled(True)
        self.right_layout.rotate_block.apply_button.setEnabled(True)
        self.right_layout.speed_block.set_idle(True)
        self.right_layout.cut_block.set_idle(True)
        self.right_layout.stabilize_block.set_idle(True)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        if success:
            self.log_message.emit(_("Process finished successfully! Output saved to: {result_msg}").format(result_msg=result_msg))
        else:
            self.log_message.emit(_("Process failed: {result_msg}").format(result_msg=result_msg))
        if worker is not None:
            # The signal is emitted from inside run(): wait for the thread to exit before dropping the reference
            worker.wait()
            source_path = worker.input_path
            worker.deleteLater()
            self.stabilize_worker = None
            if success:
                self.video_processed.emit(source_path, [result_msg])

    def update_cut_overlay(self, *args):
        player = self.left_layout.video_player_widget.player
        duration_ms = player.duration()
        block = self.right_layout.cut_block
        block.set_duration(duration_ms / 1000.0)
        self.cut_overlay.set_data(duration_ms, block.ranges())

    def on_apply_cut(self):
        """Start the periodic cut job (periodic_cut_service / PeriodicCutWorker)."""
        if self.cut_worker is not None and self.cut_worker.isRunning():
            return
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return
        block = self.right_layout.cut_block
        error = block.error()
        if error:
            self.log_message.emit(error)
            return
        self.left_layout.video_player_widget.player.pause()

        self.right_layout.rotate_block.apply_button.setEnabled(False)
        self.right_layout.resize_block.apply_button.setEnabled(False)
        self.right_layout.speed_block.set_idle(False)
        block.set_idle(False)
        self.right_layout.stabilize_block.set_idle(False)
        self.right_layout.lbl_progress_status.setText(_("Processing..."))

        worker = PeriodicCutWorker(self.current_video_path, block.keep(), block.period())
        worker.log_signal.connect(self.log_message.emit)
        worker.progress.connect(self.on_progress)
        worker.finished_signal.connect(self.on_cut_finished)
        self.cut_worker = worker
        worker.start()

    def on_cut_finished(self, success, result_msg):
        worker = self.cut_worker
        self.right_layout.resize_block.apply_button.setEnabled(True)
        self.right_layout.rotate_block.apply_button.setEnabled(True)
        self.right_layout.speed_block.set_idle(True)
        self.right_layout.cut_block.set_idle(True)
        self.right_layout.stabilize_block.set_idle(True)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        if success:
            self.log_message.emit(_("Process finished successfully! Output saved to: {result_msg}").format(result_msg=result_msg))
        else:
            self.log_message.emit(_("Process failed: {result_msg}").format(result_msg=result_msg))
        if worker is not None:
            worker.wait()
            source_path = worker.input_path
            worker.deleteLater()
            self.cut_worker = None
            if success:
                self.video_processed.emit(source_path, [result_msg])

    def _start_worker(self):
        """Shared method that runs the worker thread and connects its signals"""
        self.worker.log_signal.connect(self.log_message.emit)
        self.worker.progress.connect(self.on_progress)  # Connect to the progress bar if present
        self.worker.finished_signal.connect(self.on_worker_finished)
        self.worker.start()

    def on_progress(self, percent):
            # Show the percentage on the button or in the log
            self.right_layout.lbl_progress_status.setText(_("Processing... {percent}%").format(percent=percent))

    def on_worker_finished(self, success, result_msg):
        self.right_layout.resize_block.apply_button.setEnabled(True)
        self.right_layout.rotate_block.apply_button.setEnabled(True)
        self.right_layout.speed_block.set_idle(True)
        self.right_layout.cut_block.set_idle(True)
        self.right_layout.stabilize_block.set_idle(True)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        if success:
            self.log_message.emit(_("Process finished successfully! Output saved to: {result_msg}").format(result_msg=result_msg))
        else:
            self.log_message.emit(_("Process failed: {result_msg}").format(result_msg=result_msg))
        # Memory safety: schedule proper Qt C++ cleanup of the QThread
        if self.worker:
            # The signal is emitted from inside run(): wait for the thread to exit before dropping the reference
            self.worker.wait()
            source_path = self.worker.input_path
            self.worker.deleteLater()
            self.worker = None
            if success:
                self.video_processed.emit(source_path, [result_msg])


    def load_player(self, file_path):
        self.left_layout.video_player_widget.load_video(file_path)
        return self.left_layout.video_player_widget.player

    def set_video_path(self, file_path):
        self.current_video_path = file_path
        if hasattr(self.left_layout, 'video_source_widget'):
            self.left_layout.video_source_widget.set_video_path(file_path)
        
        self.log_message.emit(_("Resize/Rotate tab received video: {file_path}").format(file_path=file_path))
        try:
            info = get_media_info(file_path)
            video_stream = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
            if video_stream:
                width, height = get_display_size(video_stream)
                self.right_layout.resize_block.set_original_dimensions(width, height)
        except Exception as e:
            self.log_message.emit(_("Error getting media info: {error}").format(error=e))

    def on_preview_rotate(self, option):
        self.left_layout.video_player_widget.apply_rotation_and_flip(option)

    def update_time_label(self):
        player = self.left_layout.video_player_widget.player
        controls = self.left_layout.player_controls_widget

        # 1. Update the range and position of the timeline slider
        if player.duration() > 0:
            controls.slider_timeline.blockSignals(True)
            controls.slider_timeline.setRange(0, player.duration())
            controls.slider_timeline.setValue(player.position())
            controls.slider_timeline.blockSignals(False)

        # 2. Update the time label (00:00:00 / 00:01:30)
        time_str = get_formatted_time_str(player.position(), player.duration())
        controls.lbl_time.setText(time_str)

    def terminate(self):
        """
        Clean up resources, especially the running worker thread.
        """
        self.log_message.emit(_("Terminating Resize/Rotate Tab..."))
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait()
        if self.speed_worker and self.speed_worker.isRunning():
            self.speed_worker.cancel()
            self.speed_worker.wait()
        if self.cut_worker and self.cut_worker.isRunning():
            self.cut_worker.cancel()
            self.cut_worker.wait()
        if self.stabilize_worker and self.stabilize_worker.isRunning():
            self.stabilize_worker.cancel()
            self.stabilize_worker.wait()
        self.left_layout.video_player_widget.terminate()

    def cancel(self):
        """
        Cancels any ongoing operation.
        """
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.log_message.emit(_("Resize/Rotate operation cancelled."))
        if self.speed_worker and self.speed_worker.isRunning():
            self.speed_worker.cancel()
        if self.cut_worker and self.cut_worker.isRunning():
            self.cut_worker.cancel()
        if self.stabilize_worker and self.stabilize_worker.isRunning():
            self.stabilize_worker.cancel()

    def reset_ui(self):
        """
        Resets the entire tab to its initial state.
        """
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait()
            self.worker = None
        if self.speed_worker and self.speed_worker.isRunning():
            self.speed_worker.cancel()
            self.speed_worker.wait()
            self.speed_worker = None
        if self.cut_worker and self.cut_worker.isRunning():
            self.cut_worker.cancel()
            self.cut_worker.wait()
            self.cut_worker = None
        if self.stabilize_worker and self.stabilize_worker.isRunning():
            self.stabilize_worker.cancel()
            self.stabilize_worker.wait()
            self.stabilize_worker = None

        self.current_video_path = None
        self.left_layout.reset_ui()
        self.right_layout.reset_ui()
