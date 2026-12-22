# Author: Banh Vinh (@apacheservices68)

import sys
import os
import json
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QPushButton, QLabel, QLineEdit, QComboBox, QFileDialog,
    QTextEdit, QMessageBox, QGroupBox, QFormLayout, QSlider,
    QTableWidget, QTableWidgetItem, QAbstractItemView, QCheckBox, QDialog, QHeaderView,
    QProgressDialog, QMenu, QDoubleSpinBox, QGridLayout
)
from PyQt6.QtCore import Qt, QUrl, QSizeF, QTimer, QObject, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget, QGraphicsVideoItem

import app.services.ffmpeg_service as ffmpeg_service
from app.services.smartcut_service_v2 import SmartCutWorkerV2
import app.services.snapshot_service as snapshot_service
# Added on 08132026: Import modules for image watermark feature
import app.services.img_watermark_service as img_watermark_service
# Added on 08132026: Import modules for image watermark feature
from app.core.watermark_constants import WATERMARK_POSITIONS
# Added on 08132026: Import modules for image watermark feature
from app.services.text_watermark_service import WatermarkWorker
from app.services.watermark_service import UniversalWatermarkWorker
from app.ui.components.preview_dialog import prepare_preview
from app.ui.components.lazy_player import LazyPlayers
from app.ui.components.img_watermark_widget import ImgWatermarkWidget

import app.services.track_metadata_service as track_service
# from app.services.export_worker import ExportWorker
from app.services.smartcut_service import SmartCutWorker
from app.ui.advance_watermark_tab import AdvanceWatermarkTab
from app.ui.components.audio.audio_processing_tab import AudioProcessingTab
from app.ui.components.crop.crop_video_tab import CropVideoTab
from app.ui.components.utils.resize_rotate_tab import ResizeRotateTab
from app.ui.components.subtitle.subtitle_tab import SubtitleTab
from app.ui.components.keyframe.keyframe_tab import KeyframeTab
from app.ui.utils import (
    toggle_play_pause, get_formatted_time_str,
    handle_player_position_changed, handle_player_duration_changed,
    show_close_video_help, show_first_frame
)
from app.ui.tracks_dialog import TracksDialog
from app.ui.components.video_source_widget import VideoSourceWidget
from app.ui.components.video_player_widget import VideoPlayerWidget
from app.ui.components.track_control_widget import TrackControlWidget
from app.ui.components.snapshot_widget import SnapshotWidget
from app.ui.components.segments_widget import SegmentsWidget
from app.ui.components.segment_timeline_widget import SegmentTimelineWidget
from app.services.keyframe_worker import KeyframeLoader
from app.ui.components.icon_button import IconButton, action_row, icon_label
from app.ui.components.delete_original_dialog import DeleteOriginalDialog
from app.core import user_cache
from app.core import i18n, restart
from app.core.i18n import _
from app.services import original_file_service
from app.services.merge_service import MergeWorker
from app.services.silence_worker import SilenceWorker
from app.ui.components.merge_dialog import MergeListDialog

from app.core.constants import UI_LAYOUT
from app.core import output_check
from app.core.config_manager import save_project_state
from app.core.config_manager import load_project_state
from app.core.config_manager import reset_workspace


class BasicCutTab(QWidget):
    video_processed = pyqtSignal(str, list)  # source path ("" if none), output paths
    videos_merged = pyqtSignal(list, str)  # source paths, merged output path

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.segments = []
        self.smart_worker = None
        self.watermark_worker = None
        self.merge_worker = None
        self.silence_worker = None
        # self.export_worker = None
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout(self)

        # The left column takes all the spare width so the player is as large as possible
        left_layout = QVBoxLayout()
        main_layout.addLayout(left_layout, 1)

        # The top row has 3 blocks: video source | frame capture | tracks
        top_layout = QHBoxLayout()
        left_layout.addLayout(top_layout)

        self.video_source_widget = VideoSourceWidget(self, compact=True)
        self.video_source_widget.file_selected.connect(self.main_window.set_active_video)
        top_layout.addWidget(self.video_source_widget, 1)

        self.snapshot_widget = SnapshotWidget(self)
        top_layout.addWidget(self.snapshot_widget, 1)

        self.track_control_widget = TrackControlWidget(self)
        top_layout.addWidget(self.track_control_widget)

        self.video_player_widget = VideoPlayerWidget(self, compact=True)
        left_layout.addWidget(self.video_player_widget, 1)
        self.segment_timeline = SegmentTimelineWidget()
        self.video_player_widget.use_timeline(self.segment_timeline)
        self.keyframe_loader = KeyframeLoader(self)
        self.keyframe_loader.loaded.connect(self.segment_timeline.set_keyframes)

        right_column = QWidget()
        right_column.setFixedWidth(UI_LAYOUT.RIGHT_COLUMN_WIDTH)
        right_layout = QVBoxLayout(right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(right_column)

        self.segments_widget = SegmentsWidget(self)
        right_layout.addWidget(self.segments_widget)

        adv_tools_group = QGroupBox(_("Advanced Tools"))
        adv_tools_layout = QHBoxLayout()

        watermark_sub = QGroupBox(_("Watermark (Re-encode)"))
        watermark_sub_layout = QFormLayout()
        self.txt_watermark = QLineEdit("Mini LosslessCut")
        self.cb_position = QComboBox()
        # Added on 08132026: Clear default items
        self.cb_position.clear()
        # Added on 08132026: Load positions from constants
        for name, value in WATERMARK_POSITIONS.items():
            # Added on 08132026: Add item to combobox
            self.cb_position.addItem(_(value["label"]), userData=name)
        self.btn_watermark = IconButton("💧", _("Watermark Video"))
        self.btn_watermark.clicked.connect(self.watermark_video_action)
        watermark_sub_layout.addRow(_("Text:"), self.txt_watermark)
        watermark_sub_layout.addRow(_("Pos:"), self.cb_position)

        # Added on 08132026: Initialize and add the image watermark widget
        self.img_watermark_widget = ImgWatermarkWidget(self)
        # Added on 08132026: Add to the layout
        watermark_sub_layout.addRow(self.img_watermark_widget)

        watermark_sub_layout.addRow(action_row(self.btn_watermark))
        watermark_sub.setLayout(watermark_sub_layout)
        adv_tools_layout.addWidget(watermark_sub, 1)

        merge_sub = QGroupBox(_("Merge"))
        merge_sub_layout = QVBoxLayout()
        self.btn_merge = IconButton("🔗", _("Merge Videos... (No Re-encode, same format)"))
        self.btn_merge.clicked.connect(self.merge_videos_action)
        merge_sub_layout.addLayout(action_row(self.btn_merge))
        merge_sub.setLayout(merge_sub_layout)

        # 14122026 Silence removal sits under Merge: that column has spare height, so the log keeps its size
        silence_sub = QGroupBox(_("Remove Silence"))
        silence_layout = QGridLayout()
        self.spin_min_silence = QDoubleSpinBox()
        self.spin_min_silence.setRange(0.2, 10.0)
        self.spin_min_silence.setSingleStep(0.1)
        self.spin_min_silence.setValue(0.6)
        self.spin_min_silence.setSuffix(" s")
        self.spin_silence_margin = QDoubleSpinBox()
        self.spin_silence_margin.setRange(0.0, 1.0)
        self.spin_silence_margin.setSingleStep(0.05)
        self.spin_silence_margin.setValue(0.15)
        self.spin_silence_margin.setSuffix(" s")
        # 14122026 One row for both numbers and one for the button keeps the group short
        silence_layout.addWidget(icon_label("⏱️", _("Cut silences longer than"), self.spin_min_silence), 0, 0)
        silence_layout.addWidget(self.spin_min_silence, 0, 1)
        silence_layout.addWidget(icon_label("↔️", _("Keep this much before and after speech"), self.spin_silence_margin), 0, 2)
        silence_layout.addWidget(self.spin_silence_margin, 0, 3)
        self.btn_silence = IconButton("🔇", _("Find speech and make segments (replaces the segment list)"))
        self.btn_silence.clicked.connect(self.remove_silence_action)
        silence_layout.addLayout(action_row(self.btn_silence), 1, 0, 1, 4)
        silence_sub.setLayout(silence_layout)

        merge_column = QVBoxLayout()
        merge_column.addWidget(merge_sub)
        merge_column.addWidget(silence_sub)
        merge_column.addStretch()
        adv_tools_layout.addLayout(merge_column)

        adv_tools_group.setLayout(adv_tools_layout)
        right_layout.addWidget(adv_tools_group)

        # Slot for the Global Log Console (MainWindow moves it here while this tab is open)
        self.log_slot = QVBoxLayout()
        right_layout.addLayout(self.log_slot, 1)

        self.connect_signals()

    def connect_signals(self):
        self.video_player_widget.player.positionChanged.connect(self.on_player_position_changed)
        self.video_player_widget.player.durationChanged.connect(self.on_player_duration_changed)
        self.video_player_widget.slider_timeline.sliderPressed.connect(self.video_player_widget.on_slider_pressed)
        self.video_player_widget.slider_timeline.sliderReleased.connect(self.video_player_widget.on_slider_released)
        self.video_player_widget.slider_timeline.sliderMoved.connect(self.on_slider_moved)
        self.video_player_widget.btn_play_pause.clicked.connect(self.toggle_play_pause)
        self.video_player_widget.btn_set_start.clicked.connect(self.set_start_to_current)
        self.video_player_widget.btn_set_end.clicked.connect(self.set_end_to_current)
        self.video_player_widget.btn_prev_seg.clicked.connect(self.jump_to_prev_segment)
        self.video_player_widget.btn_next_seg.clicked.connect(self.jump_to_next_segment)
        self.video_player_widget.btn_help_close.clicked.connect(lambda: show_close_video_help(self))
        
        self.track_control_widget.btn_tracks_status.clicked.connect(self.show_tracks_dialog)
        self.track_control_widget.btn_toggle_audio.clicked.connect(self.toggle_discard_audio)
        
        self.snapshot_widget.btn_snapshot.clicked.connect(self.take_snapshot_action)
        
        self.segments_widget.table_segments.itemSelectionChanged.connect(self.on_segment_selection_changed)
        self.segment_timeline.segment_clicked.connect(self.segments_widget.table_segments.selectRow)
        self.segment_timeline.segment_resized.connect(self.resize_segment)
        self.segment_timeline.bind_mark_fields(
            self.segments_widget.txt_manual_start, self.segments_widget.txt_manual_end
        )
        self.segments_widget.btn_export.clicked.connect(self.export_segments_action)
        self.segments_widget.cb_export_mode.currentIndexChanged.connect(self.on_export_mode_changed)
        self.segments_widget.chk_cleanup.setEnabled(False) #initially disabled

    def log(self, message: str):
        self.main_window.log(message)

    def open_video(self):
        file_path, _filter = QFileDialog.getOpenFileName(
            self, _("Select Video File"), "", _("Video Files (*.mp4 *.mkv *.avi *.mov *.flv);;All Files (*)")
        )
        if file_path:
            self.main_window.set_active_video(file_path)

    def set_video_path_only(self, file_path):
        # self.lbl_video_path.setText(f"Selected: {os.path.basename(file_path)}\nFull Path: {file_path}")
        self.video_source_widget.set_video_path(file_path)
        self.segments = []
        self.update_segments_table_without_save()
        self.clear_keyframes()
        self.keyframe_loader.load(file_path)

    def load_player(self, file_path):
        """12072026 Called when this tab is open (see LazyPlayers)."""
        self.video_player_widget.player.setSource(QUrl.fromLocalFile(file_path))
        show_first_frame(self.video_player_widget.player)
        return self.video_player_widget.player

    def clear_keyframes(self):
        self.keyframe_loader.stop()
        self.segment_timeline.set_keyframes([])

    def reset_tab(self):
        # self.lbl_video_path.setText("No video selected. Click 'Open Video' to select one.")
        self.video_source_widget.set_video_path("")
        self.video_player_widget.player.setSource(QUrl())
        self.video_player_widget.slider_timeline.setRange(0, 0)
        self.video_player_widget.slider_timeline.setValue(0)
        self.video_player_widget.lbl_time.setText("00:00:00.000 / 00:00:00.000")
        self.video_player_widget.btn_play_pause.setText("Play")
        self.segments = []
        self.update_segments_table_without_save()
        self.segments_widget.txt_manual_start.clear()
        self.segments_widget.txt_manual_end.clear()
        self.track_control_widget.tracks = []
        self.update_tracks_button()
        self.clear_keyframes()

    def toggle_play_pause(self):
        toggle_play_pause(self.video_player_widget.player, self.video_player_widget.btn_play_pause)

    def on_player_position_changed(self, position):
        handle_player_position_changed(self.video_player_widget.slider_timeline, self.video_player_widget.is_slider_moving, position, self.update_time_label)

    def on_player_duration_changed(self, duration):
        handle_player_duration_changed(self.video_player_widget.slider_timeline, duration, self.update_time_label)

    def update_time_label(self):
        time_str = get_formatted_time_str(self.video_player_widget.player.position(), self.video_player_widget.player.duration())
        self.video_player_widget.lbl_time.setText(time_str)

    def on_slider_moved(self, position):
        self.video_player_widget.player.setPosition(position)
        
    def toggle_mute(self, muted):
        self.video_player_widget.audio_output.setMuted(muted)
        self.video_player_widget.btn_mute.setText("🔇" if muted else "🔈")

    def set_volume(self, volume):
        self.video_player_widget.audio_output.setVolume(volume / 100)

    def set_start_to_current(self):
        pos_sec = self.video_player_widget.player.position() / 1000.0
        time_str = ffmpeg_service.format_seconds_to_time(pos_sec)
        self.segments_widget.txt_manual_start.setText(time_str)

    def set_end_to_current(self):
        pos_sec = self.video_player_widget.player.position() / 1000.0
        time_str = ffmpeg_service.format_seconds_to_time(pos_sec)
        self.segments_widget.txt_manual_end.setText(time_str)

    def update_segments_table_without_save(self):
        self.segment_timeline.set_segments(self.segments)
        self.segments_widget.table_segments.setRowCount(0)
        for i, seg in enumerate(self.segments):
            self.segments_widget.table_segments.insertRow(i)
            duration = seg["end"] - seg["start"]
            
            start_str = ffmpeg_service.format_seconds_to_time(seg["start"])
            end_str = ffmpeg_service.format_seconds_to_time(seg["end"])
            dur_str = ffmpeg_service.format_seconds_to_time(duration)
            
            self.segments_widget.table_segments.setItem(i, 0, QTableWidgetItem(_("Segment {number}").format(number=i+1)))
            self.segments_widget.table_segments.setItem(i, 1, QTableWidgetItem(start_str))
            self.segments_widget.table_segments.setItem(i, 2, QTableWidgetItem(end_str))
            self.segments_widget.table_segments.setItem(i, 3, QTableWidgetItem(dur_str))

    def update_segments_table(self):
        self.update_segments_table_without_save()
        if hasattr(self.main_window, "save_project_state"):
            self.main_window.save_project_state()

    def on_segment_selection_changed(self):
        selected_ranges = self.segments_widget.table_segments.selectedRanges()
        self.segment_timeline.set_selected(selected_ranges[0].topRow() if selected_ranges else -1)
        if not selected_ranges:
            self.segments_widget.selected_segment_index = -1
            return
        
        self.segments_widget.selected_segment_index = selected_ranges[0].topRow()
        if 0 <= self.segments_widget.selected_segment_index < len(self.segments):
            seg = self.segments[self.segments_widget.selected_segment_index]
            self.segments_widget.txt_manual_start.setText(ffmpeg_service.format_seconds_to_time(seg['start']))
            self.segments_widget.txt_manual_end.setText(ffmpeg_service.format_seconds_to_time(seg['end']))
            self.video_player_widget.player.setPosition(int(seg['start'] * 1000))

    def add_segment_action(self):
        start_str = self.segments_widget.txt_manual_start.text().strip()
        end_str = self.segments_widget.txt_manual_end.text().strip()
        
        if not start_str or not end_str:
            QMessageBox.warning(self, _("Warning"), _("Please specify both Start and End times."))
            return
            
        start_sec = ffmpeg_service.parse_time_to_seconds(start_str)
        end_sec = ffmpeg_service.parse_time_to_seconds(end_str)
        
        if start_sec >= end_sec:
            QMessageBox.warning(self, _("Warning"), _("Start time must be less than End time."))
            return

        self.segments.append({'start': start_sec, 'end': end_sec})
        self.segments.sort(key=lambda s: s['start'])
        self.update_segments_table()
        self.log(_("Added segment: {start_str} - {end_str}").format(start_str=start_str, end_str=end_str))

    def update_segment_action(self):
        if self.segments_widget.selected_segment_index < 0:
            QMessageBox.warning(self, _("Warning"), _("Please select a segment from the table first."))
            return
            
        start_str = self.segments_widget.txt_manual_start.text().strip()
        end_str = self.segments_widget.txt_manual_end.text().strip()
        
        if not start_str or not end_str:
            QMessageBox.warning(self, _("Warning"), _("Please specify both Start and End times."))
            return
            
        start_sec = ffmpeg_service.parse_time_to_seconds(start_str)
        end_sec = ffmpeg_service.parse_time_to_seconds(end_str)
        
        if start_sec >= end_sec:
            QMessageBox.warning(self, _("Warning"), _("Start time must be less than End time."))
            return
            
        self.segments[self.segments_widget.selected_segment_index] = {'start': start_sec, 'end': end_sec}
        self.segments.sort(key=lambda s: s['start'])
        self.update_segments_table()
        self.log(_("Updated segment to: {start_str} - {end_str}").format(start_str=start_str, end_str=end_str))

    def resize_segment(self, index, start, end):
        """Apply the new Start/End after dragging a block edge on the timeline."""
        if not 0 <= index < len(self.segments):
            return
        old = self.segments[index]
        segment = dict(old, start=start, end=end)
        self.segments[index] = segment
        self.segments.sort(key=lambda s: s['start'])
        self.update_segments_table()
        row = next(i for i, s in enumerate(self.segments) if s is segment)
        self.segments_widget.table_segments.selectRow(row)
        # Selecting the row seeks to start; restore the edge that was just dragged
        moved = start if start != old['start'] else end
        self.video_player_widget.player.setPosition(int(round(moved * 1000)))
        self.log(_("Resized segment: {time} - {time2}").format(time=ffmpeg_service.format_seconds_to_time(start), time2=ffmpeg_service.format_seconds_to_time(end)))

    def delete_segment_action(self):
        if self.segments_widget.selected_segment_index < 0:
            QMessageBox.warning(self, _("Warning"), _("Please select a segment from the table first."))
            return
            
        deleted = self.segments.pop(self.segments_widget.selected_segment_index)
        self.update_segments_table()
        # If kept, the deleted range would reappear on the timeline as a pending mark
        self.segments_widget.txt_manual_start.clear()
        self.segments_widget.txt_manual_end.clear()
        self.log(_("Deleted segment: {time} - {time2}").format(time=ffmpeg_service.format_seconds_to_time(deleted['start']), time2=ffmpeg_service.format_seconds_to_time(deleted['end'])))

    def jump_to_prev_segment(self):
        if not self.segments:
            return
        
        current_pos_sec = self.video_player_widget.player.position() / 1000.0
        target_seg = None
        for seg in reversed(self.segments):
            if seg['start'] < current_pos_sec - 0.5:
                target_seg = seg
                break
        
        if target_seg is None:
            target_seg = self.segments[-1]
            
        self.video_player_widget.player.setPosition(int(target_seg['start'] * 1000))
        self.log(_("Jumped to segment start: {time}").format(time=ffmpeg_service.format_seconds_to_time(target_seg['start'])))

    def jump_to_next_segment(self):
        if not self.segments:
            return
            
        current_pos_sec = self.video_player_widget.player.position() / 1000.0
        target_seg = None
        for seg in self.segments:
            if seg['start'] > current_pos_sec + 0.5:
                target_seg = seg
                break
                
        if target_seg is None:
            target_seg = self.segments[0]
            
        self.video_player_widget.player.setPosition(int(target_seg['start'] * 1000))
        self.log(_("Jumped to segment start: {time}").format(time=ffmpeg_service.format_seconds_to_time(target_seg['start'])))

    def on_export_mode_changed(self, index):
        mode = self.segments_widget.cb_export_mode.currentData()
        self.segments_widget.chk_cleanup.setEnabled(mode == "merge")

    def export_segments_action(self):
        if not self.main_window.selected_video_path:
            QMessageBox.warning(self, _("Warning"), _("Please select an input video first!"))
            return

        if not self.segments:
            QMessageBox.warning(self, _("Warning"), _("No segments defined to export."))
            return

        """ dest_dir = QFileDialog.getExistingDirectory(
            self, "Select Directory to Save Exported Files", os.path.dirname(self.main_window.selected_video_path)
        ) """
        

        folder, filename = os.path.split(self.main_window.selected_video_path)
        # name, ext = os.path.splitext(filename)
        dest_dir = os.path.join(folder)
        if not dest_dir:
            return

        tracks = self.track_control_widget.tracks
        if tracks and not any(t.get("enabled", True) for t in tracks):
            QMessageBox.warning(self, _("Warning"), _("All tracks are disabled. Enable at least one track."))
            return
        if not tracks and self.track_control_widget.is_audio_discarded:
            QMessageBox.warning(self, _("Warning"), _("Tracks could not be loaded, so audio cannot be discarded. Please reopen the video."))
            return

        options = {
            "export_mode": self.segments_widget.cb_export_mode.currentData(),
            "do_cleanup": self.segments_widget.chk_cleanup.isChecked(),
            "is_smart_cut": self.segments_widget.smart_cut_checkbox.isChecked(),
            "tracks": self.track_control_widget.tracks,
            "is_audio_discarded": self.track_control_widget.is_audio_discarded
        }

        export_mode = options.get("export_mode", "separate")

        if options.get("is_smart_cut", False):
            if self.smart_worker is not None and self.smart_worker.isRunning():
                return
            self.log(_("Initializing background Smartcut worker..."))
            self.smart_worker = SmartCutWorkerV2(
                self.main_window.selected_video_path,
                dest_dir,
                self.segments,
                options,
                self
            )
            
            self.smart_worker.log_signal.connect(self.log)
            self.smart_worker.finished_signal.connect(self.on_smartcut_finished)
            self.smart_worker.error_signal.connect(lambda err: QMessageBox.critical(self, _("Export Error"), err))
            self.smart_worker.segment_started.connect(self.on_smartcut_segment)
            self.smart_worker.finished.connect(self.restore_job_buttons)
            self.set_busy(self.segments_widget.btn_export, True, "⚡")
            self.smart_worker.start()
            return

        source_path = self.main_window.selected_video_path
        merged_path = ""
        try:
            self.log(_("Starting export in '{export_mode}' mode...").format(export_mode=export_mode))

            if export_mode == "separate":
                for i, segment in enumerate(self.segments):
                    start_time = ffmpeg_service.format_seconds_to_time(segment["start"])
                    end_time = ffmpeg_service.format_seconds_to_time(segment["end"])
                    duration = segment["end"] - segment["start"]
                    base_name, ext = os.path.splitext(os.path.basename(self.main_window.selected_video_path))
                    output_filename = f"{base_name}_{i+1}_{start_time.replace(':', '-')}_{end_time.replace(':', '-')}{ext}"
                    output_path = os.path.join(dest_dir, output_filename)
                    
                    self.log(_("Exporting segment {number}/{count} to {output_path}...").format(number=i+1, count=len(self.segments), output_path=output_path))
                    ffmpeg_service.cut_video(
                        self.main_window.selected_video_path, 
                        output_path, 
                        start_time, 
                        end_time, 
                        duration,
                        is_smart_cut=options.get("is_smart_cut", False),
                        tracks=options.get("tracks"),
                        progress_callback=lambda status, progress: self.log(_("[Cut] {status} at {progress}%").format(status=status, progress=progress))
                    )
                final_message = _("Successfully exported {count} separate files.").format(count=len(self.segments))
                self.log(final_message)

            elif export_mode == "merge":
                temp_files = []
                base_name, ext = os.path.splitext(os.path.basename(self.main_window.selected_video_path))
                
                for i, segment in enumerate(self.segments):
                    start_time = ffmpeg_service.format_seconds_to_time(segment["start"])
                    end_time = ffmpeg_service.format_seconds_to_time(segment["end"])
                    duration = segment["end"] - segment["start"]
                    temp_filename = os.path.join(dest_dir, f"temp_{base_name}_{i}{ext}")
                    temp_files.append(temp_filename)
                    
                    self.log(_("Cutting segment {number}/{count} for merge...").format(number=i+1, count=len(self.segments)))
                    ffmpeg_service.cut_video(
                        self.main_window.selected_video_path, 
                        temp_filename, 
                        start_time, 
                        end_time, 
                        duration,
                        is_smart_cut=options.get("is_smart_cut", False),
                        tracks=options.get("tracks"),
                        progress_callback=lambda status, progress: self.log(_("[Cut] {status} at {progress}%").format(status=status, progress=progress))
                    )

                output_filename = f"{base_name}_merged{ext}"
                output_path = os.path.join(dest_dir, output_filename)
                self.log(_("Merging {count} segments into {output_path}...").format(count=len(temp_files), output_path=output_path))
                ffmpeg_service.merge_videos(temp_files, output_path, tracks=options.get("tracks"))

                if options.get("do_cleanup", False):
                    self.log(_("Cleaning up temporary files..."))
                    for f in temp_files:
                        try:
                            os.remove(f)
                        except OSError as e:
                            self.log(_("Could not remove temp file {f}: {error}").format(f=f, error=e))
                
                merged_path = output_path
                final_message = _("Successfully merged segments into {output_filename}.").format(output_filename=output_filename)
                self.log(final_message)

        except Exception as e:
            error_message = _("An error occurred during export: {error}").format(error=str(e))
            self.log(error_message)
            QMessageBox.critical(self, _("Export Error"), error_message)
            return

        # 12052026 Only a merged export replaces the current video; separate cuts leave it open
        if merged_path:
            self.video_processed.emit(source_path, [merged_path])

    @staticmethod
    def set_busy(button, busy, icon):
        button.setEnabled(not busy)
        button.setText("⏳" if busy else icon)

    def restore_job_buttons(self):
        for button, worker, icon in ((self.segments_widget.btn_export, self.smart_worker, "⚡"),
                                     (self.btn_watermark, self.watermark_worker, "💧"),
                                     (self.btn_merge, self.merge_worker, "🔗"),
                                     (self.btn_silence, self.silence_worker, "🔇")):
            if worker is None or not worker.isRunning():
                self.set_busy(button, False, icon)

    def on_smartcut_segment(self, number, total):
        if not self.segments_widget.btn_export.isEnabled():
            self.segments_widget.btn_export.setText(f"⏳{number}/{total}")

    def cancel_jobs(self):
        """Stop the Smart Cut and watermark jobs of this tab."""
        for worker in (self.smart_worker, self.watermark_worker, self.merge_worker, self.silence_worker):
            if worker is not None and worker.isRunning():
                worker.cancel()
                worker.wait()
        self.restore_job_buttons()

    def on_smartcut_finished(self, message):
        worker = self.sender()
        self.log(message)
        # 12052026 The signal is emitted from inside run(): let the thread exit first
        worker.wait()
        # 12052026 Only a merged export replaces the current video; separate cuts leave it open
        if worker.options.get("export_mode") == "merge":
            self.video_processed.emit(worker.input_path, list(worker.output_files))

    def on_watermark_finished(self, _message):
        worker = self.sender()
        worker.wait()
        self.video_processed.emit(worker.video_path, [worker.output_path])

    # 08142026: Add image watermark feature
    def watermark_video_action(self):
        if not self.main_window.selected_video_path:
            QMessageBox.warning(self, _("Warning"), _("Please select an input video first!"))
            return
        if self.watermark_worker is not None and self.watermark_worker.isRunning():
            return

        position = self.cb_position.currentData()
        """ ext = os.path.splitext(self.main_window.selected_video_path)[1]
        output_path, _filter = QFileDialog.getSaveFileName(
            self, "Save Watermarked Video As", f"watermark_output{ext}", f"Video Files (*{ext});;All Files (*)"
        ) """

        folder, filename = os.path.split(self.main_window.selected_video_path)
        name, ext = os.path.splitext(filename)
        output_path = os.path.join(folder, f"{name}_watermark_output{ext}")
        if not output_path:
            return

        # 1. Determine the parameters and watermark type
        is_image = self.img_watermark_widget.chk_use_image.isChecked()
        wm_type = "image" if is_image else "text"
        
        image_path = self.img_watermark_widget.txt_image_path.text().strip() if is_image else ""
        text = self.txt_watermark.text().strip() if not is_image else ""

        # Validation
        if is_image and not image_path:
            QMessageBox.warning(self, _("Warning"), _("Please select a watermark image."))
            return
        if not is_image and not text:
            QMessageBox.warning(self, _("Warning"), _("Please enter watermark text."))
            return

        self.log(_("Adding {wm_type} watermark at position '{position}'...").format(wm_type=wm_type, position=self.cb_position.currentText()))

        # 2. Create a single worker
        self.watermark_worker = UniversalWatermarkWorker(
            watermark_type=wm_type,
            video_path=self.main_window.selected_video_path,
            output_path=output_path,
            position=position,
            text=text,
            image_path=image_path,
            parent=self
        )

        # 3. Connect signals
        self.watermark_worker.log_signal.connect(self.log)
        self.watermark_worker.finished_signal.connect(self.on_watermark_finished)
        self.watermark_worker.error_signal.connect(
            lambda err: QMessageBox.critical(self, _("Error"), err)
        )

        # 4. Start the thread
        self.watermark_worker.finished.connect(self.restore_job_buttons)
        self.set_busy(self.btn_watermark, True, "💧")
        self.watermark_worker.start()

    def merge_videos_action(self):
        if self.merge_worker is not None and self.merge_worker.isRunning():
            return
        dialog = MergeListDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        # 12062026 Merge runs in a worker so the UI stays responsive
        self.merge_worker = MergeWorker(
            dialog.paths(), dialog.output_path,
            discard_audio=self.track_control_widget.is_audio_discarded
        )
        self.merge_worker.log_signal.connect(self.log)
        self.merge_worker.finished_signal.connect(self.on_merge_finished)
        self.merge_worker.error_signal.connect(self.on_merge_error)
        self.merge_worker.finished.connect(self.restore_job_buttons)
        self.set_busy(self.btn_merge, True, "🔗")
        self.merge_worker.start()

    def remove_silence_action(self):
        if self.silence_worker is not None and self.silence_worker.isRunning():
            return
        video_path = self.main_window.selected_video_path
        if not video_path:
            QMessageBox.warning(self, _("Warning"), _("Please select a video first."))
            return
        if self.segments:
            answer = QMessageBox.question(
                self, _("Remove Silence"),
                _("The segment list will be replaced by the parts that have speech. Continue?"))
            if answer != QMessageBox.StandardButton.Yes:
                return
        duration = self.video_player_widget.player.duration() / 1000.0
        self.silence_worker = SilenceWorker(
            video_path, self.spin_min_silence.value(), self.spin_silence_margin.value(), duration)
        self.silence_worker.log_signal.connect(self.log)
        self.silence_worker.finished_signal.connect(self.on_silence_found)
        self.silence_worker.error_signal.connect(self.on_silence_error)
        self.silence_worker.finished.connect(self.restore_silence_button)
        self.set_busy(self.btn_silence, True, "🔇")
        self.silence_worker.start()

    def restore_silence_button(self):
        self.set_busy(self.btn_silence, False, "🔇")

    def on_silence_found(self, segments):
        if not segments:
            self.log(_("No speech found: the segment list is unchanged."))
            return
        self.segments = segments
        self.update_segments_table()
        kept = sum(s["end"] - s["start"] for s in segments)
        self.log(_("Found {count} segments with speech, {kept} in total.").format(
            count=len(segments), kept=ffmpeg_service.format_seconds_to_time(kept)))

    def on_silence_error(self, error):
        self.log(_("Error while looking for speech: {error}").format(error=error))
        QMessageBox.critical(self, _("Error"), _("Failed to find speech:\n{error}").format(error=error))

    def on_merge_finished(self, output_path):
        worker = self.sender()
        worker.wait()
        self.log(_("Successfully merged videos into: {output_path}").format(output_path=output_path))
        self.videos_merged.emit(list(worker.input_paths), output_path)

    def on_merge_error(self, error):
        self.log(_("Error merging videos: {error}").format(error=error))
        QMessageBox.critical(self, _("Error"), _("Failed to merge videos:\n{error}").format(error=error))

    def load_metadata(self):
        if not self.main_window.selected_video_path:
            self.track_control_widget.tracks = []
            self.update_tracks_button()
            return
        try:
            self.log(_("Loading video streams..."))
            probe = track_service.get_streams(self.main_window.selected_video_path)
            streams = probe.get("streams", [])
            for stream in streams:
                is_audio = stream.get("codec_type") == "audio"
                stream["enabled"] = not (is_audio and self.track_control_widget.is_audio_discarded)
                stream["original_tags"] = dict(stream.get("tags", {}))
            self.track_control_widget.tracks = streams
            self.update_tracks_button()
            self.log(_("Found {count} streams.").format(count=len(self.track_control_widget.tracks)))
        except Exception as e:
            self.log(_("Error loading streams: {error}").format(error=e))
            self.track_control_widget.tracks = []
            self.update_tracks_button()

    def update_tracks_button(self):
        total_tracks = len(self.track_control_widget.tracks)
        
        enabled_tracks = sum(1 for t in self.track_control_widget.tracks if t.get("enabled", True))

        self.track_control_widget.set_track_count(enabled_tracks, total_tracks)

    def show_tracks_dialog(self):
        if not self.track_control_widget.tracks:
            QMessageBox.information(self, _("Info"), _("No tracks loaded. Please open a video."))
            return
        dialog = TracksDialog(self.track_control_widget.tracks, self)
        dialog.changes_applied.connect(self.on_tracks_changed)
        dialog.exec()
    
    def toggle_discard_audio(self):
        discard = not self.track_control_widget.is_audio_discarded
        for track in self.track_control_widget.tracks:
            if track.get("codec_type") == "audio":
                track["enabled"] = not discard
        self.track_control_widget.set_audio_discarded(discard)
        self.update_tracks_button()

    def on_tracks_changed(self):
        """Sync the audio button with the choices made in the Tracks dialog."""
        audio = [t for t in self.track_control_widget.tracks if t.get("codec_type") == "audio"]
        if audio:
            self.track_control_widget.set_audio_discarded(not any(t.get("enabled", True) for t in audio))
        self.update_tracks_button()

    def take_snapshot_action(self):
        if not self.main_window.selected_video_path:
            QMessageBox.warning(self, _("Warning"), _("Please open a video first."))
            return

        video_player = self.video_player_widget.player
        timestamp_sec = video_player.position() / 1000.0
        
        file_format = self.snapshot_widget.cb_snapshot_format.currentData()
        pattern = self.snapshot_widget.txt_snapshot_pattern.text()
        use_png = (file_format == "png")

        base_name, _ext = os.path.splitext(os.path.basename(self.main_window.selected_video_path))
        ts_formatted = ffmpeg_service.format_seconds_to_time(timestamp_sec, include_ms=True).replace(":", "-").replace(".", "-")

        filename = pattern.replace("[filename]", base_name)\
                            .replace("[timestamp]", ts_formatted)\
                            .replace("[ext]", file_format)

        output_dir = os.path.dirname(self.main_window.selected_video_path)
        output_path = os.path.join(output_dir, filename)

        try:
            self.log(_("Taking snapshot: {filename} at {timestamp_sec:.3f}s").format(filename=filename, timestamp_sec=timestamp_sec))
            snapshot_service.take_snapshot(
                self.main_window.selected_video_path,
                output_path,
                timestamp_sec,
                quality=90, 
                use_png=use_png
            )
            self.log(_("Successfully saved snapshot to {output_path}").format(output_path=output_path))
            # QMessageBox.information(self, "Success", f"Snapshot saved to:\n{output_path}")
        except Exception as e:
            self.log(_("Error taking snapshot: {error}").format(error=str(e)))
            QMessageBox.critical(self, _("Error"), _("Failed to take snapshot:\n{error}").format(error=str(e)))


def default_window_height(widget=None) -> int:
    """14122026 The preferred height, cut down to what the screen can show (title bar and taskbar take some)."""
    screen = widget.screen() if widget is not None else None
    if screen is None:
        return UI_LAYOUT.WINDOW_HEIGHT
    return max(600, min(UI_LAYOUT.WINDOW_HEIGHT, screen.availableGeometry().height() - 40))


class _OutputWarningRelay(QObject):
    message = pyqtSignal(str)


_relay = None


def _output_warning_relay() -> _OutputWarningRelay:
    """14122026 One relay for the whole process, created on first use in the GUI thread."""
    global _relay
    if _relay is None:
        _relay = _OutputWarningRelay()
        output_check.set_listener(_relay.message.emit)
    return _relay


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # 14122026 Warnings from worker threads reach the log through a relay that is never deleted;
        # Qt drops the connection by itself when this window is destroyed
        _output_warning_relay().message.connect(self.log)
        self.selected_video_path = ""
        self._is_loading_project = False
        self._quitting = False
        self._held_results = []  # 12052026 Jobs that finished while the quit question was open
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle(_("Mini LosslessCut - Professional Edition with AI"))
        self.resize(1200, default_window_height(self))

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        self.tabs = QTabWidget()
        self.basic_tab = BasicCutTab(self)
        self.advance_tab = AdvanceWatermarkTab(self)
        self.audio_tab = AudioProcessingTab(self)
        self.crop_tab = CropVideoTab(self)
        self.resize_tab = ResizeRotateTab(self)
        self.subtitle_tab = SubtitleTab(self)
        self.subtitle_tab.log_message.connect(self.log)
        self.keyframe_tab = KeyframeTab(self)
        self.keyframe_tab.log_message.connect(self.log)
        self.advance_tab.log_message.connect(self.log)
        self.audio_tab.log_message.connect(self.log)
        self.crop_tab.log_message.connect(self.log)
        self.resize_tab.log_message.connect(self.log)

        # Keyframes are read only once by the Basic Cut tab; the Audio tab shares the result
        self.basic_tab.keyframe_loader.loaded.connect(self.audio_tab.segment_timeline.set_keyframes)

        # Connect auto-save signals
        if hasattr(self.advance_tab, 'auto_save_needed'):
            self.advance_tab.auto_save_needed.connect(self.save_project_state)
        if hasattr(self.audio_tab, 'auto_save_needed'):
            self.audio_tab.auto_save_needed.connect(self.save_project_state)
        self.subtitle_tab.auto_save_needed.connect(self.save_project_state)
        self.keyframe_tab.auto_save_needed.connect(self.save_project_state)

        self.tabs.addTab(self.basic_tab, _("Basic Cut / Main"))
        # 12052026 "&&" shows a literal ampersand instead of a keyboard mnemonic
        self.tabs.addTab(self.advance_tab, _("Advance Watermark & AI").replace("&", "&&"))
        self.tabs.addTab(self.audio_tab, _("Audio Processing"))
        self.tabs.addTab(self.crop_tab, _("Crop Video"))
        self.tabs.addTab(self.resize_tab, _("Resize & Rotate").replace("&", "&&"))
        self.tabs.addTab(self.subtitle_tab, _("Subtitle"))
        self.tabs.addTab(self.keyframe_tab, _("Manual Keyframes Watermark"))

        # 12052026 A corner widget stays visible whichever tab is open
        self.btn_clear_cache = QPushButton("🧹 " + _("Clear Cache"))
        self.btn_clear_cache.setToolTip(
            _("Forget the remembered \"delete original file\" choice and reset the language to English"))
        self.btn_clear_cache.clicked.connect(self.clear_cache)

        self.btn_language = QPushButton("🌐 " + _("Language"))
        self.language_menu = QMenu(self.btn_language)
        self.language_actions = {}
        for code, name in i18n.LANGUAGES.items():
            action = self.language_menu.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked, value=code: self.change_language(value))
            self.language_actions[code] = action
        self.language_menu.aboutToShow.connect(self.check_saved_language)
        self.btn_language.setMenu(self.language_menu)

        corner = QWidget()
        corner_layout = QHBoxLayout(corner)
        corner_layout.setContentsMargins(0, 0, 0, 0)
        corner_layout.addWidget(self.btn_language)
        corner_layout.addWidget(self.btn_clear_cache)
        self.tabs.setCornerWidget(corner, Qt.Corner.TopRightCorner)

        # 12052026 Queued: the reload resets the tabs, so their own finished handler must return first
        for tab in (self.basic_tab, self.advance_tab, self.audio_tab, self.crop_tab, self.resize_tab,
                    self.subtitle_tab, self.keyframe_tab):
            tab.video_processed.connect(self.handle_processed_video, Qt.ConnectionType.QueuedConnection)
        self.basic_tab.videos_merged.connect(self.handle_merged_videos, Qt.ConnectionType.QueuedConnection)
        main_layout.addWidget(self.tabs, 1)

        log_group = QGroupBox(_("Global Log Console"))
        log_layout = QVBoxLayout()
        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMinimumHeight(60)
        log_layout.addWidget(self.log_output)
        log_group.setLayout(log_layout)
        self.log_group = log_group

        self.tabs.currentChanged.connect(self.place_log_console)
        self.place_log_console()
        # 12072026 The video goes into a tab's player only when that tab is open
        self.lazy_players = LazyPlayers(self, [self.basic_tab, self.advance_tab, self.audio_tab, self.crop_tab,
                                               self.resize_tab, self.subtitle_tab, self.keyframe_tab])
        self.tabs.currentChanged.connect(lambda _index: self.lazy_players.ensure(self.tabs.currentWidget()))

    def place_log_console(self, *_args):
        """Move the console into the right column of the current tab."""
        self.tabs.currentWidget().log_slot.addWidget(self.log_group)

    def set_active_video(self, video_path):
        # Step 1: Reset workspace first to ensure a clean state.
        self.reset_workspace()
        self._load_video(video_path)

    def _load_video(self, video_path, restore_project=True):
        # 12102026 AV1 needs a preview copy before any player opens the file
        prepare_preview(self, video_path, self.log)
        # Step 2: Set the new video path and load it into the player.
        self.selected_video_path = video_path
        self.log(_("Loaded active video: {path}").format(path=video_path))
        self.basic_tab.set_video_path_only(video_path)
        self.advance_tab.set_video_path_only(video_path)
        # add on 08192026 dong bo video player / sync video player
        self.audio_tab.set_video_path_only(video_path)
        self.crop_tab.set_video_path_only(video_path)
        self.resize_tab.set_video_path(video_path)
        self.subtitle_tab.set_video_path(video_path)
        self.keyframe_tab.set_video_path(video_path)
        self.basic_tab.load_metadata()
        # 12072026 Only the open tab gets the video now; the others get it when they are opened
        self.lazy_players.ensure(self.tabs.currentWidget(), spinner=False)

        # Step 3: Now, attempt to load the project state.
        if restore_project:
            self.load_project_state(video_path)

    def handle_processed_video(self, source_path, output_paths):
        """Replace the current video with the one that was just processed."""
        if self._quitting:
            self._held_results.append((source_path, output_paths))
            return
        outputs = [p for p in output_paths if original_file_service.is_usable_output(source_path, p)]
        if len(outputs) != 1:
            if outputs:
                self.log(_("{count} files were created, so the current video stays open.").format(count=len(outputs)))
            else:
                self.log(_("No output file found, so the current video stays open."))
            return
        output_path = outputs[0]

        if source_path and not original_file_service.is_same_file(source_path, self.selected_video_path):
            self.log(_("Another video is open now, not switching to: {path}").format(path=output_path))
            return
        # 12052026 Reloading cancels the jobs of the other tabs, so leave the workspace alone
        if self.has_running_jobs():
            self.log(_("Other jobs are still running, not switching to: {path}").format(path=output_path))
            return

        delete_original, delete_data = False, False
        if source_path:
            delete_original, delete_data = self.ask_delete_original(source_path, output_path)

        # 12052026 Resetting releases the players' hold on the source before it is removed
        self.reset_workspace()
        if delete_original:
            self.delete_original_file(source_path, delete_data)
        # 12052026 A processed video starts clean, even if an older JSON has the same name
        self._load_video(output_path, restore_project=False)

    def handle_merged_videos(self, source_paths, output_path):
        """Offer to delete the merged inputs, then load the merged video."""
        if self._quitting:
            return
        if not original_file_service.is_usable_output("", output_path):
            self.log(_("No output file found, so the current video stays open."))
            return
        if self.has_running_jobs():
            self.log(_("Other jobs are still running, not switching to: {path}").format(path=output_path))
            return
        sources = [p for p in source_paths if not original_file_service.is_same_file(p, output_path)]
        delete_original, delete_data = self.ask_delete_original(sources, output_path)
        # 12062026 Resetting releases the players' hold on the sources before they are removed
        self.reset_workspace()
        if delete_original:
            for path in sources:
                self.delete_original_file(path, delete_data)
        self._load_video(output_path, restore_project=False)

    def running_jobs(self):
        workers = [self.basic_tab.smart_worker, self.basic_tab.watermark_worker, self.basic_tab.merge_worker,
                   self.crop_tab.crop_worker, self.resize_tab.worker, self.resize_tab.speed_worker, self.resize_tab.cut_worker,
                   self.subtitle_tab.worker, self.keyframe_tab.worker, self.keyframe_tab.follow_worker,
                   getattr(self.audio_tab, "audio_worker", None), self.audio_tab.audio_fix_worker, getattr(self.advance_tab, "worker", None),
                   self.basic_tab.silence_worker, self.audio_tab.loudness_worker]
        return [worker for worker in workers if worker is not None and worker.isRunning()]

    def has_running_jobs(self):
        return bool(self.running_jobs())

    def cancel_all_jobs(self):
        jobs = self.running_jobs()
        for worker in jobs:
            worker.cancel()
        # 12052026 Qt aborts the process if a window is destroyed while its thread still runs
        for worker in jobs:
            worker.wait()

    def ask_yes_no(self, title, text):
        box = QMessageBox(QMessageBox.Icon.Question, title, text,
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        box.button(QMessageBox.StandardButton.Yes).setText(_("Yes"))
        box.button(QMessageBox.StandardButton.No).setText(_("No"))
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def confirm_quit(self):
        return self.ask_yes_no(_("Processing in Progress"),
                               _("A video is still being processed.\nCancel it and quit?"))

    def closeEvent(self, event):
        if self.has_running_jobs():
            self._quitting = True
            if not self.confirm_quit():
                self._quitting = False
                event.ignore()
                held, self._held_results = self._held_results, []
                for result in held:
                    self.handle_processed_video(*result)
                return
        self._quitting = True
        self.cancel_all_jobs()
        super().closeEvent(event)

    def ask_delete_original(self, source_path, output_path):
        """Return (delete_original, delete_data), from the remembered choice or the popup."""
        remembered = user_cache.load_delete_choice()
        if remembered is not None:
            return remembered
        dialog = DeleteOriginalDialog(source_path, output_path, self)
        dialog.exec()
        if dialog.remember:
            try:
                user_cache.save_delete_choice(dialog.delete_original, dialog.delete_data)
            except OSError as e:
                self.log(_("Could not remember the choice: {error}").format(error=e))
        return dialog.delete_original, dialog.delete_data

    def delete_original_file(self, source_path, delete_data):
        moved, failed = original_file_service.delete_original(source_path, delete_data)
        for path in moved:
            self.log(_("Moved to trash: {path}").format(path=path))
        for path in failed:
            self.log(_("Could not move to trash, file kept: {path}").format(path=path))

    def clear_cache(self):
        try:
            cleared = user_cache.clear_delete_choice()
            # 12052026 Only the saved language is reset; the running app is left as it is
            user_cache.save_language(i18n.DEFAULT_LANGUAGE)
        except OSError as e:
            self.log(_("Could not clear cache: {error}").format(error=e))
            return
        if cleared:
            self.log(_("Cache cleared. The app will ask before deleting originals again."))
        if i18n.current_language() != i18n.DEFAULT_LANGUAGE:
            self.log(_("Language reset to English. It applies the next time the app starts."))
        elif not cleared:
            self.log(_("Cache is already empty."))

    def check_saved_language(self):
        saved = user_cache.load_language() or i18n.current_language()
        for code, action in self.language_actions.items():
            action.setChecked(code == saved)

    def change_language(self, code):
        """Save the choice. A restart is offered only when no video is being processed."""
        busy = self.has_running_jobs()
        needs_restart = code != i18n.current_language()
        if needs_restart and not busy and not self.ask_yes_no(
                _("Change Language"), _("Restart the app now to change the language?")):
            return
        try:
            user_cache.save_language(code)
        except OSError as e:
            self.log(_("Could not save the language: {error}").format(error=e))
            return
        if not needs_restart:
            self.log(_("Language saved."))
        elif busy:
            self.log(_("Language saved. It applies the next time the app starts."))
        else:
            self.restart_app()

    def restart_app(self):
        if self.close() and not restart.start_new_instance():
            print("Could not restart the app. Please open it again.")

    def close_video(self):
        self.reset_workspace()

    def reset_workspace(self):
        reset_workspace(self)
        self.lazy_players.forget_all()
        self.log(_("Workspace reset. Closing player and clearing state."))

    def save_project_state(self):
        # While loading JSON into the UI, widgets emit auto-save signals, but there is nothing to save yet
        # (saving now could even overwrite the part not yet restored)
        if self._is_loading_project:
            return
        save_project_state(self)

    def load_project_state(self, video_path):
        self._is_loading_project = True
        try:
            load_project_state(self, video_path)
        finally:
            self._is_loading_project = False

    def log(self, message: str):
        self.log_output.append(message)

    def keyPressEvent(self, event):
        is_ctrl_w = (event.modifiers() & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_W
        is_cmd_w = (event.modifiers() & Qt.KeyboardModifier.MetaModifier) and event.key() == Qt.Key.Key_W
        if is_ctrl_w or is_cmd_w:
            self.close_video()
            return

        # Cut point / play shortcuts for the tabs that have segments
        segment_actions = {
            self.basic_tab: (self.basic_tab.set_start_to_current, self.basic_tab.set_end_to_current,
                             self.basic_tab.toggle_play_pause),
            self.audio_tab: (self.audio_tab.set_segment_start, self.audio_tab.set_segment_end,
                             self.audio_tab.toggle_play_pause),
        }
        actions = segment_actions.get(self.tabs.currentWidget())
        if actions:
            set_start, set_end, play_pause = actions
            if event.key() == Qt.Key.Key_BracketLeft:
                set_start()
            elif event.key() == Qt.Key.Key_BracketRight:
                set_end()
            elif event.key() == Qt.Key.Key_Space:
                if not isinstance(self.focusWidget(), QLineEdit):
                    play_pause()
            else:
                super().keyPressEvent(event)
        else:
            super().keyPressEvent(event)
