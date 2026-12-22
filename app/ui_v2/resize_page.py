# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Resize & Rotate page of the v2 interface.

It is ResizeRotateTab with a new constructor: rotate, resize, speed, periodic cut and stabilize are the v1 blocks and
v1 methods, unchanged. The preview draws the shared player into a graphics item (as v1 does) because the rotate and
flip preview is a transform of that item.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

import app.ui.components.utils.right_periodic_cut_block_widget as cut_module
import app.ui.components.utils.right_resize_block_widget as resize_module
import app.ui.components.utils.right_rotate_block_widget as rotate_module
import app.ui.components.utils.right_speed_block_widget as speed_module
import app.ui.components.utils.right_stabilize_block_widget as stabilize_module
from app.core.control import KeyboardVolumeController
from app.core.i18n import _
from app.ui.components.utils.resize_rotate_tab import ResizeRotateTab
from app.ui.components.utils.right_layout_widget import RightLayoutWidget
from app.ui.components.utils.right_periodic_cut_block_widget import RightPeriodicCutBlockWidget
from app.ui.components.utils.right_resize_block_widget import RightResizeBlockWidget
from app.ui.components.utils.right_rotate_block_widget import RightRotateBlockWidget
from app.ui.components.utils.right_speed_block_widget import RightSpeedBlockWidget
from app.ui.components.utils.right_stabilize_block_widget import RightStabilizeBlockWidget
from app.ui.components.utils.timeline_segment_overlay import TimelineSegmentOverlay
from app.ui_v2.cut_panels import SourceBarV2
from app.ui_v2.graphics_player import LeftHolder, RotatePlayerView, player_controls
from app.ui_v2.label_button import label_buttons, wordify_labels
from app.ui_v2.widgets import ActionBar, ToolSections, strip_group_titles

RIGHT_WIDTH = 360
BLOCK_MODULES = (rotate_module, resize_module, speed_module, cut_module, stabilize_module)


def stack_stabilize_block(block):
    """12212026 v1 puts the stabilize fields and button in one row, too wide once the icons are words: use a grid.
    The button goes to the action bar (12222026)."""
    strength, zoom = block.findChildren(QLabel)[:2]
    holder = QWidget()
    holder.setLayout(block.layout())  # drop the v1 row; the grid below takes the widgets back
    grid = QGridLayout(block)
    grid.setColumnStretch(1, 1)
    grid.addWidget(strength, 0, 0)
    grid.addWidget(block.cb_level, 0, 1)
    grid.addWidget(zoom, 1, 0)
    grid.addWidget(block.spin_zoom, 1, 1)
    holder.deleteLater()


class RightLayoutV2(RightLayoutWidget):
    """The same blocks and attributes as v1's RightLayoutWidget, one tool open at a time, in a column that scrolls."""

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
        # 12222026 The action bar shows the button of the tool opened or edited last
        self.action_bar = ActionBar()
        self.tools = ToolSections(self.action_bar)
        for block in (self.rotate_block, self.resize_block, self.speed_block, self.cut_block, self.stabilize_block):
            title = block.title()
            block.setTitle("")  # the block is itself the group box, which strip_group_titles does not reach
            strip_group_titles(block)
            wordify_labels(block)
            self.tools.add_tool(title, block, block.apply_button)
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

        self.lbl_progress_status = QLabel(_("Idle"))
        self.lbl_progress_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.log_slot = QVBoxLayout()  # the Global Log Console is moved here while this page is open
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(scroll, 1)
        self.action_bar.add_status(self.lbl_progress_status)
        layout.addWidget(self.action_bar)
        layout.addLayout(self.log_slot)
        self.setFixedWidth(RIGHT_WIDTH)


class ResizePageV2(ResizeRotateTab):
    def __init__(self, main_window, parent=None):
        # 12212026 Not ResizeRotateTab.__init__: it would build a player of its own
        QWidget.__init__(self, parent)
        self.main_window = main_window
        self.current_video_path = None
        self.previewed_rotation = "None"  # 12222026 what the viewer shows; part of the undo state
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
        source = SourceBarV2(self, compact=True)
        source.file_selected.connect(self.main_window.set_active_video)
        source.close_requested.connect(self.main_window.close_video)
        centre.addWidget(source)
        view = RotatePlayerView(self.main_window.engine)
        self.player_view = view  # the window calls claim() when this page opens
        centre.addWidget(view, 1)
        controls = player_controls(self.main_window.engine)
        centre.addWidget(controls)
        root.addLayout(centre, 1)
        self.left_layout = LeftHolder(source, view, controls)

        self.right_layout = RightLayoutV2()
        root.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot
        # 13122026 (v1) Preview of the periodic cut: the removed parts are dimmed on the timeline
        self.cut_overlay = TimelineSegmentOverlay(controls.slider_timeline)

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def on_preview_rotate(self, option):
        self.previewed_rotation = option
        super().on_preview_rotate(option)

    def reset_ui(self):
        self.previewed_rotation = "None"
        super().reset_ui()
        self.main_window.engine.forget()
