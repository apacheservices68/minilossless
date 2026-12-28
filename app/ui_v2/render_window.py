# Author: Banh Vinh (@apacheservices68)
"""
12262026 Project > Render: the edits of all pages in one file. Laid out as the Render window of Kdenlive (learned from,
not copied; docs/RENDER-DESIGN.md): the file, the format, what is rendered, more options, and a second tab with the jobs.
The export buttons of the pages stay as they are.
"""
import os
import shlex

from PyQt6.QtCore import QEvent, Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QTabWidget, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from app.core.i18n import _
from app.services import export_options, render_service
from app.services.export_options import H264, H265, HEIGHTS, HIGH, MEDIUM, PRESETS, SMALL, SOURCE, ExportOptions
from app.ui_v2 import render_edits
from app.ui_v2.export_settings import CUSTOM, preset_names
from app.ui_v2.output_names import dated_path
from app.ui_v2.render_queue import DONE, RUNNING, STATE_NAMES, RenderJob, RenderQueue

REFRESH_MS = 150
FORMAT_ROW = 26  # pixels, with the padding of the style sheet
TICK_MS = 1000


def clock(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"


class RenderWindow(QDialog):
    def __init__(self, window, queue: RenderQueue):
        super().__init__(window)
        self.main, self.queue = window, queue
        self.setWindowTitle(_("Render"))
        self.setMinimumSize(760, 600)
        self.suggested = ""  # the output name this window made; another one was typed by the user
        self.source = None
        self.info = None  # SourceInfo
        self.unticked = {}  # key -> the user's own choice for this video
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)  # 12282026 macOS paints it light grey, the names could not be read
        self.tabs.addTab(self.build_settings(), _("Render"))
        self.tabs.addTab(self.build_queue(), _("Job queue"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.addWidget(self.tabs)
        self._refresh = QTimer(self)
        self._refresh.setSingleShot(True)
        self._refresh.setInterval(REFRESH_MS)
        self._refresh.timeout.connect(self.refresh_summary)
        self._tick = QTimer(self)
        self._tick.setInterval(TICK_MS)
        self._tick.timeout.connect(self.refresh_jobs)
        queue.changed.connect(self.refresh_jobs)
        queue.progressed.connect(self.refresh_jobs)
        self.refresh_jobs()

    # ----- the first tab -----
    def build_settings(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 12, 4, 4)
        layout.setSpacing(10)

        self.txt_output = QLineEdit()
        self.btn_browse = QPushButton(_("Browse..."))
        self.btn_browse.clicked.connect(self.browse)
        row = QHBoxLayout()
        row.addWidget(QLabel(_("Output file")))
        row.addWidget(self.txt_output, 1)
        row.addWidget(self.btn_browse)
        layout.addLayout(row)

        # left: format; right: the edits
        self.lst_format = QListWidget()
        self.lst_format.setObjectName("render")
        for name, text in preset_names().items():
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.lst_format.addItem(item)
        self.lst_format.setFixedHeight(5 * FORMAT_ROW + 4)
        self.cb_quality, self.cb_codec, self.cb_height = QComboBox(), QComboBox(), QComboBox()
        for value, text in ((SOURCE, _("Original")), (HIGH, _("High")), (MEDIUM, _("Medium")), (SMALL, _("Small file"))):
            self.cb_quality.addItem(text, value)
        self.cb_codec.addItem(_("H.264 (plays everywhere)"), H264)
        self.cb_codec.addItem(_("H.265 (smaller file)"), H265)
        for height in HEIGHTS:
            self.cb_height.addItem(f"{height}p" if height else _("Original"), height)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.addRow(_("Quality"), self.cb_quality)
        form.addRow(_("Codec"), self.cb_codec)
        form.addRow(_("Resolution"), self.cb_height)
        left = QVBoxLayout()
        left.setSpacing(6)
        left.addWidget(self.title(_("Format")))
        left.addWidget(self.lst_format)
        left.addLayout(form)
        left.addStretch()
        self.lst_edits = QListWidget()
        self.lst_edits.setObjectName("render")
        right = QVBoxLayout()
        right.setSpacing(6)
        right.addWidget(self.title(_("Edits to put in the file, in this order")))
        right.addWidget(self.lst_edits, 1)
        columns = QHBoxLayout()
        columns.setSpacing(14)
        columns.addLayout(left, 2)
        columns.addLayout(right, 3)
        layout.addLayout(columns, 1)

        self.rb_whole, self.rb_segments = QRadioButton(_("Full video")), QRadioButton()
        self.rb_whole.setChecked(True)
        self.chk_more = QCheckBox(_("More options"))
        row = QHBoxLayout()
        row.setSpacing(18)
        row.addWidget(self.rb_whole)
        row.addWidget(self.rb_segments)
        row.addStretch()
        row.addWidget(self.chk_more)
        layout.addLayout(row)

        self.chk_audio, self.chk_metadata = QCheckBox(_("Render the sound")), QCheckBox(_("Keep the metadata"))
        self.chk_play, self.chk_folder = QCheckBox(_("Play after render")), QCheckBox(_("Open the folder after render"))
        self.chk_audio.setChecked(True)
        self.chk_metadata.setChecked(True)
        self.txt_command = QPlainTextEdit()
        self.txt_command.setReadOnly(True)
        self.txt_command.setFixedHeight(70)
        self.txt_command.setToolTip(_("The FFmpeg parameters, for information"))
        self.more = QWidget()
        box = QVBoxLayout(self.more)
        box.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.setSpacing(18)
        for check in (self.chk_audio, self.chk_metadata, self.chk_play, self.chk_folder):
            row.addWidget(check)
        row.addStretch()
        box.addLayout(row)
        box.addWidget(self.txt_command)
        self.more.hide()
        layout.addWidget(self.more)

        self.lbl_summary = QLabel()
        self.lbl_summary.setWordWrap(True)
        self.lbl_message = QLabel()
        self.lbl_message.setWordWrap(True)
        self.lbl_message.setObjectName("muted")
        layout.addWidget(self.lbl_summary)
        layout.addWidget(self.lbl_message)
        self.btn_render, self.btn_close = QPushButton(_("Render to file")), QPushButton(_("Close"))
        self.btn_render.setProperty("accent", True)
        self.btn_render.setDefault(True)
        self.btn_render.clicked.connect(self.render_to_file)
        self.btn_close.clicked.connect(self.close)
        row = QHBoxLayout()
        row.addWidget(self.btn_render)
        row.addStretch()
        row.addWidget(self.btn_close)
        layout.addLayout(row)

        self.lst_format.currentRowChanged.connect(self.on_format)
        for combo in (self.cb_quality, self.cb_codec, self.cb_height):
            combo.currentIndexChanged.connect(self.on_option)
        self.lst_edits.itemChanged.connect(self.on_edit_ticked)
        self.chk_more.toggled.connect(self.more.setVisible)
        for button in (self.rb_whole, self.chk_audio, self.chk_metadata, self.chk_more):
            button.toggled.connect(lambda _on: self._refresh.start())
        self.txt_output.textChanged.connect(lambda _text: self._refresh.start())
        self.show_options(export_options.DEFAULT)
        return page

    @staticmethod
    def title(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("panelTitle")
        label.setContentsMargins(0, 0, 0, 0)
        return label

    # ----- the second tab -----
    def build_queue(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 12, 4, 4)
        self.tree = QTreeWidget()
        self.tree.setObjectName("render")
        self.tree.setRootIsDecorated(False)
        self.tree.setHeaderLabels([_("File"), _("State"), _("Progress"), _("Time")])
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in ((1, 110), (2, 170), (3, 150)):
            header.resizeSection(column, width)
        self.tree.itemSelectionChanged.connect(self.refresh_job_buttons)
        self.tree.itemDoubleClicked.connect(lambda *_args: self.play_job())
        self.lbl_job = QLabel()
        self.lbl_job.setObjectName("muted")
        self.lbl_job.setWordWrap(True)
        self.lbl_job.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.btn_abort, self.btn_play = QPushButton(_("Abort job")), QPushButton(_("Play"))
        self.btn_folder, self.btn_clean = QPushButton(_("Open folder")), QPushButton(_("Clean up"))
        self.btn_clean.setToolTip(_("Take the finished jobs off the list. The files stay."))
        self.btn_abort.clicked.connect(self.abort_job)
        self.btn_play.clicked.connect(self.play_job)
        self.btn_folder.clicked.connect(self.open_job_folder)
        self.btn_clean.clicked.connect(self.queue.clean_up)
        row = QHBoxLayout()
        for button in (self.btn_abort, self.btn_play, self.btn_folder):
            row.addWidget(button)
        row.addStretch()
        row.addWidget(self.btn_clean)
        layout.addWidget(self.tree, 1)
        layout.addWidget(self.lbl_job)
        layout.addLayout(row)
        return page

    # ----- showing what is there now -----
    def open(self):
        """Not modal: the user can go on editing, and the list follows when this window gets the focus again."""
        self.refresh()
        self.show()
        self.raise_()
        self.activateWindow()

    def event(self, event):
        if event.type() == QEvent.Type.WindowActivate:
            self.refresh()
        return super().event(event)

    def refresh(self):
        source = self.main.selected_video_path
        if source != self.source:
            self.source, self.info, self.unticked, self.suggested = source, None, {}, ""
            self.rb_whole.setChecked(True)
            self.txt_output.clear()
        for widget in (self.btn_render, self.lst_edits, self.txt_output, self.btn_browse):
            widget.setEnabled(bool(source))
        self.fill_edits(render_edits.list_edits(self.main) if source else [])
        count = len(self.main.basic_tab.segments) if source else 0
        self.rb_segments.setText(_("Only the segments of the Cut page ({count})").format(count=count))
        self.rb_segments.setEnabled(bool(count))
        if not count:
            self.rb_whole.setChecked(True)
        if source and self.txt_output.text() == self.suggested and (
                not self.suggested or os.path.exists(self.suggested) or self.queue.writes_to(self.suggested)):
            self.suggest_name()
        self.refresh_summary()

    def suggest_name(self):
        extension = os.path.splitext(self.source)[1].lower()
        path = dated_path(self.source, "Render", extension if extension in render_service.EXTENSIONS else ".mp4")
        base, extension = os.path.splitext(path)
        number = 2
        while self.queue.writes_to(path):  # a waiting job has not made its file yet
            path, number = f"{base}_{number}{extension}", number + 1
        self.suggested = path
        self.txt_output.setText(path)

    def fill_edits(self, edits: list):
        self.lst_edits.blockSignals(True)
        self.lst_edits.clear()
        for edit in edits:
            item = QListWidgetItem(f"{edit.title}: {edit.summary}" if edit.summary else edit.title)
            item.setData(Qt.ItemDataRole.UserRole, edit.key)
            ticked = bool(edit.summary) and self.unticked.get(edit.key, edit.ticked)
            item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled if edit.summary
                          else Qt.ItemFlag.NoItemFlags)
            item.setCheckState(Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked)
            self.lst_edits.addItem(item)
        self.lst_edits.blockSignals(False)

    def on_edit_ticked(self, item):
        self.unticked[item.data(Qt.ItemDataRole.UserRole)] = item.checkState() == Qt.CheckState.Checked
        self._refresh.start()

    def ticked(self) -> set:
        items = (self.lst_edits.item(row) for row in range(self.lst_edits.count()))
        return {item.data(Qt.ItemDataRole.UserRole) for item in items if item.checkState() == Qt.CheckState.Checked}

    # ----- format -----
    def options(self) -> ExportOptions:
        return ExportOptions(self.cb_quality.currentData(), self.cb_codec.currentData(), self.cb_height.currentData())

    def show_options(self, options: ExportOptions):
        for combo, value in ((self.cb_quality, options.quality), (self.cb_codec, options.codec),
                             (self.cb_height, options.height)):
            combo.blockSignals(True)
            combo.setCurrentIndex(combo.findData(value))
            combo.blockSignals(False)
        self.on_option()

    def on_format(self, row: int):
        name = self.lst_format.item(row).data(Qt.ItemDataRole.UserRole)
        if name != CUSTOM:
            self.show_options(PRESETS[name])

    def on_option(self, *_args):
        name = export_options.preset_of(self.options())
        row = next(row for row in range(self.lst_format.count())
                   if self.lst_format.item(row).data(Qt.ItemDataRole.UserRole) == name)
        self.lst_format.blockSignals(True)
        self.lst_format.setCurrentRow(row)
        self.lst_format.blockSignals(False)
        if hasattr(self, "_refresh"):
            self._refresh.start()

    # ----- the plan -----
    def output_path(self) -> str:
        path = os.path.expanduser(self.txt_output.text().strip())
        if path and not os.path.isabs(path):
            path = os.path.join(os.path.dirname(self.source), path)
        if path and os.path.splitext(path)[1].lower() not in render_service.EXTENSIONS:
            path += ".mp4"
        return path

    def make_plan(self) -> render_service.RenderPlan:
        return render_edits.make_plan(self.main, self.ticked(), self.output_path(), self.options(),
                                      self.rb_segments.isChecked(), self.chk_audio.isChecked(), self.chk_metadata.isChecked())

    def refresh_summary(self):
        """Size and length of the file to come, and the parameters when they are shown."""
        self.lbl_message.clear()
        self.lbl_summary.clear()
        self.txt_command.clear()
        if not self.source:
            self.lbl_summary.setText(_("Please select a video file first."))
            return
        try:
            plan = self.make_plan()
            if self.info is None:
                self.info = render_service.probe(self.source)
            width, height = export_options.scaled(plan.geometry.output, plan.options.height)
            text = _("Result: {width} x {height}, {length}").format(
                width=width, height=height, length=clock(render_service.output_duration(plan, self.info)))
            if plan.only_cuts:
                text += ". " + _("Only segments to cut: the picture is not encoded again.")
            self.lbl_summary.setText(text)
            outside = render_edits.left_outside(self.main, plan)
            if outside:
                self.lbl_message.setText(_("{count} texts or pictures of the Watermark page lie outside the crop box and will not be seen.").format(count=outside))
            if self.chk_more.isChecked() and not plan.only_cuts:
                command = render_service.build_command(plan, self.info, render_service.layout_of(plan),
                                                       plan.output or "output.mp4", self.uses_gpu())
                self.txt_command.setPlainText(shlex.join(command[1:]))
        except Exception as error:  # an unreadable file, or subtitles with a mistake
            self.lbl_message.setText(str(error))

    def uses_gpu(self) -> bool:
        """What the start-up check found; asking again here could stop the window for seconds."""
        return bool(getattr(self.main, "nvenc_works", False))

    # ----- render -----
    def browse(self):
        path, _filter = QFileDialog.getSaveFileName(
            self, _("Output file"), self.output_path(), _("Video files") + " (*.mp4 *.mov *.mkv *.m4v)",
            options=QFileDialog.Option.DontConfirmOverwrite)  # render_to_file asks
        if path:
            self.txt_output.setText(path)

    def problem(self, plan) -> str:
        """Why it cannot start, or ""."""
        folder = os.path.dirname(plan.output)
        if not plan.output:
            return _("Please choose the output file.")
        if not os.path.isdir(folder):
            return _("The folder does not exist: {path}").format(path=folder)
        if not os.access(folder, os.W_OK):
            return _("The folder cannot be written to: {path}").format(path=folder)
        if os.path.isdir(plan.output):
            return _("This is a folder: {path}").format(path=plan.output)
        if os.path.exists(plan.output) and os.path.samefile(plan.output, plan.source):
            return _("The output file cannot be the video itself.")
        if self.queue.writes_to(plan.output):
            return _("Another job in the queue writes this file.")
        if self.rb_segments.isChecked() and not plan.segments:
            return _("There are no segments on the Cut page.")
        if not plan.segments and not plan.changes_anything:
            return _("Nothing to render: no edit is ticked, and the format is the one of the video.")
        return ""

    def render_to_file(self):
        try:
            plan = self.make_plan()
            problem = self.problem(plan)
        except (OSError, ValueError) as error:
            problem = str(error)
        if problem:
            self.lbl_message.setText(problem)
            return
        if os.path.exists(plan.output) and not self.main.ask_yes_no(
                _("Render"), _("The file exists already. Replace it?\n{path}").format(path=plan.output)):
            return
        self.main.project.flush()  # the project file keeps what is rendered
        self.queue.add(RenderJob(plan, self.chk_play.isChecked(), self.chk_folder.isChecked()))
        self.refresh()  # another name for the next one
        self.tabs.setCurrentIndex(1)
        self.tree.setCurrentItem(self.tree.topLevelItem(self.tree.topLevelItemCount() - 1))

    # ----- jobs -----
    def refresh_jobs(self, *_args):
        """The rows are made again only when the list is another one, so the selection stays."""
        jobs = self.queue.jobs
        if [self.tree.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) for i in range(self.tree.topLevelItemCount())] != jobs:
            chosen = self.chosen_job()
            self.tree.clear()
            for job in jobs:
                item = QTreeWidgetItem([os.path.basename(job.plan.output)])
                item.setToolTip(0, job.plan.output)
                item.setData(0, Qt.ItemDataRole.UserRole, job)
                self.tree.addTopLevelItem(item)
                bar = QProgressBar()
                self.tree.setItemWidget(item, 2, bar)
                if job is chosen:
                    self.tree.setCurrentItem(item)
        for i, job in enumerate(jobs):
            item = self.tree.topLevelItem(i)
            item.setText(1, STATE_NAMES[job.state]())
            self.tree.itemWidget(item, 2).setValue(job.percent)
            left = job.seconds_left()
            item.setText(3, _("{time} left").format(time=clock(left)) if left is not None
                         else clock(job.seconds()) if job.started is not None else "")
        waiting = sum(not job.is_over for job in jobs)
        self.tabs.setTabText(1, _("Job queue ({count})").format(count=waiting) if waiting else _("Job queue"))
        if self.queue.running is not None:
            self._tick.start()
        else:
            self._tick.stop()
        self.refresh_job_buttons()

    def chosen_job(self):
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None

    def refresh_job_buttons(self):
        job = self.chosen_job()
        self.btn_abort.setEnabled(job is not None and not job.is_over)
        self.btn_play.setEnabled(job is not None and job.state == DONE)
        self.btn_folder.setEnabled(job is not None)
        self.btn_clean.setEnabled(any(job.is_over for job in self.queue.jobs))
        self.lbl_job.setText(job.message if job is not None and job.state not in (DONE, RUNNING) else "")

    def abort_job(self):
        job = self.chosen_job()
        if job is None or job.is_over:
            return
        if job.state == RUNNING and not self.main.ask_yes_no(_("Render"), _("Stop this render? The unfinished file is removed.")):
            return
        if not job.is_over:  # it may have finished while the question was open
            self.queue.abort(job)

    def play_job(self):
        job = self.chosen_job()
        if job is not None and job.state == DONE:
            open_path(job.plan.output)

    def open_job_folder(self):
        job = self.chosen_job()
        if job is not None:
            open_path(os.path.dirname(job.plan.output))


def open_path(path: str):
    """With the program the system has for it."""
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def after_render(job: RenderJob):
    if job.state != DONE:
        return
    if job.play:
        open_path(job.plan.output)
    if job.open_folder:
        open_path(os.path.dirname(job.plan.output))
