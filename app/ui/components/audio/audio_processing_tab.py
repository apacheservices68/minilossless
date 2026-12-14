# Author: Banh Vinh (@apacheservices68)

import os
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFileDialog
from PyQt6.QtCore import pyqtSignal, QUrl

from app.core.constants import UI_LAYOUT
from app.core.i18n import _
from app.services.audio_worker import AudioWorker
from app.services.audio_fix_service import AudioFixWorker
from app.services.volume_service import VolumeWorker
from app.services.loudness_service import LoudnessWorker
from app.ui.components.audio.volume_widget import VolumeWidget
from app.ui.components.audio.audio_fix_widget import AudioFixWidget
from app.ui.components.audio.segment_manager_widget import SegmentManagerWidget
from app.ui.components.video_source_widget import VideoSourceWidget
from app.ui.components.segment_timeline_widget import SegmentTimelineWidget
from app.ui.utils import (
    toggle_play_pause, get_formatted_time_str,
    handle_player_position_changed, handle_player_duration_changed,
    show_close_video_help
)

from app.ui.components.audio.player_segment_widget import PlayerSegmentWidget
from app.ui.components.audio.mute_control_widget import MuteControlWidget


class AudioProcessingTab(QWidget):
    log_message = pyqtSignal(str)
    auto_save_needed = pyqtSignal()
    video_processed = pyqtSignal(str, list)  # source path, output paths
    
    def __init__(self, main_window=None,  parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.setObjectName("AudioProcessingTab")
        self.video_path = None

        # Main layout
        main_layout = QHBoxLayout(self)

        # The left column takes all the spare width so the player is as large as possible
        left_layout = QVBoxLayout()
        main_layout.addLayout(left_layout, 1)

        # 1. Create the VideoSourceWidget
        self.video_source_widget = VideoSourceWidget(self, compact=True, single_line=True)
        if hasattr(self.main_window, 'set_active_video'):
            self.video_source_widget.file_selected.connect(self.main_window.set_active_video)
        left_layout.addWidget(self.video_source_widget)

        self.left_widget = PlayerSegmentWidget()
        left_layout.addWidget(self.left_widget, 1)
        self.segment_timeline = SegmentTimelineWidget()
        self.left_widget.video_player.use_timeline(self.segment_timeline)

        # Right column: segments | mute controls | log console
        right_column = QWidget()
        right_column.setFixedWidth(UI_LAYOUT.RIGHT_COLUMN_WIDTH)
        right_layout = QVBoxLayout(right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(right_column)

        self.segment_manager = SegmentManagerWidget()
        right_layout.addWidget(self.segment_manager)

        self.mute_controls = MuteControlWidget()
        right_layout.addWidget(self.mute_controls)

        # 12062026 Volume sits right under the mute block: both change how loud the existing audio is
        self.volume = VolumeWidget()
        right_layout.addWidget(self.volume)
        self.volume_worker = None
        self.loudness_worker = None

        self.audio_fix = AudioFixWidget()
        right_layout.addWidget(self.audio_fix)
        self.audio_fix_worker = None

        # Slot for the Global Log Console (MainWindow moves it here while this tab is open)
        self.log_slot = QVBoxLayout()
        right_layout.addLayout(self.log_slot, 1)

        self.connect_signals()

    def connect_signals(self):
        video_player = self.left_widget.video_player
        video_player.player.positionChanged.connect(self.on_player_position_changed)
        video_player.player.durationChanged.connect(self.on_player_duration_changed)
        video_player.player.playbackStateChanged.connect(self.on_playback_state_changed)
        
        video_player.slider_timeline.sliderPressed.connect(video_player.on_slider_pressed)
        video_player.slider_timeline.sliderReleased.connect(video_player.on_slider_released)
        video_player.slider_timeline.sliderMoved.connect(self.on_slider_moved)
        
        video_player.btn_play_pause.clicked.connect(self.toggle_play_pause)
        video_player.btn_help_close.clicked.connect(lambda: show_close_video_help(self))
        self.mute_controls.export_button.clicked.connect(self.start_export)
        self.audio_fix.btn_run.clicked.connect(self.start_audio_fix)
        self.volume.btn_run.clicked.connect(self.start_volume)
        self.volume.btn_normalize.clicked.connect(self.start_loudness)
        
        # Connect segment controls
        video_player = self.left_widget.video_player
        video_player.btn_set_start.clicked.connect(self.set_segment_start)
        video_player.btn_set_end.clicked.connect(self.set_segment_end)
        video_player.btn_prev_seg.clicked.connect(self.prev_segment)
        video_player.btn_next_seg.clicked.connect(self.next_segment)

        self.mute_controls.state_changed.connect(self.trigger_auto_save)
        self.segment_manager.state_changed.connect(self.trigger_auto_save)
        self.connect_timeline()

    def connect_timeline(self):
        manager = self.segment_manager
        self.segment_timeline.segment_clicked.connect(manager.table_segments.selectRow)
        self.segment_timeline.segment_resized.connect(self.resize_segment)
        # Only when the user clicks the table; adding/loading segments also selects a row but must not seek
        manager.table_segments.cellClicked.connect(self.seek_to_segment)
        self.segment_timeline.bind_mark_fields(manager.txt_manual_start, manager.txt_manual_end)
        manager.segments_changed.connect(self.refresh_timeline)
        manager.table_segments.itemSelectionChanged.connect(
            lambda: self.segment_timeline.set_selected(manager.selected_segment_index)
        )

    def seek_to_segment(self, row, _column=0):
        start = self.segment_manager.get_all_segments()[row]["start"]
        self.left_widget.video_player.player.setPosition(int(round(start * 1000)))

    def refresh_timeline(self):
        self.segment_timeline.set_segments(self.segment_manager.get_all_segments())
        self.segment_timeline.set_selected(self.segment_manager.selected_segment_index)

    def resize_segment(self, index, start, end):
        """Apply the new Start/End after dragging a block edge on the timeline."""
        old = self.segment_manager.get_all_segments()[index]
        self.segment_manager.resize_segment(index, start, end)
        moved = start if abs(start - old["start"]) >= 0.001 else end
        self.left_widget.video_player.player.setPosition(int(round(moved * 1000)))

    def trigger_auto_save(self):
        self.auto_save_needed.emit()

    def set_segment_start(self):
        video_player = self.left_widget.video_player
        self.segment_manager.set_start_time(video_player.player.position())

    def set_segment_end(self):
        video_player = self.left_widget.video_player
        self.segment_manager.set_end_time(video_player.player.position())
        
    def prev_segment(self):
        start_time, _end = self.segment_manager.select_prev_segment()
        if start_time is not None:
            self.left_widget.video_player.player.setPosition(start_time)
            
    def next_segment(self):
        start_time, _end = self.segment_manager.select_next_segment()
        if start_time is not None:
            self.left_widget.video_player.player.setPosition(start_time)

    def start_export(self):
        worker = getattr(self, "audio_worker", None)
        if worker is not None and worker.isRunning():
            return
        if not self.video_path:
            self.log_message.emit(_("No video file loaded."))
            return

        folder, filename = os.path.split(self.video_path)
        name, ext = os.path.splitext(filename)
        output_path = os.path.join(folder, f"{name}_smart_mute{ext}")

        settings = self.mute_controls.get_settings()
        segments = self.segment_manager.get_all_segments()
        settings["segments"] = segments
        
        self.log_message.emit(_("Starting export with settings: {settings}").format(settings=settings))

        self.audio_worker = AudioWorker(self.video_path, output_path, settings)

        self.audio_worker.log.connect(self.log_message)
        self.audio_worker.progress.connect(self.on_export_progress)
        self.audio_worker.finished.connect(self.on_export_finished)
        self.mute_controls.export_button.setEnabled(False)
        self.mute_controls.export_button.setText("⏳")
        self.audio_worker.start()

    def start_audio_fix(self):
        if self.audio_fix_worker is not None and self.audio_fix_worker.isRunning():
            return
        if not self.video_path:
            self.log_message.emit(_("No video file loaded."))
            return
        if not self.audio_fix.can_run():
            self.log_message.emit(_("Please select an audio file first."))
            return
        worker = AudioFixWorker(self.video_path, self.audio_fix.mode, self.audio_fix.audio_path)
        worker.log_signal.connect(self.log_message)
        worker.progress.connect(lambda percent: self.audio_fix.btn_run.setText(f"{percent}%"))
        worker.finished_signal.connect(self.on_audio_fix_finished)
        self.audio_fix_worker = worker
        self.audio_fix.btn_run.setEnabled(False)
        self.audio_fix.btn_run.setText("⏳")
        worker.start()

    def on_audio_fix_finished(self, success, result):
        worker = self.sender()
        self.audio_fix.btn_run.setEnabled(True)
        self.audio_fix.btn_run.setText("🎞️")
        if not success:
            self.log_message.emit(_("ERROR: Audio fix failed: {error}").format(error=result))
            return
        self.log_message.emit(_("SUCCESS: Video saved to: {path}").format(path=result))
        # 12062026 The signal is emitted from inside run(): let the thread exit first
        worker.wait()
        self.video_processed.emit(worker.video_path, [result])

    def start_volume(self):
        if self.volume_worker is not None and self.volume_worker.isRunning():
            return
        if not self.video_path:
            self.log_message.emit(_("No video file loaded."))
            return
        worker = VolumeWorker(self.video_path, self.volume.db)
        worker.log_signal.connect(self.log_message)
        worker.progress.connect(lambda percent: self.volume.btn_run.setText(f"{percent}%"))
        worker.finished_signal.connect(self.on_volume_finished)
        self.volume_worker = worker
        self.volume.btn_run.setEnabled(False)
        self.volume.btn_run.setText("⏳")
        worker.start()

    def start_loudness(self):
        if self.loudness_worker is not None and self.loudness_worker.isRunning():
            return
        if not self.video_path:
            self.log_message.emit(_("No video file loaded."))
            return
        worker = LoudnessWorker(self.video_path, self.volume.target)
        worker.log_signal.connect(self.log_message)
        worker.progress.connect(lambda percent: self.volume.btn_normalize.setText(f"{percent}%"))
        worker.finished_signal.connect(self.on_loudness_finished)
        self.loudness_worker = worker
        self.volume.btn_normalize.setEnabled(False)
        self.volume.btn_normalize.setText("⏳")
        worker.start()

    def on_loudness_finished(self, success, result):
        worker = self.sender()
        self.volume.btn_normalize.setEnabled(True)
        self.volume.btn_normalize.setText("📏")
        if not success:
            self.log_message.emit(_("ERROR: Loudness normalisation failed: {error}").format(error=result))
            return
        self.log_message.emit(_("SUCCESS: Video saved to: {path}").format(path=result))
        # Same flow as the volume change: the signal makes the app ask about the original and reload
        worker.wait()
        self.video_processed.emit(worker.video_path, [result])

    def on_volume_finished(self, success, result):
        worker = self.sender()
        self.volume.btn_run.setEnabled(True)
        self.volume.btn_run.setText("🔊")
        if not success:
            self.log_message.emit(_("ERROR: Volume change failed: {error}").format(error=result))
            return
        self.log_message.emit(_("SUCCESS: Video saved to: {path}").format(path=result))
        # 12062026 Same flow as the other audio tools: the signal makes the app ask about the original and reload
        worker.wait()
        self.video_processed.emit(worker.video_path, [result])

    def on_export_progress(self, percent):
            self.mute_controls.export_button.setText(f"{percent}%")

    def on_export_finished(self, success, result_message):
        self.log_message.emit(_("Export finished."))
        # Re-enable the button
        self.mute_controls.export_button.setEnabled(True)
        self.mute_controls.export_button.setText("🚀")

        if success:
            self.log_message.emit(_("SUCCESS: Smart mute video saved to: {path}").format(path=result_message))
        else:
            self.log_message.emit(_("ERROR: Smart mute process failed: {error}").format(error=result_message))
        
        self.audio = None

        worker = getattr(self, "audio_worker", None)
        if success and worker is not None:
            # 12052026 The signal is emitted from inside run(): let the thread clean up first
            worker.wait()
            self.video_processed.emit(worker.video_file, [result_message])

    def on_playback_state_changed(self, state):
        video_player = self.left_widget.video_player
        if state == video_player.player.PlaybackState.PlayingState:
            video_player.btn_play_pause.setText("Pause")
        else:
            video_player.btn_play_pause.setText("Play")

    def toggle_play_pause(self):
        video_player = self.left_widget.video_player
        toggle_play_pause(video_player.player, video_player.btn_play_pause)

    def on_player_position_changed(self, position):
        video_player = self.left_widget.video_player
        handle_player_position_changed(video_player.slider_timeline, video_player.is_slider_moving, position, self.update_time_label)

    def on_player_duration_changed(self, duration):
        video_player = self.left_widget.video_player
        handle_player_duration_changed(video_player.slider_timeline, duration, self.update_time_label)

    def update_time_label(self):
        video_player = self.left_widget.video_player
        time_str = get_formatted_time_str(video_player.player.position(), video_player.player.duration())
        video_player.lbl_time.setText(time_str)

    def on_slider_moved(self, position):
        self.left_widget.video_player.player.setPosition(position)

    def set_video_path_only(self, video_path):
        self.video_path = video_path
        if hasattr(self, 'video_source_widget'):
            self.video_source_widget.set_video_path(video_path)

    def load_player(self, video_path):
        self.left_widget.set_video(video_path)
        return self.left_widget.video_player.player

    def reset_ui(self):
        self.video_path = None
        if hasattr(self, 'audio_worker') and self.audio_worker and self.audio_worker.isRunning():
            self.audio_worker.cancel()
            self.audio_worker.wait()
            self.audio_worker = None
        self.mute_controls.export_button.setEnabled(True)
        self.mute_controls.export_button.setText("🚀")
        if self.audio_fix_worker is not None and self.audio_fix_worker.isRunning():
            self.audio_fix_worker.cancel()
            self.audio_fix_worker.wait()
        self.audio_fix_worker = None
        self.audio_fix.btn_run.setEnabled(True)
        self.audio_fix.btn_run.setText("🎞️")
        self.audio_fix.reset_ui()
        if self.volume_worker is not None and self.volume_worker.isRunning():
            self.volume_worker.cancel()
            self.volume_worker.wait()
        self.volume_worker = None
        self.volume.btn_run.setEnabled(True)
        self.volume.btn_run.setText("🔊")
        if self.loudness_worker is not None and self.loudness_worker.isRunning():
            self.loudness_worker.cancel()
            self.loudness_worker.wait()
        self.loudness_worker = None
        self.volume.btn_normalize.setEnabled(True)
        self.volume.btn_normalize.setText("📏")
        self.volume.reset_ui()
        # Reset VideoSourceWidget
        if hasattr(self, 'video_source_widget'):
            self.video_source_widget.set_video_path("")
        self.left_widget.video_player.reset_player()
        self.segment_manager.reset_ui()
        self.segment_timeline.set_keyframes([])
        self.mute_controls.reset_ui()

    def get_state(self):
        state = self.mute_controls.get_settings()
        state["segments"] = self.segment_manager.get_all_segments()
        return state

    def set_state(self, state):
        if not state or not isinstance(state, dict):
            return

        self.mute_controls.set_settings(state)

        segments = state.get("segments", [])
        self.segment_manager.set_all_segments(segments)
