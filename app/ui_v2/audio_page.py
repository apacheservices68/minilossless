# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Audio page of the v2 interface.

It is AudioProcessingTab with a new constructor: every action (smart mute export, volume, loudness, audio fix,
segments) is the v1 method, unchanged. The v1 widgets (segments, mute controls, volume, audio fix) are reused as
they are, with text buttons instead of emoji buttons, and the player is this page's view of the shared player.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

import app.ui.components.audio.audio_fix_widget as audio_fix_module
import app.ui.components.audio.audio_processing_tab as tab_module
import app.ui.components.audio.mute_control_widget as mute_module
import app.ui.components.audio.segment_manager_widget as segment_module
import app.ui.components.audio.volume_widget as volume_module
from app.core.i18n import _
from app.services.denoise_service import DenoiseWorker
from app.ui.components.audio.audio_fix_widget import AudioFixWidget
from app.ui.components.audio.audio_processing_tab import AudioProcessingTab
from app.ui.components.audio.mute_control_widget import MuteControlWidget
from app.ui.components.audio.segment_manager_widget import SegmentManagerWidget
from app.ui.components.audio.volume_widget import VolumeWidget
from app.ui_v2.cut_panels import SourcePanelV2
from app.ui_v2.label_button import label_buttons
from app.ui_v2.mute_panel import arrange_mute_controls, clear_background
from app.ui_v2.output_names import dated_output
from app.ui_v2.shared_player import PlayerViewV2
from app.ui_v2.waveform_timeline import WaveformTimeline
from app.ui_v2.widgets import ActionBar, Panel, ToolSections, strip_group_titles, tighten

LEFT_WIDTH = 340
RIGHT_WIDTH = 396


class _PlayerHolder:
    """AudioProcessingTab reaches its player as self.left_widget.video_player."""

    def __init__(self, view):
        self.video_player = view


class AudioPageV2(AudioProcessingTab):
    def __init__(self, main_window=None, parent=None):
        # 12212026 Not AudioProcessingTab.__init__: it would build the v1 layout and a player of its own
        QWidget.__init__(self, parent)
        self.main_window = main_window
        self.setObjectName("AudioProcessingTab")
        self.video_path = None
        self.volume_worker = None
        self.loudness_worker = None
        self.audio_fix_worker = None
        self.denoise_worker = None

        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        with label_buttons(segment_module, mute_module, volume_module, audio_fix_module):
            self.segment_manager = SegmentManagerWidget()
            self.mute_controls = MuteControlWidget()
            self.volume = VolumeWidget()
            self.audio_fix = AudioFixWidget()
        for widget in (self.segment_manager, self.mute_controls, self.volume, self.audio_fix):
            strip_group_titles(widget)
        arrange_mute_controls(self.mute_controls)
        clear_background(*(row for row in self.audio_fix.findChildren(QWidget) if type(row) is QWidget))
        # 12212026 The loudness list would otherwise set the minimum width of the whole column to its longest entry
        self.volume.cb_target.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.volume.cb_target.setMinimumContentsLength(10)

        # ----- left column: source, segments -----
        self.video_source_widget = SourcePanelV2(self, compact=True)
        self.video_source_widget.file_selected.connect(main_window.set_active_video)
        self.video_source_widget.close_requested.connect(main_window.close_video)
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(6)
        left.addWidget(Panel(_("Source"), self.video_source_widget))
        left.addWidget(Panel(_("Segments Manager"), tighten(self.segment_manager)))
        left.addStretch()
        left_box = QWidget()
        left_box.setFixedWidth(LEFT_WIDTH)
        left_box.setLayout(left)
        root.addWidget(left_box)

        # ----- centre: this page's view of the shared player -----
        view = PlayerViewV2(main_window.engine)
        self.player_view = view
        self.left_widget = _PlayerHolder(view)
        self.segment_timeline = WaveformTimeline()
        view.use_timeline(self.segment_timeline)
        player_panel = QFrame()
        player_panel.setObjectName("panel")
        QVBoxLayout(player_panel).setContentsMargins(0, 0, 0, 0)
        player_panel.layout().addWidget(view)
        root.addWidget(player_panel, 1)

        # ----- right column: mute, volume, audio fix, log -----
        inner = QVBoxLayout()
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(6)
        # 12222026 The action bar shows the button of the tool opened or edited last
        self.action_bar = ActionBar()
        self.tools = ToolSections(self.action_bar)
        self.tools.add_tool(_("Mute / Audio Controls"), self.padded(self.mute_controls), self.mute_controls.export_button)
        self.tools.add_tool(_("Volume (dB)"), self.padded(self.volume), self.volume.btn_run)
        loudness = QLabel(_("Target loudness for the normalisation"))
        loudness.setObjectName("muted")
        loudness.setWordWrap(True)
        self.tools.add_tool(_("Loudness"), self.padded(loudness, self.volume.cb_target), self.volume.btn_normalize)
        self.tools.add_tool(_("Audio Fix (prevent gif)"), self.padded(self.audio_fix), self.audio_fix.btn_run)
        self.make_denoise_tool()
        inner.addWidget(self.tools)
        inner.addStretch()
        content = QWidget()
        content.setLayout(inner)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        self.options_scroll = scroll
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(6)
        right.addWidget(scroll, 1)
        right.addWidget(self.action_bar)
        self.log_slot = QVBoxLayout()  # the Global Log Console is moved here while this page is open
        right.addLayout(self.log_slot)
        right_box = QWidget()
        right_box.setFixedWidth(RIGHT_WIDTH)
        right_box.setLayout(right)
        root.addWidget(right_box)

        self.connect_signals()

    # ----- noise reduction (v2 only) -----
    def make_denoise_tool(self):
        self.cb_denoise = QComboBox()
        for text, level in ((_("Light"), "light"), (_("Medium"), "medium"), (_("Strong"), "strong")):
            self.cb_denoise.addItem(text, level)
        self.cb_denoise.setCurrentIndex(1)
        note = QLabel(_("Takes out a steady noise such as a fan, an air conditioner or hiss. The noise is measured in "
                        "the quiet moments, so it works best on speech. The picture is not changed."))
        note.setObjectName("muted")
        note.setWordWrap(True)
        self.btn_denoise = QPushButton(_("Remove noise"))
        self.btn_denoise.setToolTip(_("Save a new video with less noise"))
        self.btn_denoise.clicked.connect(self.start_denoise)
        self.tools.add_tool(_("Noise reduction"), self.padded(note, self.cb_denoise), self.btn_denoise)

    def start_export(self):
        with dated_output(tab_module, "AudioWorker", "SmartMute", self.video_path):
            super().start_export()

    def start_denoise(self):
        if self.denoise_worker is not None:
            return
        if not self.video_path:
            self.log_message.emit(_("No video file loaded."))
            return
        worker = self.denoise_worker = DenoiseWorker(self.video_path, self.cb_denoise.currentData())
        worker.log_signal.connect(self.log_message)
        worker.progress.connect(lambda percent: self.btn_denoise.setText(f"{percent}%"))
        worker.finished_signal.connect(self.on_denoise_finished)
        self.btn_denoise.setEnabled(False)
        self.btn_denoise.setText(_("Working..."))
        worker.start()

    def free_denoise_button(self):
        self.btn_denoise.setEnabled(True)
        self.btn_denoise.setText(_("Remove noise"))

    def on_denoise_finished(self, success, result):
        worker, self.denoise_worker = self.denoise_worker, None
        if worker is None:
            return  # the page was reset meanwhile
        self.free_denoise_button()
        worker.wait()  # the signal is emitted from inside run()
        if not success:
            self.log_message.emit(_("ERROR: Noise reduction failed: {error}").format(error=result))
            return
        self.log_message.emit(_("SUCCESS: Video saved to: {path}").format(path=result))
        self.video_processed.emit(worker.video_path, [result])

    def reset_ui(self):
        if self.denoise_worker is not None:
            self.denoise_worker.cancel()
            self.denoise_worker.wait()
            self.denoise_worker = None
        self.free_denoise_button()
        self.cb_denoise.setCurrentIndex(1)
        super().reset_ui()

    @staticmethod
    def padded(*widgets) -> QWidget:
        """12222026 The content of a tool section, with the margins of a panel."""
        box = QWidget()
        box.setObjectName("clear")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(12, 8, 12, 10)
        layout.setSpacing(6)
        for widget in widgets:
            layout.addWidget(widget)
        return box

    def load_player(self, video_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(video_path) else None
