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

import app.ui.components.utils.resize_rotate_tab as tab_module
import app.ui.components.utils.right_periodic_cut_block_widget as cut_module
import app.ui.components.utils.right_resize_block_widget as resize_module
import app.ui.components.utils.right_rotate_block_widget as rotate_module
import app.ui.components.utils.right_speed_block_widget as speed_module
import app.ui.components.utils.right_stabilize_block_widget as stabilize_module
from app.core.control import KeyboardVolumeController
from app.core.i18n import _
from app.services.color_service import ColorOptions, ColorWorker
from app.ui.components.utils.resize_rotate_tab import ResizeRotateTab
from app.ui.components.utils.right_layout_widget import RightLayoutWidget
from app.ui.components.utils.right_periodic_cut_block_widget import RightPeriodicCutBlockWidget
from app.ui.components.utils.right_resize_block_widget import RightResizeBlockWidget
from app.ui.components.utils.right_rotate_block_widget import RightRotateBlockWidget
from app.ui.components.utils.right_speed_block_widget import RightSpeedBlockWidget
from app.ui.components.utils.right_stabilize_block_widget import RightStabilizeBlockWidget
from app.ui.components.utils.timeline_segment_overlay import TimelineSegmentOverlay
from app.ui_v2.color_block import ColorBlock
from app.ui_v2.cut_panels import SourceBarV2
from app.ui_v2.graphics_player import LeftHolder, RotatePlayerView, player_controls
from app.ui_v2.label_button import label_buttons, wordify_labels
from app.ui_v2.output_names import dated_output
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
    """The same blocks and attributes as v1's RightLayoutWidget, and the colour tool, in a column that scrolls."""

    def __init__(self, engine):
        self.engine = engine
        super().__init__()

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
        self.color_block = ColorBlock(lambda: self.engine.player.position() / 1000)
        self.tools.add_tool(_("Colour & fade"), self.color_block, self.color_block.apply_button)
        self.share_lock()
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

    def share_lock(self):
        """12222026 Every v1 job locks and frees the stabilize block, so the colour tool, unknown to v1, goes with it."""
        lock_stabilize = self.stabilize_block.set_idle

        def set_idle(idle):
            lock_stabilize(idle)
            self.color_block.set_idle(idle)

        self.stabilize_block.set_idle = set_idle

    def set_idle(self, idle: bool):
        """All tools at once."""
        self.rotate_block.apply_button.setEnabled(idle)
        self.resize_block.apply_button.setEnabled(idle)
        for block in (self.speed_block, self.cut_block, self.stabilize_block):
            block.set_idle(idle)
        self.lbl_progress_status.setText(_("Idle") if idle else _("Processing..."))

    def reset_ui(self):
        super().reset_ui()
        self.color_block.reset_values()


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
        self.color_worker = None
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

        self.right_layout = RightLayoutV2(self.main_window.engine)
        root.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot
        # 13122026 (v1) Preview of the periodic cut: the removed parts are dimmed on the timeline
        self.cut_overlay = TimelineSegmentOverlay(controls.slider_timeline)

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def connect_signals(self):
        super().connect_signals()
        block = self.right_layout.color_block
        block.apply_button.clicked.connect(self.on_apply_color)
        # The timer of the block starts again with every change, so the picture is made when the video stands still
        self.main_window.engine.player.positionChanged.connect(block.refresh_later)

    def set_video_path(self, file_path):
        super().set_video_path(file_path)
        self.right_layout.color_block.set_video(file_path)

    # ----- export -----
    def on_apply_rotate(self, rotate_option):
        with dated_output(tab_module, "UtilWorker", "Rotate", self.current_video_path):
            super().on_apply_rotate(rotate_option)

    def on_apply_resize(self):
        with dated_output(tab_module, "UtilWorker", "Resize", self.current_video_path):
            super().on_apply_resize()

    # ----- colour and fade -----
    def on_apply_color(self):
        if self.color_worker is not None:
            return
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return
        options = self.right_layout.color_block.options()
        if options == ColorOptions():
            self.log_message.emit(_("Nothing to do: change a colour or set a fade first."))
            return
        self.left_layout.video_player_widget.player.pause()
        self.right_layout.set_idle(False)
        worker = self.color_worker = ColorWorker(self.current_video_path, options)
        worker.log_signal.connect(self.log_message.emit)
        worker.progress.connect(self.on_progress)
        worker.finished_signal.connect(self.on_color_finished)
        worker.start()

    def on_color_finished(self, success, result):
        worker, self.color_worker = self.color_worker, None
        if worker is None:
            return  # the page was reset meanwhile
        self.right_layout.set_idle(True)
        text = _("Process finished successfully! Output saved to: {result_msg}") if success else _(
            "Process failed: {result_msg}")
        self.log_message.emit(text.format(result_msg=result))
        worker.wait()  # the signal is emitted from inside run()
        source_path = worker.input_path
        worker.deleteLater()
        if success:
            self.video_processed.emit(source_path, [result])

    def on_preview_rotate(self, option):
        self.previewed_rotation = option
        super().on_preview_rotate(option)

    def reset_ui(self):
        self.previewed_rotation = "None"
        if self.color_worker is not None:
            self.color_worker.cancel()
            self.color_worker.wait()
            self.color_worker = None
        self.right_layout.color_block.stop()  # it may be reading the file
        self.right_layout.color_block.set_video("")
        super().reset_ui()
        self.main_window.engine.forget()
