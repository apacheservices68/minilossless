# Author: Banh Vinh (@apacheservices68)
from dataclasses import replace

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtWidgets import QHBoxLayout, QMessageBox, QWidget

from app.core.control import KeyboardVolumeController
from app.core.i18n import _
from app.services import subtitle_service, transcribe_service
from app.services.subtitle_worker import SubtitleWorker
from app.services.transcribe_worker import TranscribeWorker
from app.ui.components.utils.left_layout_widget import LeftLayoutWidget
from app.ui.utils import get_formatted_time_str, toggle_play_pause

from .model_download_dialog import ModelDownloadDialog
from .right_layout_widget import RightLayoutWidget
from .subtitle_preview_item import SubtitlePreviewItem

DEFAULT_LINE_SECONDS = 2.0
OVERLAP_STEP = 0.1  # of the frame height
SAVE_DELAY_MS = 500  # wait for typing to pause before the project file is written


class SubtitleTab(QWidget):
    log_message = pyqtSignal(str)
    video_processed = pyqtSignal(str, list)  # source path, output paths
    auto_save_needed = pyqtSignal()

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.current_video_path = None
        self.worker = None
        self.transcriber = None  # 12092026 Auto caption job
        self.download_dialog = None  # 12102026 First-use speech model download
        self.default_style = subtitle_service.SubtitleStyle()  # 12092026 The look new lines start with
        self._preview_row = -1  # row of the line the preview shows
        self._loading = False
        self._show_selected = False  # 12062026 Show the selected line while paused, only once the user works on lines
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(SAVE_DELAY_MS)
        self._save_timer.timeout.connect(self.auto_save_needed.emit)
        self.init_ui()
        self.connect_signals()
        self.volume_controller = KeyboardVolumeController(
            self.left_layout.video_player_widget.player, self,
            self.left_layout.player_controls_widget.slider_volume
        )

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        self.left_layout = LeftLayoutWidget(self.main_window)
        self.right_layout = RightLayoutWidget()
        main_layout.addWidget(self.left_layout, 1)
        main_layout.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot

        # 12062026 The preview lives in the video scene, so it keeps its place when the view is resized
        # 12092026 One item for each line shown at the same time; `preview` is the first one
        self.previews = []
        self._preview_rows = []
        self.preview = self._new_preview()

    def connect_signals(self):
        player = self.left_layout.video_player_widget.player
        controls = self.left_layout.player_controls_widget
        controls.btn_play_pause.clicked.connect(lambda: toggle_play_pause(player, controls.btn_play_pause))
        player.positionChanged.connect(self.update_time_label)
        player.durationChanged.connect(self.update_time_label)
        player.positionChanged.connect(self.refresh_preview)
        player.playbackStateChanged.connect(self.refresh_preview)
        controls.slider_timeline.sliderMoved.connect(player.setPosition)
        controls.btn_mute.toggled.connect(player.audioOutput().setMuted)
        controls.slider_volume.valueChanged.connect(lambda vol: player.audioOutput().setVolume(vol / 100.0))
        self.left_layout.video_player_widget.video_item.videoSink().videoSizeChanged.connect(self.refresh_preview)

        right = self.right_layout
        right.source_block.add_requested.connect(self.on_add_line)
        right.source_block.lines_changed.connect(self._ensure_styles)  # first, so the others see every style
        right.source_block.lines_changed.connect(self.refresh_preview)
        right.source_block.lines_changed.connect(self.request_save)
        right.source_block.selection_changed.connect(self.on_selection_changed)
        right.source_block.table.clicked.connect(self.on_row_clicked)
        right.source_block.log_message.connect(self.log_message.emit)
        right.edit_block.line_edited.connect(self.on_line_edited)
        right.edit_block.playhead_requested.connect(self.on_playhead_requested)
        right.style_block.style_changed.connect(self.on_style_changed)
        right.style_block.apply_all_requested.connect(self.on_apply_style_to_all)
        right.style_block.highlight_changed.connect(self.on_highlight_changed)
        right.apply_button.clicked.connect(self.on_apply)
        right.source_block.auto_widget.generate_requested.connect(self.on_generate_captions)
        right.source_block.auto_widget.cancel_requested.connect(self.cancel_transcription)
        right.source_block.auto_widget.download_requested.connect(self.offer_model_download)
        # 12102026 Queued, so the Auto caption controls are on screen before the dialog opens
        right.source_block.radio_auto.toggled.connect(
            lambda checked: QTimer.singleShot(0, self.offer_model_download) if checked else None)

    # ---- lines ----
    def playhead_seconds(self) -> float:
        return self.left_layout.video_player_widget.player.position() / 1000.0

    def duration_seconds(self) -> float:
        return self.left_layout.video_player_widget.player.duration() / 1000.0

    def on_add_line(self):
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return
        start, end = subtitle_service.free_slot(
            self.right_layout.source_block.lines(), self.playhead_seconds(), self.duration_seconds(),
            DEFAULT_LINE_SECONDS)
        style = replace(self.right_layout.style_block.style())
        # 12102026 Text of lines shown at the same time must not sit on top of each other
        taken = [other.style.pos_y for other in self.right_layout.source_block.lines()
                 if other.style is not None and other.start < end and start < other.end]
        while style.pos_y > OVERLAP_STEP and any(abs(style.pos_y - used) < OVERLAP_STEP / 2 for used in taken):
            style.pos_y = round(style.pos_y - OVERLAP_STEP, 4)
        line = subtitle_service.SubtitleLine(start, end, _("Subtitle text"), style=style)
        if taken:
            self.log_message.emit(_("The new line shows at the same time as another line; change its times if needed."))
        self._show_selected = True
        # 12102026 The new line appears above the selected one
        row = self.right_layout.source_block.add_line(line, self.right_layout.source_block.selected_row())
        self.right_layout.source_block.select_row(row)
        self.right_layout.edit_block.focus_text()

    def on_selection_changed(self, row):
        lines = self.right_layout.source_block.lines()
        valid = 0 <= row < len(lines)
        self.right_layout.edit_block.set_line(lines[row] if valid else None, row)
        # 12092026 The style block shows the selected line's look (or the default one when no line is selected)
        look = lines[row].style if valid and lines[row].style is not None else self.default_style
        self.right_layout.style_block.set_style(look)
        self.refresh_preview()

    def on_row_clicked(self, _index):
        self._show_selected = True
        self.refresh_preview()

    def on_line_edited(self, row, line):
        # 12092026 The edit block does not know the style, so the line keeps the one it has in the table
        lines = self.right_layout.source_block.lines()
        if 0 <= row < len(lines):
            line = replace(line, style=lines[row].style)
        self.right_layout.source_block.update_line(row, line)

    def _ensure_styles(self):
        self.right_layout.source_block.fill_missing_styles(self.default_style)

    def on_style_changed(self):
        """12092026 A style control changed: it belongs to the selected line (or is the default when none is)."""
        style = self.right_layout.style_block.style()
        self.default_style = style
        row = self.right_layout.source_block.selected_row()
        if row >= 0:
            self.right_layout.source_block.set_line_style(row, style)  # refreshes the preview and saves
        else:
            self.refresh_preview()
            self.request_save()

    def on_highlight_changed(self):
        """12092026 Word by word (and its color) is for the whole video, not just the selected line."""
        style = self.right_layout.style_block.style()
        self.default_style = replace(self.default_style, highlight=style.highlight, highlight_color=style.highlight_color)
        self.right_layout.source_block.set_highlight_for_all(style.highlight, style.highlight_color)

    def on_apply_style_to_all(self):
        count = self.right_layout.source_block.apply_style_to_all(self.right_layout.style_block.style())
        if count:
            self.log_message.emit(_("Applied the style to {count} lines (positions kept).").format(count=count))

    def on_playhead_requested(self, which):
        self.right_layout.edit_block.set_time(which, self.playhead_seconds())

    # ---- preview ----
    def _new_preview(self):
        index = len(self.previews)
        item = SubtitlePreviewItem(lambda x, y, which=index: self.on_preview_moved(which, x, y))
        item.setVisible(False)
        self.left_layout.video_player_widget.scene.addItem(item)
        self.previews.append(item)
        return item

    def _hide_previews(self):
        for item in self.previews:
            item.setVisible(False)
        self._preview_rows = []

    def refresh_preview(self, *_args):
        video_item = self.left_layout.video_player_widget.video_item
        size = video_item.size()
        if not self.current_video_path or size.isEmpty():
            self._hide_previews()
            return
        lines = self.right_layout.source_block.lines()
        now = self.playhead_seconds()
        shown = [(row, False) for row, line in enumerate(lines) if line.start <= now < line.end]
        if not shown and (self.left_layout.video_player_widget.player.playbackState()
                          != QMediaPlayer.PlaybackState.PlayingState):
            # 12062026 Paused outside every line: show the selected one (faint) so it can still be dragged.
            # Nothing is shown after a video or project is loaded, only once a line is added or clicked.
            row = self.right_layout.source_block.selected_row()
            if self._show_selected and 0 <= row < len(lines):
                shown = [(row, True)]
        shown = [(row, ghost) for row, ghost in shown if lines[row].text.strip()]
        while len(self.previews) < len(shown):
            self._new_preview()
        fallback = self.right_layout.style_block.style()
        for item, (row, ghost) in zip(self.previews, shown):
            item.set_content(lines[row].text, lines[row].style or fallback, size.width(), size.height(), ghost)
            item.setVisible(True)
        for item in self.previews[len(shown):]:
            item.setVisible(False)
        self._preview_rows = [row for row, _ghost in shown]

    def on_preview_moved(self, which, x, y):
        """12092026 A shown line was dragged: select it (so the style block is its own) and store the new position."""
        row = self._preview_rows[which] if 0 <= which < len(self._preview_rows) else -1
        if row < 0:
            return
        if row != self.right_layout.source_block.selected_row():
            self.right_layout.source_block.select_row(row)
        self.right_layout.style_block.set_position(x, y, notify=True)

    # ---- project file ----
    def request_save(self, *_args):
        """12062026 Ask for the project JSON to be written soon; nothing while a state is being loaded."""
        if not self._loading:
            self._save_timer.start()

    def get_state(self) -> dict:
        return {
            "lines": subtitle_service.lines_to_data(self.right_layout.source_block.lines()),
            "style": subtitle_service.style_to_data(self.default_style),
        }

    def set_state(self, state: dict):
        """Restore lines and style from the project file; damaged entries are skipped."""
        if not isinstance(state, dict):
            return
        self._loading = True
        self._show_selected = False
        try:
            self.default_style = subtitle_service.style_from_data(state.get("style"))
            self.right_layout.style_block.set_style(self.default_style)
            self.right_layout.source_block.set_lines(subtitle_service.lines_from_data(state.get("lines")), 0)
        finally:
            self._loading = False
        self.refresh_preview()

    # ---- apply ----
    def on_apply(self):
        if self.worker is not None and self.worker.isRunning():
            return
        if self.transcriber is not None:
            self.log_message.emit(_("Wait for the captions to finish first."))
            return
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return
        lines = self.right_layout.source_block.lines()  # table order, so messages name the right rows
        try:
            subtitle_service.validate_lines(lines)
        except ValueError as error:
            self.log_message.emit(str(error))
            return
        for first, second in subtitle_service.find_overlaps(lines):
            self.log_message.emit(_("Warning: lines {first} and {second} overlap in time, so their text is drawn on top of each other.").format(first=first, second=second))
        lines = sorted(lines, key=lambda line: line.start)
        self.left_layout.video_player_widget.player.pause()
        self._save_timer.stop()
        self.auto_save_needed.emit()  # the project file keeps what was burned, right away
        self.right_layout.apply_button.setEnabled(False)
        self.right_layout.lbl_progress_status.setText(_("Processing..."))
        options = subtitle_service.SubtitleOptions(lines, self.right_layout.style_block.style())
        worker = SubtitleWorker(self.current_video_path, options)
        worker.log_signal.connect(self.log_message.emit)
        worker.progress.connect(self.on_progress)
        worker.finished_signal.connect(self.on_worker_finished)
        self.worker = worker
        worker.start()

    def on_progress(self, percent):
        self.right_layout.lbl_progress_status.setText(_("Processing... {percent}%").format(percent=percent))

    def on_worker_finished(self, success, result_msg):
        self.right_layout.apply_button.setEnabled(True)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        if success:
            self.log_message.emit(_("Process finished successfully! Output saved to: {result_msg}").format(result_msg=result_msg))
        else:
            self.log_message.emit(_("Process failed: {result_msg}").format(result_msg=result_msg))
        worker = self.worker
        if worker is not None:
            # The signal is emitted from inside run(): wait for the thread to exit before dropping the reference
            worker.wait()
            source_path = worker.input_path
            worker.deleteLater()
            self.worker = None
            if success:
                self.video_processed.emit(source_path, [result_msg])

    # ---- auto caption ----
    def on_generate_captions(self):
        """12092026 Recognize the speech of the video and put it in the table (asks first if lines would be lost)."""
        if self.transcriber is not None:
            return
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return
        if not transcribe_service.is_model_ready():
            self.right_layout.source_block.auto_widget.refresh_model()
            self.log_message.emit(_("The speech model is missing: {path}").format(path=transcribe_service.default_model_dir()))
            return
        count = len(self.right_layout.source_block.lines())
        if count and QMessageBox.question(
                self, _("Auto caption"),
                _("The table has {count} lines. Replace them with the recognized speech?").format(count=count),
        ) != QMessageBox.StandardButton.Yes:
            return
        self.left_layout.video_player_widget.player.pause()
        auto = self.right_layout.source_block.auto_widget
        auto.set_running(True)
        self.right_layout.apply_button.setEnabled(False)
        self.right_layout.lbl_progress_status.setText(_("Recognizing speech..."))
        worker = TranscribeWorker(self.current_video_path, hint=auto.hint())
        worker.log_signal.connect(self.log_message.emit)
        worker.progress.connect(auto.set_progress)
        worker.finished_signal.connect(self.on_transcribe_finished)
        self.transcriber = worker
        worker.start()

    def cancel_transcription(self):
        if self.transcriber is not None:
            self.transcriber.cancel()
            self.log_message.emit(_("Cancelling the speech recognition..."))

    def on_transcribe_finished(self, success, result):
        auto = self.right_layout.source_block.auto_widget
        auto.set_running(False)
        self.right_layout.apply_button.setEnabled(True)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        worker = self.transcriber
        if worker is not None:
            worker.wait()
            worker.deleteLater()
            self.transcriber = None
        if not success:
            self.log_message.emit(_("Auto caption failed: {error}").format(error=result))
            return
        self._show_selected = True
        self.default_style = self.right_layout.style_block.style()  # the new lines start with the look on screen
        self.right_layout.source_block.set_lines(result, 0)
        self.log_message.emit(_("Auto caption made {count} lines. Check them, then burn the subtitles.").format(count=len(result)))

    # ---- speech model ----
    def offer_model_download(self):
        """12102026 Download the speech model when Auto caption is used without it."""
        if self.download_dialog is not None or transcribe_service.is_model_ready():
            self.right_layout.source_block.auto_widget.refresh_model()
            return
        self.download_dialog = ModelDownloadDialog(self)
        self.download_dialog.finished.connect(self.on_download_closed)
        self.download_dialog.open()
        self.download_dialog.start()

    def on_download_closed(self, result):
        dialog, self.download_dialog = self.download_dialog, None
        if dialog is not None:
            dialog.deleteLater()
        self.right_layout.source_block.auto_widget.refresh_model()
        if result == ModelDownloadDialog.DialogCode.Accepted:
            self.log_message.emit(_("The speech model is ready. Click Generate captions."))
        else:
            self.log_message.emit(_("Auto caption cannot be used without the speech model."))

    def abort_model_download(self):
        if self.download_dialog is not None:
            self.download_dialog.abort()

    # ---- video ----
    def load_player(self, file_path):
        self.left_layout.video_player_widget.load_video(file_path)
        return self.left_layout.video_player_widget.player

    def set_video_path(self, file_path):
        self.current_video_path = file_path
        self.left_layout.video_source_widget.set_video_path(file_path)
        self.refresh_preview()

    def update_time_label(self, *_args):
        player = self.left_layout.video_player_widget.player
        controls = self.left_layout.player_controls_widget
        if player.duration() > 0:
            controls.slider_timeline.blockSignals(True)
            controls.slider_timeline.setRange(0, player.duration())
            controls.slider_timeline.setValue(player.position())
            controls.slider_timeline.blockSignals(False)
        controls.lbl_time.setText(get_formatted_time_str(player.position(), player.duration()))

    def terminate(self):
        self.log_message.emit(_("Terminating Subtitle Tab..."))
        self.abort_model_download()
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait()
        if self.transcriber and self.transcriber.isRunning():
            self.transcriber.cancel()
            self.transcriber.wait()
        self.left_layout.video_player_widget.player.stop()

    def cancel(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.log_message.emit(_("Subtitle operation cancelled."))
        self.cancel_transcription()

    def reset_ui(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait()
            self.worker = None
        if self.transcriber and self.transcriber.isRunning():
            self.transcriber.cancel()
            self.transcriber.wait()
        self.transcriber = None
        self.current_video_path = None
        self._hide_previews()
        self.default_style = subtitle_service.SubtitleStyle()
        self.left_layout.reset_ui()
        self._loading = True  # clearing the table is not an edit to save
        self._show_selected = False
        try:
            self._save_timer.stop()
            self.right_layout.reset_ui()
        finally:
            self._loading = False
