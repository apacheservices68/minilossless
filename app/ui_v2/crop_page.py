# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Crop page of the v2 interface.

It is CropVideoTab with a new constructor: the crop logic (overlay, spin boxes, rulers, CropWorker) is the v1
code, unchanged. The preview is the window's shared video widget placed in the v1 VideoContainer, which gives it the
exact frame of the picture so the crop overlay lines up with it.
"""
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtCore import QSizeF
from PyQt6.QtGui import QTransform
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import (
    QFrame, QGraphicsScene, QGraphicsView, QGridLayout, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget,
)

from app.core.control import KeyboardSeekController, KeyboardVolumeController
from app.core.i18n import _
from app.ui.components.crop.crop_overlay_widget import CropOverlayWidget
from app.ui.components.crop.crop_video_tab import CropVideoTab
from app.ui.components.crop.right_layout_widget import RightLayoutWidget
from app.ui_v2.cut_panels import SourceBarV2
from app.ui_v2.graphics_player import player_controls
from app.ui_v2.label_button import LabelButton
from app.ui_v2.ruler_v2 import RulerV2
from app.ui_v2.widgets import ActionBar, Panel
from app.ui_v2.zoom import VideoContainerV2

RIGHT_WIDTH = 300


class _CropPlayerView:
    """
    Stands in for v1's CropVideoPlayerWidget: the same player attributes, on the shared engine.
    A QVideoWidget is a native surface that draws over the crop overlay, so while this page is open the shared player
    draws into a QGraphicsVideoItem (as v1 does) and goes back to the video widget when another page opens.
    """

    def __init__(self, engine):
        self.engine = engine
        self.player = engine.player
        self.audio_output = engine.audio_output
        self.container = None  # set by the page
        self.overlay = None  # set by the page: its resolution is the display size of the video
        self.scene = QGraphicsScene()
        self.video_item = QGraphicsVideoItem()
        # Exact display size, so aspect keeping is off (same reason as v1)
        self.video_item.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)
        self.scene.addItem(self.video_item)
        self.view = QGraphicsView(self.scene)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setStyleSheet("QGraphicsView { background: black; border: none; }")
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def load_video(self, path):
        self.engine.load(path)

    def fit_in_view(self):
        """Size the item to the display size and scale it exactly to the view, so it lines up with the overlay."""
        if self.overlay is not None and self.overlay.video_width > 1 and self.overlay.video_height > 1:
            self.video_item.setPos(0, 0)
            self.video_item.setSize(QSizeF(self.overlay.video_width, self.overlay.video_height))
        rect = self.video_item.boundingRect()
        if rect.isEmpty():
            return
        self.scene.setSceneRect(rect)
        self.view.setTransform(QTransform.fromScale(
            self.view.width() / rect.width(), self.view.height() / rect.height()))

    def reset_player(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.engine.forget()

    def claim(self):
        """This page is open: the shared player draws into the graphics item."""
        self.engine.player.setVideoOutput(self.video_item)
        self.view.show()
        self.container.set_actual_size(self.engine.actual_size)  # places the picture, which also calls fit_in_view


class RightLayoutV2(RightLayoutWidget):
    """
    12222026 The same spin boxes, buttons and log slot as v1's RightLayoutWidget, without its nested group boxes: one panel
    for the crop box, then the action bar and the log at the bottom, as on the other pages.
    """

    def init_ui(self):
        self.pos_x_spinbox, self.pos_y_spinbox = QSpinBox(), QSpinBox()
        self.width_spinbox, self.height_spinbox = QSpinBox(), QSpinBox()
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(3)
        fields = ((_("Pos X"), self.pos_x_spinbox), (_("Pos Y"), self.pos_y_spinbox),
                  (_("Width"), self.width_spinbox), (_("Height"), self.height_spinbox))
        for index, (text, field) in enumerate(fields):
            row, column = index // 2 * 2, index % 2
            label = QLabel(text)
            label.setObjectName("muted")
            grid.addWidget(label, row, column)
            grid.addWidget(field, row + 1, column)
            grid.setColumnStretch(column, 1)
        self.reset_button = LabelButton("↩️", _("Reset"))
        panel = Panel(_("Crop area"))
        panel.body.addLayout(grid)
        panel.body.addWidget(self.reset_button)

        self.process_button = LabelButton("✂️", _("Process Crop Video"))
        self.action_bar = ActionBar(self.process_button)
        self.log_slot = QVBoxLayout()  # the Global Log Console is moved here while this page is open
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(6)
        self.main_layout.addWidget(panel)
        self.main_layout.addStretch(1)
        self.main_layout.addWidget(self.action_bar)
        self.main_layout.addLayout(self.log_slot)
        self.setFixedWidth(RIGHT_WIDTH)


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
        self.video_source_widget = SourceBarV2(self, compact=True)
        self.video_source_widget.file_selected.connect(self.main_window.set_active_video)
        self.video_source_widget.close_requested.connect(self.main_window.close_video)
        centre.addWidget(self.video_source_widget)

        self.h_ruler = RulerV2(Qt.Orientation.Horizontal)
        self.v_ruler = RulerV2(Qt.Orientation.Vertical)
        self.overlay_widget = CropOverlayWidget()
        self.video_player_widget = _CropPlayerView(self.main_window.engine)
        self.video_player_widget.overlay = self.overlay_widget
        self.player_view = self.video_player_widget  # the window calls claim() when this page opens
        self.video_container = VideoContainerV2(
            self.video_player_widget.view, self.overlay_widget, self.h_ruler, self.v_ruler
        )
        self.video_player_widget.container = self.video_container
        self.video_container.video_resized.connect(self.video_player_widget.fit_in_view)
        centre.addWidget(self.video_container, 1)

        self.player_controls = player_controls(self.main_window.engine)
        centre.addWidget(self.player_controls)
        root.addLayout(centre, 1)

        # ----- right column: crop box, export, log -----
        self.right_layout = RightLayoutV2()
        root.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def reset_ui(self):
        super().reset_ui()
        self.main_window.engine.forget()
