# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Audio page of the v2 interface.

It is AudioProcessingTab with a new constructor: every action (smart mute export, volume, loudness, audio fix,
segments) is the v1 method, unchanged. The v1 widgets (segments, mute controls, volume, audio fix) are reused as
they are, with text buttons instead of emoji buttons, and the player is this page's view of the shared player.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

import app.ui.components.audio.audio_fix_widget as audio_fix_module
import app.ui.components.audio.mute_control_widget as mute_module
import app.ui.components.audio.segment_manager_widget as segment_module
import app.ui.components.audio.volume_widget as volume_module
from app.core.i18n import _
from app.ui.components.audio.audio_fix_widget import AudioFixWidget
from app.ui.components.audio.audio_processing_tab import AudioProcessingTab
from app.ui.components.audio.mute_control_widget import MuteControlWidget
from app.ui.components.audio.segment_manager_widget import SegmentManagerWidget
from app.ui.components.audio.volume_widget import VolumeWidget
from app.ui.components.segment_timeline_widget import SegmentTimelineWidget
from app.ui_v2.cut_panels import SourcePanelV2
from app.ui_v2.label_button import label_buttons
from app.ui_v2.shared_player import PlayerViewV2
from app.ui_v2.widgets import Panel, strip_group_titles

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
        left.addWidget(Panel(_("Segments Manager"), self.segment_manager))
        left.addStretch()
        left_box = QWidget()
        left_box.setFixedWidth(LEFT_WIDTH)
        left_box.setLayout(left)
        root.addWidget(left_box)

        # ----- centre: this page's view of the shared player -----
        view = PlayerViewV2(main_window.engine)
        self.player_view = view
        self.left_widget = _PlayerHolder(view)
        self.segment_timeline = SegmentTimelineWidget()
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
        inner.addWidget(Panel(_("Mute / Audio Controls"), self.mute_controls))
        inner.addWidget(Panel(_("Volume (dB) and Loudness"), self.volume))
        inner.addWidget(Panel(_("Audio Fix (prevent gif)"), self.audio_fix))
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
        self.log_slot = QVBoxLayout()  # the Global Log Console is moved here while this page is open
        right.addLayout(self.log_slot)
        right_box = QWidget()
        right_box.setFixedWidth(RIGHT_WIDTH)
        right_box.setLayout(right)
        root.addWidget(right_box)

        self.connect_signals()

    def load_player(self, video_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(video_path) else None
