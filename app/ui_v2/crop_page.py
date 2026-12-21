# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Crop page of the v2 interface.

It is CropVideoTab with a new constructor: the crop logic (overlay, spin boxes, rulers, CropWorker) is the v1
code, unchanged. The preview is the window's shared video widget placed in the v1 VideoContainer, which gives it the
exact frame of the picture so the crop overlay lines up with it.
"""
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

import app.ui.components.crop.player_control_widget as controls_module
import app.ui.components.crop.right_layout_widget as right_module
from app.core.control import KeyboardSeekController, KeyboardVolumeController
from app.core.i18n import N_, _
from app.ui.components.crop.crop_overlay_widget import CropOverlayWidget
from app.ui.components.crop.crop_video_tab import CropVideoTab
from app.ui.components.crop.player_control_widget import PlayerControlsWidget
from app.ui.components.crop.right_layout_widget import RightLayoutWidget
from app.ui.components.crop.ruler_widget import RulerWidget
from app.ui.components.crop.video_container import VideoContainer
from app.ui_v2.cut_panels import SourcePanelV2
from app.ui_v2.label_button import label_buttons
from app.ui_v2.widgets import Panel

RIGHT_WIDTH = 300
# 12212026 The emoji labels of the spin boxes, as words
FIELD_WORDS = {"➡️": N_("X"), "⬇️": N_("Y"), "↔️": N_("Width"), "↕️": N_("Height")}


class _CropPlayerView:
    """Stands in for v1's CropVideoPlayerWidget: the same player attributes, but on the shared engine."""

    def __init__(self, engine, container):
        self.engine = engine
        self.container = container
        self.player = engine.player
        self.audio_output = engine.audio_output

    def load_video(self, path):
        self.engine.load(path)

    def fit_in_view(self):
        """The shared video widget is sized by the container; there is no graphics view to fit."""

    def reset_player(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.engine.forget()

    def claim(self):
        """Put the shared video in the preview frame, stretched to it (the container keeps the true ratio)."""
        video = self.engine.video_widget
        video.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)
        if video.parentWidget() is not self.container:
            video.setParent(self.container)
        video.show()
        self.container.overlay_widget.raise_()
        self.container._update_player_layout()


class CropPageV2(CropVideoTab):
    def __init__(self, main_window, parent=None):
        # 12212026 Not CropVideoTab.__init__: it would build a player of its own
        QWidget.__init__(self, parent)
        self.main_window = main_window
        self.overlay_widget = None
        self.current_video_path = None
        self.crop_worker = None
        self.bitrate = None
        self.init_ui()
        self.connect_signals()
        self.seek_controller = KeyboardSeekController(self.video_player_widget.player, self)
        self.volume_controller = KeyboardVolumeController(
            self.video_player_widget.player, self, self.player_controls.slider_volume
        )

    def init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        # ----- centre: source, rulers + video + overlay, transport -----
        centre = QVBoxLayout()
        centre.setSpacing(6)
        self.video_source_widget = SourcePanelV2(self, compact=True)
        self.video_source_widget.file_selected.connect(self.main_window.set_active_video)
        self.video_source_widget.close_requested.connect(self.main_window.close_video)
        centre.addWidget(Panel(_("Source"), self.video_source_widget))

        self.h_ruler = RulerWidget(Qt.Orientation.Horizontal)
        self.v_ruler = RulerWidget(Qt.Orientation.Vertical)
        self.overlay_widget = CropOverlayWidget()
        self.video_container = VideoContainer(
            self.main_window.engine.video_widget, self.overlay_widget, self.h_ruler, self.v_ruler
        )
        self.video_player_widget = _CropPlayerView(self.main_window.engine, self.video_container)
        self.player_view = self.video_player_widget  # the window calls claim() when this page opens
        centre.addWidget(self.video_container, 1)

        with label_buttons(controls_module):
            self.player_controls = PlayerControlsWidget()
        centre.addWidget(self.player_controls)
        root.addLayout(centre, 1)

        # ----- right column: crop box, export, log -----
        with label_buttons(right_module):
            self.right_layout = RightLayoutWidget()
        self.right_layout.setFixedWidth(RIGHT_WIDTH)
        # 12212026 The groups keep their natural height; the log takes the rest of the column
        for group in (self.right_layout.controls_group, self.right_layout.process_group):
            group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.right_layout.main_layout.setStretch(2, 0)  # the log has its own height limit
        self.right_layout.main_layout.addStretch(1)
        for label in self.right_layout.findChildren(QLabel):
            if label.text() in FIELD_WORDS:
                label.setText(_(FIELD_WORDS[label.text()]))
        root.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def reset_ui(self):
        super().reset_ui()
        self.main_window.engine.forget()
