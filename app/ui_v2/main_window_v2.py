# Author: Banh Vinh (@apacheservices68)
"""
12212026 Main window of the v2 interface.

It builds the same tabs, workers and project handling as the v1 window (MainWindow.init_ui), then replaces only the
frame around them: a menu bar, a page bar at the bottom instead of the tab bar, and a status bar. The tab widget stays
as the page stack, so LazyPlayers, the log console and the job list keep working without any change in v1.
"""
import os
from contextlib import ExitStack, contextmanager

from PyQt6.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractSpinBox, QApplication, QButtonGroup, QHBoxLayout, QLabel, QMessageBox, QPushButton, QSizePolicy, QSlider, QToolButton,
    QVBoxLayout, QWidget,
)

from app.core import recent_files
from app.core.i18n import _
from app.services import update_service
import app.ui.main_window as main_window_module
from app.ui.main_window import MainWindow
from app.ui_v2 import launcher, theme
from app.ui_v2.audio_page import AudioPageV2
from app.ui_v2.crop_page import CropPageV2
from app.ui_v2.cut_page import CutPageV2
from app.ui_v2.resize_page import ResizePageV2
from app.ui_v2.subtitle_page import SubtitlePageV2
from app.ui_v2.watermark_page import WatermarkPageV2
from app.ui_v2.edited_frame import EditedFrame
from app.ui_v2.export_settings import ExportSettings
from app.ui_v2.keyframes_page import KeyframesPageV2
from app.ui_v2.page_commands import page_commands
from app.ui_v2.page_undo import make_undo
from app.ui_v2.project_state import EditorState
from app.ui_v2.render_queue import RenderQueue
from app.ui_v2.render_window import RenderWindow, after_render
from app.ui_v2.seek_slider import click_to_seek
from app.ui_v2.shared_player import PlayerEngine
from app.ui_v2.widgets import ActionBar, Reveal, escape_mnemonic
from app.ui_v2.window_drop import WindowDrop, is_subtitle

LOG_HEIGHT = 110  # of the text, when the console is open


def page_titles() -> list:
    """12212026 Same order as the v1 tabs (MainWindow.init_ui), so the page index is the tab index."""
    return [_("Cut"), _("Watermark & AI"), _("Audio"), _("Crop"), _("Resize & Rotate"), _("Subtitle"), _("Keyframes")]


# 12212026 Pages already redesigned: name used in app.ui.main_window -> v2 class
V2_PAGES = {"BasicCutTab": CutPageV2, "AudioProcessingTab": AudioPageV2, "CropVideoTab": CropPageV2,
            "ResizeRotateTab": ResizePageV2, "SubtitleTab": SubtitlePageV2,
            "AdvanceWatermarkTab": WatermarkPageV2,
            "KeyframeTab": KeyframesPageV2}


class MainWindowV2(MainWindow):
    switch_to_classic = pyqtSignal()  # 12212026 The launcher restarts the app in v1 when this is emitted

    def init_ui(self):
        self._held_merges = []  # 12272026 joined while a question about running jobs was open
        # 12212026 One player for the window; each v2 page shows it through its own PlayerViewV2
        self.engine = PlayerEngine(self)
        # v1 init_ui makes the tabs by these class names: swap in the v2 pages while it runs, then put them back
        originals = {name: getattr(main_window_module, name) for name in V2_PAGES}
        for name, page_class in V2_PAGES.items():
            setattr(main_window_module, name, page_class)
        try:
            super().init_ui()
        finally:
            for name, original in originals.items():
                setattr(main_window_module, name, original)
        self.basic_tab.waveform_loader.loaded.connect(self.audio_tab.segment_timeline.set_waveform)
        self.add_export_buttons()
        self.setWindowTitle(_("Mini LosslessCut v2"))
        self.setStyleSheet(theme.stylesheet())
        self.tabs.tabBar().hide()
        corner = self.tabs.cornerWidget()
        if corner is not None:
            corner.hide()  # 12212026 Language and Clear Cache are in the menu bar now

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.build_page_bar())
        self.setCentralWidget(container)

        # 12212026 Look of the log console and its size in the v2 window only
        self.log_output.setObjectName("log")
        self.log_group.setObjectName("logGroup")
        self.add_log_buttons()
        self.make_log_drawer()
        main_window_module._output_warning_relay().message.connect(self.show_problem)
        self.enable_click_seek()
        self.enable_player_keys()
        self.page_undo = make_undo(self)
        self.project = EditorState(self)
        self.edited_frame = EditedFrame(self, (self.advance_tab, self.keyframe_tab, self.subtitle_tab))
        self.edited_frame.changed.connect(self.subtitle_tab.refresh_preview)
        self.render_queue = RenderQueue(self)
        self.render_queue.log.connect(self.log)
        self.render_queue.finished.connect(after_render)
        self.render_window = None  # made when it is opened first
        self.nvenc_works = False
        self.build_menu_bar()
        self.build_status_bar()
        self.tabs.currentChanged.connect(self.on_page_changed)
        self.engine.zoom_changed.connect(lambda _actual: self.claim_player(self.tabs.currentIndex()))
        self.claim_player(self.tabs.currentIndex())
        self.file_drop = WindowDrop(self)
        self.file_drop.accepts = lambda path: bool(self.selected_video_path) or not is_subtitle(path)
        self.file_drop.dropped.connect(self.open_dropped_file)

    def add_export_buttons(self):
        """12222026 On the pages that encode the picture; Cut and Audio copy it."""
        self.export_settings = ExportSettings(self)
        for page in (self.advance_tab, self.crop_tab, self.resize_tab, self.subtitle_tab, self.keyframe_tab):
            bar = page.findChild(ActionBar)
            bar.add_side_button(self.export_settings.make_button())

    def enable_click_seek(self):
        """12212026 A click on any time or volume slider jumps to the clicked point (a plain slider only pages)."""
        for slider in self.findChildren(QSlider):
            owner = slider.parentWidget()
            if owner is not None and slider in (getattr(owner, "slider_timeline", None),
                                                getattr(owner, "slider_volume", None)):
                click_to_seek(slider)

    def enable_player_keys(self):
        """
        12222026 The keys of the player, the same on every page. Space plays or pauses and does nothing else: as a
        shortcut it comes before the button or checkbox that has the focus, which would otherwise be pressed. As in mpv,
        ] and [ change the speed; I and O set the start and the end of a segment, as in other editors (v1 uses [ and ]
        for that). A text field still gets all of them as text.
        """
        engine = self.engine
        self.player_keys = {
            Qt.Key.Key_Space: self.toggle_play_pause,
            Qt.Key.Key_BracketRight: lambda: engine.set_speed(engine.speed + engine.SPEED_STEP),
            Qt.Key.Key_BracketLeft: lambda: engine.set_speed(engine.speed - engine.SPEED_STEP),
            Qt.Key.Key_I: lambda: self.set_mark("btn_set_start"),
            Qt.Key.Key_O: lambda: self.set_mark("btn_set_end"),
        }
        for key, action in self.player_keys.items():
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(key in (Qt.Key.Key_BracketLeft, Qt.Key.Key_BracketRight))  # hold to go on
            shortcut.activated.connect(action)
        for box in self.findChildren(QAbstractSpinBox):
            box.installEventFilter(self)

    def eventFilter(self, watched, event):
        """12222026 A number box claims these keys as text it can never accept: leave them to the shortcuts."""
        if (event.type() == QEvent.Type.ShortcutOverride and event.key() in self.player_keys
                and not event.modifiers() and isinstance(watched, QAbstractSpinBox)):
            event.ignore()
            return True
        return super().eventFilter(watched, event)

    def set_mark(self, button_name: str):
        """Press "Set start" or "Set end" of the open page; a page without segments has none."""
        button = getattr(self.tabs.currentWidget().player_view, button_name, None)
        if button is not None:
            button.click()

    def play_button(self) -> QPushButton:
        """The Play button of the open page."""
        page = self.tabs.currentWidget()
        for owner in (page.player_view, getattr(page, "player_controls", None),
                      getattr(getattr(page, "left_layout", None), "player_controls_widget", None)):
            if hasattr(owner, "btn_play_pause"):
                return owner.btn_play_pause
        raise AttributeError(f"no Play button on {type(page).__name__}")

    def toggle_play_pause(self):
        self.play_button().click()  # the v1 slot of that page does the work

    def add_log_buttons(self):
        """12212026 Copy and Clear under the log, as in the design."""
        copy_button = QPushButton(_("Copy"))
        clear_button = QPushButton(_("Clear"))
        copy_button.setToolTip(_("Copy the log to the clipboard"))
        clear_button.setToolTip(_("Clear the log"))
        copy_button.clicked.connect(self.copy_log)
        clear_button.clicked.connect(self.log_output.clear)
        self.log_buttons = QWidget()
        row = QHBoxLayout(self.log_buttons)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch()
        row.addWidget(copy_button)
        row.addWidget(clear_button)
        self.log_group.layout().addWidget(self.log_buttons)
        self.log_copy_button, self.log_clear_button = copy_button, clear_button

    def make_log_drawer(self):
        """
        12222026 The console starts as one row at the bottom of the column and opens on a click (or View > Log console):
        on a small screen it took the room of the settings. The status bar always shows the latest line.
        """
        self.log_group.setTitle("")
        self.log_group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.log_header = QToolButton()
        self.log_header.setObjectName("sectionHeader")
        self.log_header.setText(_("Log console"))
        self.log_header.setCheckable(True)
        self.log_header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.log_header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.log_output.setFixedHeight(LOG_HEIGHT)
        layout = self.log_group.layout()
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(4)
        layout.insertWidget(0, self.log_header)
        log_body = QWidget()
        log_body.setObjectName("clear")
        body = QVBoxLayout(log_body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(4)
        body.addWidget(self.log_output)
        body.addWidget(self.log_buttons)
        self.log_reveal = Reveal(log_body)
        layout.addWidget(self.log_reveal)
        self.log_header.toggled.connect(self.open_log)
        self.open_log(False)

    def open_log(self, opened: bool):
        self.log_header.setChecked(opened)
        self.log_header.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        self.log_reveal.set_open(opened)
        if hasattr(self, "act_log"):
            self.act_log.setChecked(opened)
        if opened:  # show the end, where the news is
            bar = self.log_output.verticalScrollBar()
            QTimer.singleShot(0, lambda: bar.setValue(bar.maximum()))

    def show_problem(self, _message: str):
        """12272026 A warning must be seen: the log opens (the message itself is written there by `log`)."""
        self.open_log(True)

    def copy_log(self):
        QApplication.clipboard().setText(self.log_output.toPlainText())

    def running_jobs(self):
        """12222026 With the jobs v1 does not count: those of the tools only v2 has, and the volume change."""
        workers = (self.crop_tab.follow.worker, self.resize_tab.color_worker, self.audio_tab.denoise_worker,
                   self.audio_tab.volume_worker, self.render_queue.worker,
                   # 12272026 Left out before: the app closed on them without a question
                   self.resize_tab.stabilize_worker, self.subtitle_tab.transcriber)
        return super().running_jobs() + [worker for worker in workers if worker is not None and worker.isRunning()]

    def close_video(self):
        if self.may_stop_jobs(self.confirm_close_video):
            super().close_video()

    def set_active_video(self, video_path):
        """12272026 Another video takes the place of this one and cancels its jobs, so ask first, as Ctrl+W does."""
        if self.may_stop_jobs(self.confirm_open_other):
            super().set_active_video(video_path)

    def may_stop_jobs(self, question) -> bool:
        """12272026 True when no job of this video runs or the user agrees. The render queue goes on without the video."""
        if not any(worker is not self.render_queue.worker for worker in self.running_jobs()):
            return True
        self._quitting = True  # a job that ends while the question is open must not open its result
        confirmed = question()
        self._quitting = False
        held, self._held_results = self._held_results, []
        if confirmed:
            self._held_merges = []
            return True
        for result in held:
            self.handle_processed_video(*result)
        self.open_held_merges()
        return False

    def handle_merged_videos(self, source_paths, output_path):
        if self._quitting:
            self._held_merges.append((source_paths, output_path))
        else:
            super().handle_merged_videos(source_paths, output_path)

    def open_held_merges(self):
        """12272026 Joined while a question was open, and the user stayed."""
        held, self._held_merges = self._held_merges, []
        for merged in held:
            self.handle_merged_videos(*merged)

    def confirm_open_other(self) -> bool:
        return self.ask_yes_no(_("Processing in Progress"),
                               _("A video is still being processed.\nCancel it and open the other video?"))

    def confirm_close_video(self) -> bool:
        return self.ask_yes_no(_("Processing in Progress"),
                               _("A video is still being processed.\nCancel it and close the video?"))

    def closeEvent(self, event):
        self.project.flush()
        super().closeEvent(event)
        if event.isAccepted():
            self.render_queue.close()
            self.resize_tab.right_layout.color_block.stop()
        else:
            self.open_held_merges()

    def open_render(self):
        """12262026 Project > Render: the edits of all pages in one file."""
        if self.render_window is None:
            self.render_window = RenderWindow(self, self.render_queue)
        self.render_window.open()

    # ----- files dropped on the window, files opened before -----
    def showEvent(self, event):
        super().showEvent(event)
        self.file_drop.watch()

    def open_dropped_file(self, path: str):
        """12222026 A video is opened as with the Open button; subtitles go to the table of the Subtitle page."""
        if not is_subtitle(path):
            self.set_active_video(path)
            return
        self.tabs.setCurrentWidget(self.subtitle_tab)
        source = self.subtitle_tab.right_layout.source_block
        source.radio_file.setChecked(True)
        source.load_file(path)

    def fill_recent_menu(self):
        self.recent_menu.clear()
        files = recent_files.load()
        for number, path in enumerate(files, start=1):
            text = f"{number}. {escape_mnemonic(os.path.basename(path))}"
            self.add_action(self.recent_menu, text, lambda p=path: self.open_recent(p)).setToolTip(path)
        if files:
            self.recent_menu.addSeparator()
            self.add_action(self.recent_menu, _("Clear this list"), self.clear_recent)
        self.recent_menu.setEnabled(bool(files))

    def open_recent(self, path: str):
        if os.path.isfile(path):
            self.set_active_video(path)
            return
        self.log(_("The file is no longer there: {path}").format(path=path))
        recent_files.remove(path)
        self.fill_recent_menu()

    def clear_recent(self):
        recent_files.clear()
        self.fill_recent_menu()

    # ----- undo: opening or closing a video is not a step, and there is nothing to undo after it -----
    @contextmanager
    def fresh_undo(self):
        with ExitStack() as stack:
            for undo in self.page_undo:
                stack.enter_context(undo.quiet())
            yield
        for undo in self.page_undo:
            undo.reset()
        self.edited_frame.refresh()

    # ----- page bar -----
    def build_page_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("pageBar")
        bar.setStyleSheet(
            f"#pageBar {{ background: {theme.COLORS['bar']}; border-top: 1px solid {theme.COLORS['border']}; }}"
            f"#pageBar QPushButton {{ background: transparent; border: none; border-top: 2px solid transparent;"
            f" border-radius: 0; padding: 8px 4px; color: {theme.COLORS['muted']}; font-weight: 500; }}"
            f"#pageBar QPushButton:hover {{ color: {theme.COLORS['text']}; }}"
            f"#pageBar QPushButton:checked {{ color: white; border-top-color: {theme.COLORS['accent']};"
            f" background: {theme.COLORS['panel']}; }}")
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.page_group = QButtonGroup(self)
        self.page_group.setExclusive(True)
        self.page_buttons = []
        for index, title in enumerate(page_titles()):
            button = QPushButton(escape_mnemonic(title))
            button.setCheckable(True)
            button.setFlat(True)
            button.clicked.connect(lambda _checked, i=index: self.tabs.setCurrentIndex(i))
            self.page_group.addButton(button, index)
            row.addWidget(button, 1)
            self.page_buttons.append(button)
        self.page_buttons[self.tabs.currentIndex()].setChecked(True)
        return bar

    def claim_player(self, index: int):
        """12212026 The page that is open shows the shared video; a v1 page (no player_view) keeps its own player."""
        view = getattr(self.tabs.widget(index), "player_view", None)
        if view is not None:
            view.claim()

    def on_page_changed(self, index: int):
        self.edited_frame.refresh()
        self.claim_player(index)
        self.file_drop.watch()
        self.page_buttons[index].setChecked(True)
        if hasattr(self, "page_actions"):
            self.page_actions[index].setChecked(True)
            self.refresh_edit_menu(index)

    def refresh_edit_menu(self, index: int):
        """12212026 Show the commands of the open page. Without a video they stay grey, as the v1 buttons do."""
        self.edit_menu.clear()
        for command in self.commands[index]:
            if command.separator_before:
                self.edit_menu.addSeparator()
            text = f"{command.text}\t{command.hint}" if command.hint else command.text
            action = self.add_action(self.edit_menu, text, command.run)
            action.setEnabled(bool(self.selected_video_path))
        self.edit_menu.menuAction().setVisible(bool(self.commands[index]))

    # ----- menu bar -----
    def build_menu_bar(self):
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu(_("File"))
        self.act_open = self.add_action(file_menu, _("Open video..."), self.basic_tab.open_video)
        self.recent_menu = file_menu.addMenu(_("Open recent"))
        self.recent_menu.setToolTipsVisible(True)  # the full path
        self.fill_recent_menu()
        self.act_close = self.add_action(file_menu, _("Close video"), self.close_video, "Ctrl+W")
        file_menu.addSeparator()
        self.act_export = self.add_action(file_menu, _("Export segments"), self.basic_tab.export_segments_action)
        file_menu.addSeparator()
        self.add_action(file_menu, _("Exit"), self.close)

        # 12212026 The Edit menu changes with the page; it is filled by refresh_edit_menu
        self.edit_menu = menu_bar.addMenu(_("Edit"))
        self.commands = page_commands(self)

        view_menu = menu_bar.addMenu(_("View"))
        self.page_actions = []
        group = QActionGroup(self)
        for index, title in enumerate(page_titles()):
            action = view_menu.addAction(escape_mnemonic(title))
            action.setCheckable(True)
            action.setActionGroup(group)
            action.triggered.connect(lambda _checked, i=index: self.tabs.setCurrentIndex(i))
            self.page_actions.append(action)
        self.page_actions[self.tabs.currentIndex()].setChecked(True)
        self.refresh_edit_menu(self.tabs.currentIndex())
        view_menu.addSeparator()
        zoom_group = QActionGroup(self)
        self.act_fit, self.act_actual_size = view_menu.addAction(_("Fit to the window")), view_menu.addAction(
            _("Actual size (1:1)"))
        for action, actual in ((self.act_fit, False), (self.act_actual_size, True)):
            action.setCheckable(True)
            action.setActionGroup(zoom_group)
            action.setChecked(actual == self.engine.actual_size)
            action.triggered.connect(lambda _checked, value=actual: self.engine.set_actual_size(value))
        self.engine.zoom_changed.connect(
            lambda actual: (self.act_actual_size if actual else self.act_fit).setChecked(True))
        self.act_show_crop = view_menu.addAction(_("Show the cropped picture on the other pages"))
        self.act_show_crop.setCheckable(True)
        self.act_show_crop.setChecked(self.edited_frame.enabled)
        self.act_show_crop.toggled.connect(self.edited_frame.set_enabled)
        view_menu.addSeparator()
        self.act_log = view_menu.addAction(_("Log console"))
        self.act_log.setCheckable(True)
        self.act_log.setChecked(self.log_header.isChecked())
        self.act_log.toggled.connect(self.open_log)

        project_menu = menu_bar.addMenu(_("Project"))
        self.act_render = self.add_action(project_menu, _("Render..."), self.open_render, "Ctrl+Return")

        tools_menu = menu_bar.addMenu(_("Tools"))
        self.add_action(tools_menu, _("Watermark (re-encode)"), self.basic_tab.watermark_video_action)
        self.add_action(tools_menu, _("Merge videos..."), self.basic_tab.merge_videos_action)
        self.add_action(tools_menu, _("Remove silence"), self.basic_tab.remove_silence_action)
        self.add_action(tools_menu, _("Capture frame"), self.basic_tab.take_snapshot_action)
        tools_menu.addSeparator()
        self.add_action(tools_menu, _("Clear cache"), self.clear_cache)

        # 12212026 The v1 language menu is reused as it is: same actions, same restart question
        self.language_menu.setTitle(_("Language"))
        menu_bar.addMenu(self.language_menu)

        help_menu = menu_bar.addMenu(_("Help"))
        self.add_action(help_menu, _("Keyboard shortcuts"), self.show_shortcuts)
        self.act_updates = help_menu.addAction(_("Tell me about new versions"))
        self.act_updates.setToolTip(_("Asks the download page once a day. Nothing is downloaded."))
        self.act_updates.setCheckable(True)
        self.act_updates.setChecked(update_service.is_enabled())
        self.act_updates.toggled.connect(self.set_update_check)
        help_menu.setToolTipsVisible(True)
        if launcher.V1_ENABLED:
            help_menu.addSeparator()
            self.add_action(help_menu, _("Switch to classic UI (v1)"), self.switch_to_classic.emit)

    @staticmethod
    def add_action(menu, text, slot, shortcut=None) -> QAction:
        action = menu.addAction(text)
        if shortcut:
            action.setShortcut(shortcut)
        action.triggered.connect(lambda _checked=False: slot())
        return action

    def show_shortcuts(self):
        """12212026 Only the keys that really work (MainWindow.keyPressEvent, enable_player_keys, KeyframeTab)."""
        rows = [("Space", _("Play / pause (every page)")), ("]", _("Faster by 0.1 (up to 10x)")), ("[", _("Slower by 0.1 (down to 0.2x)")),
                ("I", _("Set start (Cut, Audio)")), ("O", _("Set end (Cut, Audio)")), ("Ctrl + Z / Cmd + Z", _("Undo the last change of the page")),
                ("Ctrl + Shift + Z / Cmd + Shift + Z", _("Redo")),
                ("Ctrl + Enter / Cmd + Return", _("Render the edits of all pages into one file")),
                ("Ctrl + W / Cmd + W", _("Close the current video"))]
        text = "\n".join(f"{keys}    {what}" for keys, what in rows)
        QMessageBox.information(self, _("Keyboard shortcuts"), text)

    # ----- status bar -----
    def build_status_bar(self):
        self.lbl_state = QLabel(_("Idle"))
        self.lbl_hardware = QLabel("")  # FFmpeg and NVENC, filled by start_hardware_probe
        self.lbl_hardware.setObjectName("dim")
        self.lbl_update = QLabel("")  # 12222026 A newer version, with a link to its page
        self.lbl_update.setOpenExternalLinks(True)
        self.lbl_update.hide()
        self.statusBar().addPermanentWidget(self.lbl_update)
        self.statusBar().addPermanentWidget(self.lbl_hardware)
        self.statusBar().addPermanentWidget(self.lbl_state)
        self.statusBar().showMessage(_("Ready"))

    def start_update_check(self):
        """12222026 Ask for a newer version in the background. Started by the launcher, so no test goes online."""
        import threading
        result = self._update_result = {}
        threading.Thread(target=lambda: result.update(version=update_service.check()), daemon=True).start()
        timer = self._update_timer = QTimer(self)
        timer.setInterval(500)
        timer.timeout.connect(self._poll_update)
        timer.start()

    def _poll_update(self):
        """12272026 A method and not a nested function: Qt forgets it together with the window."""
        if "version" in self._update_result:
            self._update_timer.stop()
            self.show_update(self._update_result["version"])

    def show_update(self, version: str):
        shown = bool(version) and self.act_updates.isChecked()
        if shown:
            text = _("Version {version} is available").format(version=version)
            self.lbl_update.setText(f'<a style="color:{theme.COLORS["accent"]}" '
                                    f'href="{update_service.RELEASES_PAGE}">{text}</a>')
        self.lbl_update.setVisible(shown)

    def set_update_check(self, enabled: bool):
        update_service.set_enabled(enabled)
        if enabled:
            self.start_update_check()
        else:
            self.lbl_update.hide()

    def start_hardware_probe(self):
        """
        12222026 Show whether FFmpeg is found and whether NVENC really works. The NVENC test runs FFmpeg for up to
        15 s, so it runs in a background thread; a timer picks the answer up. Started by the launcher, not by the
        constructor, so a window made in a test does not run FFmpeg.
        """
        import threading
        from app.core.ffmpeg_resolver import get_ffmpeg_path
        from app.core.helpers import check_cuda_support
        result = self._hardware_result = {}

        def probe():
            result["ffmpeg"] = bool(get_ffmpeg_path())
            result["nvenc"] = check_cuda_support()

        self.lbl_hardware.setText(_("FFmpeg ... | NVENC ..."))
        threading.Thread(target=probe, daemon=True).start()
        timer = self._hardware_timer = QTimer(self)
        timer.setInterval(500)
        timer.timeout.connect(self._poll_hardware)
        timer.start()

    def _poll_hardware(self):
        if "nvenc" in self._hardware_result:
            self._hardware_timer.stop()
            self.show_hardware(self._hardware_result["ffmpeg"], self._hardware_result["nvenc"])

    def show_hardware(self, ffmpeg: bool, nvenc: bool):
        self.nvenc_works = nvenc
        self.lbl_hardware.setText(_("FFmpeg {ffmpeg} | NVENC {nvenc}").format(
            ffmpeg="OK" if ffmpeg else _("not found"), nvenc="OK" if nvenc else _("not available")))

    def log(self, message: str):
        super().log(message)
        first_line = message.strip().splitlines()[0] if message.strip() else ""
        self.statusBar().showMessage(first_line)

    def _load_video(self, video_path, restore_project=True):
        with self.fresh_undo():
            super()._load_video(video_path, restore_project)
            if not restore_project:
                self.project.start()
        recent_files.add(video_path)
        self.fill_recent_menu()
        self.refresh_edit_menu(self.tabs.currentIndex())  # 12212026 A video is open: the commands can be used

    # ----- 12262026 the project file also keeps the pages that v1 does not save -----
    def editor_state(self) -> dict:
        return self.project.read()

    def load_project_state(self, video_path):
        self.project.start()
        super().load_project_state(video_path)
        self._is_loading_project = True
        try:
            self.project.restore(video_path)
        finally:
            self._is_loading_project = False

    def reset_workspace(self):
        self.project.flush()
        with self.fresh_undo():
            super().reset_workspace()
        self.engine.forget()
        if hasattr(self, "page_actions"):
            self.refresh_edit_menu(self.tabs.currentIndex())
