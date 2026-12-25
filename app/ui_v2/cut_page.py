# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Cut page of the v2 interface.

It is BasicCutTab with a new init_ui: the actions (export, watermark, merge, silence, snapshot, tracks...) are the
v1 methods, unchanged. Only the widgets and their layout are new, and the player is the window's shared player.
"""
import os

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

import app.ui.main_window as tab_module
from app.core.i18n import _
from app.core.watermark_constants import WATERMARK_POSITIONS
from app.services import ffmpeg_service
from app.services.framed_merge_service import FramedMergeWorker
from app.services.keyframe_worker import KeyframeLoader
from app.services.merge_service import MergeWorker
from app.services.split_service import split_evenly
from app.services.waveform_service import WaveformLoader
from app.ui.components.img_watermark_widget import ImgWatermarkWidget
from app.ui.main_window import BasicCutTab
from app.ui_v2.cut_panels import CapturePanelV2, SegmentsPanelV2, SourcePanelV2, TracksPanelV2
from app.ui_v2.merge_list import BLURRED, MergeListDialogV2
from app.ui_v2.output_names import dated_output, dated_path
from app.ui_v2.shared_player import PlayerViewV2
from app.ui_v2.waveform_timeline import WaveformTimeline
from app.ui_v2.widgets import ActionBar, CollapsibleSection, Panel

LEFT_WIDTH = 248
RIGHT_WIDTH = 348


class CutPageV2(BasicCutTab):
    edited = pyqtSignal()  # 12222026 the segments or the tracks may have changed (page_undo)

    def init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # ----- left column: source, tracks, capture -----
        left = QVBoxLayout()
        left.setSpacing(6)
        self.video_source_widget = SourcePanelV2(self, compact=True)
        self.video_source_widget.file_selected.connect(self.main_window.set_active_video)
        self.video_source_widget.close_requested.connect(self.main_window.close_video)
        self.track_control_widget = TracksPanelV2(self)
        self.snapshot_widget = CapturePanelV2(self)
        left.addWidget(Panel(_("Source"), self.video_source_widget))
        left.addWidget(Panel(_("Tracks"), self.track_control_widget))
        left.addWidget(Panel(_("Capture Frames"), self.snapshot_widget))
        left.addStretch()
        left_box = QWidget()
        left_box.setFixedWidth(LEFT_WIDTH)
        left_box.setLayout(left)
        left.setContentsMargins(0, 0, 0, 0)
        root.addWidget(left_box)

        # ----- centre: the shared player (viewer, timeline, transport) -----
        self.video_player_widget = PlayerViewV2(self.main_window.engine)
        self.player_view = self.video_player_widget  # the window moves the shared video into it
        self.segment_timeline = WaveformTimeline()
        self.video_player_widget.use_timeline(self.segment_timeline)
        self.keyframe_loader = KeyframeLoader(self)
        self.keyframe_loader.loaded.connect(self.segment_timeline.set_keyframes)
        self.keyframes, self.split_result = [], []
        self.keyframe_loader.loaded.connect(self.on_keyframes_loaded)
        self.waveform_loader = WaveformLoader(self)  # the Audio page shows its result too (see MainWindowV2)
        self.waveform_loader.loaded.connect(self.segment_timeline.set_waveform)
        self.player_panel = QFrame()
        self.player_panel.setObjectName("panel")
        self.player_layout = QVBoxLayout(self.player_panel)
        self.player_layout.setContentsMargins(0, 0, 0, 0)
        self.player_layout.addWidget(self.video_player_widget)
        root.addWidget(self.player_panel, 1)

        # ----- right column: segments + export, advanced tools (collapsed), log -----
        self.segments_widget = SegmentsPanelV2(self)
        tools = QVBoxLayout()
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(0)
        tools.addWidget(CollapsibleSection(_("Watermark (Re-encode)"), self.build_watermark_tool()))
        tools.addWidget(CollapsibleSection(_("Merge"), self.build_merge_tool()))
        tools.addWidget(CollapsibleSection(_("Remove Silence"), self.build_silence_tool()))
        tools_box = QWidget()
        tools_box.setLayout(tools)

        inner = QVBoxLayout()
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(6)
        inner.addWidget(Panel(_("Segments Manager"), self.segments_widget))
        inner.addWidget(Panel(_("Advanced Tools"), tools_box))
        inner.addStretch()
        scroll_content = QWidget()
        scroll_content.setLayout(inner)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        # 12212026 Long labels wrap inside the column; a sideways scroll bar would cut the panels
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tools_scroll = scroll
        scroll.setWidget(scroll_content)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(6)
        right.addWidget(scroll, 1)
        self.action_bar = ActionBar(self.segments_widget.btn_export)
        right.addWidget(self.action_bar)
        # Slot for the Global Log Console (MainWindow moves it here while this page is open)
        self.log_slot = QVBoxLayout()
        right.addLayout(self.log_slot)
        right_box = QWidget()
        right_box.setFixedWidth(RIGHT_WIDTH)
        right_box.setLayout(right)
        root.addWidget(right_box)

        self.connect_signals()

    # ----- Advanced tools -----
    @staticmethod
    def labeled(text: str, field: QWidget) -> QWidget:
        """12212026 A label above its field. The label wraps, so a long text never widens the column."""
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        label = QLabel(text)
        label.setObjectName("muted")
        label.setWordWrap(True)
        layout.addWidget(label)
        layout.addWidget(field)
        return box

    @staticmethod
    def tool_box() -> tuple:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 8, 12, 10)
        layout.setSpacing(8)
        return box, layout

    def build_watermark_tool(self) -> QWidget:
        box, layout = self.tool_box()
        self.txt_watermark = QLineEdit("Mini LosslessCut")
        self.cb_position = QComboBox()
        for name, value in WATERMARK_POSITIONS.items():
            self.cb_position.addItem(_(value["label"]), userData=name)
        self.img_watermark_widget = ImgWatermarkWidget(self)
        self.btn_watermark = QPushButton(_("Watermark Video"))
        self.btn_watermark.clicked.connect(self.watermark_video_action)
        layout.addWidget(self.labeled(_("Text:"), self.txt_watermark))
        layout.addWidget(self.labeled(_("Pos:"), self.cb_position))
        layout.addWidget(self.img_watermark_widget)
        layout.addWidget(self.btn_watermark)
        return box

    def build_merge_tool(self) -> QWidget:
        box, layout = self.tool_box()
        self.btn_merge = QPushButton(_("Merge Videos..."))
        self.btn_merge.setToolTip(_("Merge Videos... (No Re-encode, same format)"))
        self.btn_merge.clicked.connect(self.merge_videos_action)
        layout.addWidget(self.btn_merge)
        return box

    def build_silence_tool(self) -> QWidget:
        box, layout = self.tool_box()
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
        self.btn_silence = QPushButton(_("Find speech"))
        self.btn_silence.setToolTip(_("Find speech and make segments (replaces the segment list)"))
        self.btn_silence.clicked.connect(self.remove_silence_action)
        layout.addWidget(self.labeled(_("Cut silences longer than"), self.spin_min_silence))
        layout.addWidget(self.labeled(_("Keep this much before and after speech"), self.spin_silence_margin))
        layout.addWidget(self.btn_silence)
        return box

    # ----- v1 behaviour adapted to text buttons (v1 swaps emoji on the buttons) -----
    @staticmethod
    def set_busy(button, busy, icon):
        button.setEnabled(not busy)
        if busy:
            if button.property("idle_text") is None:
                button.setProperty("idle_text", button.text())
            button.setText(_("Working..."))
        elif button.property("idle_text") is not None:
            button.setText(button.property("idle_text"))
            button.setProperty("idle_text", None)

    def on_smartcut_segment(self, number, total):
        if not self.segments_widget.btn_export.isEnabled():
            self.segments_widget.btn_export.setText(f"{number}/{total}")

    # ----- 12232026 joined cuts get a dated name, v1 writes over <name>_merged -----
    def export_segments_action(self):
        source, tracks = self.main_window.selected_video_path, self.track_control_widget.tracks
        usable = any(t.get("enabled", True) for t in tracks) if tracks else not self.track_control_widget.is_audio_discarded
        joined = self.segments_widget.cb_export_mode.currentData() == "merge"
        if joined and source and self.segments and usable and not self.segments_widget.smart_cut_checkbox.isChecked():
            self.join_segments(source, tracks)
            return
        with dated_output(tab_module, "SmartCutWorkerV2", "SmartCut", source or "", "merged_path"):
            super().export_segments_action()

    def join_segments(self, source, tracks):
        """The lossless cut and join of v1 (same steps and messages), into a dated file."""
        folder, (base, ext) = os.path.dirname(source), os.path.splitext(os.path.basename(source))
        output_path = dated_path(source, "Merged")
        report = lambda status, progress: self.log(
            _("[Cut] {status} at {progress}%").format(status=status, progress=progress))
        try:
            self.log(_("Starting export in '{export_mode}' mode...").format(export_mode="merge"))
            parts = []
            for i, segment in enumerate(self.segments):
                part = os.path.join(folder, f"temp_{base}_{i}{ext}")
                parts.append(part)
                self.log(_("Cutting segment {number}/{count} for merge...").format(number=i + 1, count=len(self.segments)))
                ffmpeg_service.cut_video(
                    source, part, ffmpeg_service.format_seconds_to_time(segment["start"]),
                    ffmpeg_service.format_seconds_to_time(segment["end"]), segment["end"] - segment["start"],
                    is_smart_cut=False, tracks=tracks, progress_callback=report)
            self.log(_("Merging {count} segments into {output_path}...").format(count=len(parts), output_path=output_path))
            ffmpeg_service.merge_videos(parts, output_path, tracks=tracks)
            if self.segments_widget.chk_cleanup.isChecked():
                self.log(_("Cleaning up temporary files..."))
                for part in parts:
                    try:
                        os.remove(part)
                    except OSError as e:
                        self.log(_("Could not remove temp file {f}: {error}").format(f=part, error=e))
            self.log(_("Successfully merged segments into {output_filename}.").format(
                output_filename=os.path.basename(output_path)))
        except Exception as e:
            message = _("An error occurred during export: {error}").format(error=str(e))
            self.log(message)
            QMessageBox.critical(self, _("Export Error"), message)
            return
        self.video_processed.emit(source, [output_path])

    # ----- 12232026 divide the video into equal parts -----
    def split_action(self):
        duration = self.video_player_widget.player.duration() / 1000.0
        if not self.main_window.selected_video_path or duration <= 0:
            QMessageBox.warning(self, _("Warning"), _("Please select a video first."))
            return
        count = self.segments_widget.spin_split.value()
        if self.segments and self.segments != self.split_result:  # another number of parts needs no question
            answer = QMessageBox.question(
                self, _("Split"), _("The segment list will be replaced by {count} equal parts. Continue?").format(count=count))
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.split_video(duration, count)

    def split_video(self, duration, count):
        exact = self.segments_widget.smart_cut_checkbox.isChecked()  # it can cut anywhere
        parts = split_evenly(duration, count, () if exact else self.keyframes)
        if not parts:
            QMessageBox.warning(self, _("Warning"), _("The video is too short for {count} parts.").format(count=count))
            return
        self.segments = parts
        self.split_result = [dict(part) for part in parts]
        self.update_segments_table()
        self.log(_("Split into {count} parts of about {length} each.").format(
            count=count, length=ffmpeg_service.format_seconds_to_time(duration / count)))
        if self.keyframes and not exact and parts == split_evenly(duration, count):
            self.log(_("The video has too few keyframes for this many parts: the parts may repeat some pictures. "
                       "Tick Smart Cut for exact parts."))

    def on_keyframes_loaded(self, keyframes):
        """They may come after the split; then its cuts are moved to them, unless the user has changed the list."""
        self.keyframes = list(keyframes)
        duration = self.video_player_widget.player.duration() / 1000.0
        if self.split_result and self.segments == self.split_result and duration > 0 \
                and not self.segments_widget.smart_cut_checkbox.isChecked():
            self.split_video(duration, len(self.split_result))

    # ----- 12232026 merge: vertical and horizontal videos together need black bars -----
    def merge_videos_action(self):
        if self.merge_worker is not None and self.merge_worker.isRunning():
            return
        dialog = MergeListDialogV2(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        discard_audio = self.track_control_widget.is_audio_discarded
        if dialog.framing:
            self.merge_worker = FramedMergeWorker(dialog.paths(), dialog.output_path, discard_audio=discard_audio,
                                                  blurred=dialog.framing == BLURRED)
        else:
            self.merge_worker = MergeWorker(dialog.paths(), dialog.output_path, discard_audio=discard_audio)
        self.merge_worker.log_signal.connect(self.log)
        self.merge_worker.finished_signal.connect(self.on_merge_finished)
        self.merge_worker.error_signal.connect(self.on_merge_error)
        self.merge_worker.finished.connect(self.restore_job_buttons)
        self.set_busy(self.btn_merge, True, "")
        if dialog.framing:
            self.merge_worker.progress.connect(self.on_merge_progress)
        self.merge_worker.start()

    def on_merge_progress(self, percent):
        if not self.btn_merge.isEnabled():
            self.btn_merge.setText(f"{percent}%")

    def watermark_video_action(self):
        with dated_output(tab_module, "UniversalWatermarkWorker", "Watermark", self.main_window.selected_video_path):
            super().watermark_video_action()

    # ----- undo: every change of these two ends here -----
    def update_segments_table_without_save(self):
        super().update_segments_table_without_save()
        self.edited.emit()

    def update_tracks_button(self):
        super().update_tracks_button()
        self.edited.emit()

    # ----- waveform: read together with the keyframes, dropped with them -----
    def set_video_path_only(self, file_path):
        super().set_video_path_only(file_path)
        self.waveform_loader.load(file_path)

    def clear_keyframes(self):
        super().clear_keyframes()
        self.keyframes, self.split_result = [], []
        self.waveform_loader.stop()
        self.waveform_loader.loaded.emit([])  # both timelines

    # ----- shared player -----
    def load_player(self, file_path):
        """Give the shared player the video. When it already holds it (another page loaded it) nothing changes,
        so the position stays and LazyPlayers shows no spinner (it gets None)."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None
