# Author: Banh Vinh (@apacheservices68)
"""
12212026 Preview of the pages that draw on the video (rotate / flip preview, subtitle preview): the v1 graphics view
and item, on the shared player. A QVideoWidget cannot be drawn over on a real machine, a graphics item can.
"""
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import QFrame, QGraphicsScene, QWidget

import app.ui.components.crop.player_control_widget as controls_module
from app.core.control import KeyboardSeekController
from app.core.i18n import _
from app.ui.components.crop.player_control_widget import PlayerControlsWidget
from app.ui.components.utils.video_player_widget import VideoPlayerWidget
from app.ui_v2.edited_frame import FrameView, visible_part
from app.ui_v2.label_button import label_buttons
from app.ui_v2.viewer_tools import SpeedButton, ZoomButton
from app.ui_v2.zoom import leave_actual_size, show_actual_size


class RotatePlayerView(VideoPlayerWidget):
    """The v1 preview widget (graphics view + item, rotate / flip) on the shared player instead of its own."""

    def __init__(self, engine, parent=None):
        QWidget.__init__(self, parent)
        self.engine = engine
        self.player = engine.player
        self.audio_output = engine.audio_output
        self.scene = QGraphicsScene(self)
        self.view = FrameView(self.scene)
        self.crop = None  # 12262026 see EditedFrame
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

    def show_crop(self, crop):
        if crop != self.crop:
            self.crop = crop
            self.scene.setSceneRect(visible_part(self.video_item, crop))
            self.fit_video_to_view()

    def fit_video_to_view(self):
        if self.crop is not None:  # v1 has just set the whole picture (a video was loaded)
            self.scene.setSceneRect(visible_part(self.video_item, self.crop))
        if self.engine.actual_size:
            show_actual_size(self.view)
        else:
            leave_actual_size(self.view)
            super().fit_video_to_view()

    def claim(self):
        """This page is open: the shared player draws into the graphics item."""
        self.engine.player.setVideoOutput(self.video_item)
        self.fit_video_to_view()  # 1:1 or fit may have been chosen on another page
        QTimer.singleShot(100, self._on_video_size_changed)  # the sink may not repeat a size it already knew


def player_controls(engine) -> PlayerControlsWidget:
    """12222026 The v1 row under the video (play, time, sound) with words; its tooltips name the Space key."""
    with label_buttons(controls_module):
        controls = PlayerControlsWidget()
    controls.btn_play_pause.set_states({"Play": ("▶️", _("Play (Space)")), "Pause": ("⏸️", _("Pause (Space)"))})
    row = controls.layout()
    controls.btn_speed, controls.btn_zoom = SpeedButton(engine), ZoomButton(engine)
    row.insertWidget(row.indexOf(controls.lbl_time) + 1, controls.btn_speed)
    row.insertWidget(row.indexOf(controls.lbl_time) + 2, controls.btn_zoom)
    return controls


class LeftHolder:
    """ResizeRotateTab reaches the player and the transport through self.left_layout."""

    def __init__(self, source, player_view, controls):
        self.video_source_widget = source
        self.video_player_widget = player_view
        self.player_controls_widget = controls

    def reset_ui(self):
        self.video_source_widget.set_video_path("")
        self.video_player_widget.reset_player()
        self.player_controls_widget.reset_ui()
