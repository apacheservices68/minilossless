# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Resize & Rotate page of the v2 interface.

It is ResizeRotateTab with a new constructor: rotate, resize, speed, periodic cut and stabilize are the v1 blocks and
v1 methods, unchanged. The preview draws the shared player into a graphics item (as v1 does) because the rotate and
flip preview is a transform of that item.
"""
from PyQt6.QtCore import QSizeF, Qt, QTimer, QUrl
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import (
    QFrame, QGraphicsScene, QGraphicsView, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

import app.ui.components.crop.player_control_widget as controls_module
import app.ui.components.utils.right_periodic_cut_block_widget as cut_module
import app.ui.components.utils.right_resize_block_widget as resize_module
import app.ui.components.utils.right_rotate_block_widget as rotate_module
import app.ui.components.utils.right_speed_block_widget as speed_module
import app.ui.components.utils.right_stabilize_block_widget as stabilize_module
from PyQt6.QtWidgets import QLabel
from app.core.control import KeyboardSeekController, KeyboardVolumeController
from app.core.i18n import _
from app.ui.components.crop.player_control_widget import PlayerControlsWidget
from app.ui.components.utils.resize_rotate_tab import ResizeRotateTab
from app.ui.components.utils.right_layout_widget import RightLayoutWidget
from app.ui.components.utils.right_periodic_cut_block_widget import RightPeriodicCutBlockWidget
from app.ui.components.utils.right_resize_block_widget import RightResizeBlockWidget
from app.ui.components.utils.right_rotate_block_widget import RightRotateBlockWidget
from app.ui.components.utils.right_speed_block_widget import RightSpeedBlockWidget
from app.ui.components.utils.right_stabilize_block_widget import RightStabilizeBlockWidget
from app.ui.components.utils.timeline_segment_overlay import TimelineSegmentOverlay
from app.ui.components.utils.video_player_widget import VideoPlayerWidget
from app.ui_v2.cut_panels import SourcePanelV2
from app.ui_v2.label_button import label_buttons, wordify_labels
from app.ui_v2.widgets import Panel, strip_group_titles

RIGHT_WIDTH = 360
BLOCK_MODULES = (rotate_module, resize_module, speed_module, cut_module, stabilize_module, controls_module)


class RotatePlayerView(VideoPlayerWidget):
    """The v1 preview widget (graphics view + item, rotate / flip) on the shared player instead of its own."""

    def __init__(self, engine, parent=None):
        QWidget.__init__(self, parent)
        self.engine = engine
        self.player = engine.player
        self.audio_output = engine.audio_output
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setStyleSheet("QGraphicsView { background: black; border: none; }")
        self.video_item = QGraphicsVideoItem()
        # Exact display size, so aspect keeping is off (same reason as v1)
        self.video_item.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)
        self.scene.addItem(self.video_item)
        self.video_item.videoSink().videoSizeChanged.connect(self._on_video_size_changed)
        self.init_ui()
        self.seek_controller = KeyboardSeekController(self.player, self)

    def load_video(self, file_path):
        self.engine.load(file_path)

    def reset_player(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.engine.forget()
        self.apply_rotation_and_flip("None")

    def terminate(self):
        """Nothing to release: the player belongs to the window."""

    def claim(self):
        """This page is open: the shared player draws into the graphics item."""
        self.engine.player.setVideoOutput(self.video_item)
        QTimer.singleShot(100, self._on_video_size_changed)  # the sink may not repeat a size it already knew


class _LeftHolder:
    """ResizeRotateTab reaches the player and the transport through self.left_layout."""

    def __init__(self, source, player_view, controls):
        self.video_source_widget = source
        self.video_player_widget = player_view
        self.player_controls_widget = controls

    def reset_ui(self):
        self.video_source_widget.set_video_path("")
        self.video_player_widget.reset_player()
        self.player_controls_widget.reset_ui()


def stack_stabilize_block(block):
    """12212026 v1 puts the stabilize fields and button in one row, too wide once the icons are words: use a grid."""
    strength, zoom = block.findChildren(QLabel)[:2]
    holder = QWidget()
    holder.setLayout(block.layout())  # drop the v1 row; the grid below takes the widgets back
    grid = QGridLayout(block)
    grid.setColumnStretch(1, 1)
    grid.addWidget(strength, 0, 0)
    grid.addWidget(block.cb_level, 0, 1)
    grid.addWidget(zoom, 1, 0)
    grid.addWidget(block.spin_zoom, 1, 1)
    grid.addWidget(block.apply_button, 2, 0, 1, 2, Qt.AlignmentFlag.AlignRight)
    holder.deleteLater()


class RightLayoutV2(RightLayoutWidget):
    """The same blocks and attributes as v1's RightLayoutWidget, each in a Panel, in a column that scrolls."""

    def init_ui(self):
        with label_buttons(*BLOCK_MODULES):
            self.rotate_block = RightRotateBlockWidget()
            self.resize_block = RightResizeBlockWidget()
            self.speed_block = RightSpeedBlockWidget()
            self.cut_block = RightPeriodicCutBlockWidget()
            self.stabilize_block = RightStabilizeBlockWidget()
        stack_stabilize_block(self.stabilize_block)
        self.cut_block.apply_button.setText(_("Cut"))  # v1 shows scissors, which the Crop button also uses
        inner = QVBoxLayout()
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(6)
        for block in (self.rotate_block, self.resize_block, self.speed_block, self.cut_block, self.stabilize_block):
            title = block.title()
            block.setTitle("")  # the block is itself the group box, which strip_group_titles does not reach
            strip_group_titles(block)
            wordify_labels(block)
            inner.addWidget(Panel(title, block))
        inner.addStretch()
        content = QWidget()
        content.setLayout(inner)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        self.options_scroll = scroll

        self.lbl_progress_status = QLabel(_("Idle"))
        self.lbl_progress_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.log_slot = QVBoxLayout()  # the Global Log Console is moved here while this page is open
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(scroll, 1)
        layout.addWidget(self.lbl_progress_status)
        layout.addLayout(self.log_slot)
        self.setFixedWidth(RIGHT_WIDTH)


class ResizePageV2(ResizeRotateTab):
    def __init__(self, main_window, parent=None):
        # 12212026 Not ResizeRotateTab.__init__: it would build a player of its own
        QWidget.__init__(self, parent)
        self.main_window = main_window
        self.current_video_path = None
        self.worker = None
        self.speed_worker = None
        self.cut_worker = None
        self.stabilize_worker = None
        self.init_ui()
        self.connect_signals()
        self.volume_controller = KeyboardVolumeController(
            self.left_layout.video_player_widget.player, self,
            self.left_layout.player_controls_widget.slider_volume
        )

    def init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        centre = QVBoxLayout()
        centre.setSpacing(6)
        source = SourcePanelV2(self, compact=True)
        source.file_selected.connect(self.main_window.set_active_video)
        source.close_requested.connect(self.main_window.close_video)
        centre.addWidget(Panel(_("Source"), source))
        view = RotatePlayerView(self.main_window.engine)
        self.player_view = view  # the window calls claim() when this page opens
        centre.addWidget(view, 1)
        with label_buttons(controls_module):
            controls = PlayerControlsWidget()
        centre.addWidget(controls)
        root.addLayout(centre, 1)
        self.left_layout = _LeftHolder(source, view, controls)

        self.right_layout = RightLayoutV2()
        root.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot
        # 13122026 (v1) Preview of the periodic cut: the removed parts are dimmed on the timeline
        self.cut_overlay = TimelineSegmentOverlay(controls.slider_timeline)

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def reset_ui(self):
        super().reset_ui()
        self.main_window.engine.forget()
