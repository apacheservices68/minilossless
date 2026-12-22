# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Crop page of the v2 interface.

It is CropVideoTab with a new constructor: the crop logic (overlay, spin boxes, rulers, CropWorker) is the v1
code, unchanged. The preview is the window's shared video widget placed in the v1 VideoContainer, which gives it the
exact frame of the picture so the crop overlay lines up with it.
"""
import os

from PyQt6.QtCore import QCoreApplication, QRect, QSizeF, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QTransform
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import (
    QButtonGroup, QFrame, QGraphicsScene, QGraphicsView, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox,
    QVBoxLayout, QWidget,
)

import app.ui.components.crop.crop_video_tab as tab_module
from app.core.control import KeyboardSeekController, KeyboardVolumeController
from app.core.i18n import _
from app.services.black_bars_service import BlackBarsWorker
from app.services.crop_follow_service import output_path
from app.services.crop_follow_worker import CropFollowWorker
from app.ui.components.crop.crop_video_tab import CropVideoTab
from app.ui.components.crop.right_layout_widget import RightLayoutWidget
from app.ui_v2 import crop_geometry as geometry
from app.ui_v2.crop_follow import CropFollow
from app.ui_v2.crop_overlay_v2 import CropOverlayV2
from app.ui_v2.crop_preview import CropPreview
from app.ui_v2.cut_panels import SourceBarV2
from app.ui_v2.graphics_player import player_controls
from app.ui_v2.label_button import LabelButton
from app.ui_v2.output_names import dated_output, dated_path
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
    12222026 The same spin boxes, buttons and log slot as v1's RightLayoutWidget, without its nested group boxes: a panel
    for the crop box (numbers, ratio, place, black bars), a live picture of the result, then the action bar and the log.
    """

    def __init__(self, scene, parent=None):
        self.preview_scene = scene  # init_ui needs it, and the v1 constructor calls init_ui
        super().__init__(parent)

    @staticmethod
    def button_row(entries, checkable=False) -> tuple:
        """A row of small equal buttons from (key, text, tooltip); returns (layout, {key: button})."""
        row, buttons = QHBoxLayout(), {}
        row.setSpacing(4)
        for key, text, tooltip in entries:
            button = QPushButton(text)
            button.setToolTip(tooltip)
            button.setProperty("small", True)
            button.setCheckable(checkable)
            row.addWidget(button, 1)
            buttons[key] = button
        return row, buttons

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
            field.setKeyboardTracking(False)  # a half-typed number must not move the other fields
        self.reset_button = LabelButton("↩️", _("Reset"))
        panel = Panel(_("Crop area"))
        panel.body.addLayout(grid)
        ratio_tip = _("Keep the crop box at this ratio, also while it is dragged")
        ratios, self.ratio_buttons = self.button_row(
            [(name, _("Free") if name == "free" else name, _("Any shape") if name == "free" else ratio_tip)
             for name in geometry.RATIOS], checkable=True)
        self.ratio_group = QButtonGroup(self)
        for button in self.ratio_buttons.values():
            self.ratio_group.addButton(button)
        self.ratio_buttons["free"].setChecked(True)
        panel.body.addLayout(ratios)
        first, self.place_buttons = self.button_row([
            ("left", _("Left"), _("Move the box to the left edge")),
            ("center", _("Center"), _("Move the box to the middle of the picture")),
            ("right", _("Right"), _("Move the box to the right edge"))])
        second, more = self.button_row([
            ("top", _("Top"), _("Move the box to the top edge")),
            ("largest", _("Largest"), _("Make the box as large as the picture allows")),
            ("bottom", _("Bottom"), _("Move the box to the bottom edge"))])
        self.place_buttons.update(more)
        panel.body.addLayout(first)
        panel.body.addLayout(second)
        self.bars_button = QPushButton(_("Find black bars"))
        self.bars_button.setToolTip(_("Look for black bars around the video and fit the box to the picture inside them"))
        last = QHBoxLayout()
        last.setSpacing(4)
        self.follow_button = QPushButton(_("Follow face"))
        self.follow_button.setCheckable(True)
        self.follow_button.setToolTip(
            _("Move the crop box with the face, through the whole video. It follows the face nearest to the box."))
        for button, share in ((self.follow_button, 4), (self.bars_button, 4), (self.reset_button, 3)):
            button.setProperty("small", True)
            last.addWidget(button, share)
        panel.body.addLayout(last)
        self.preview = CropPreview(self.preview_scene)
        preview_panel = Panel(_("Result"), self.preview)

        self.process_button = LabelButton("✂️", _("Process Crop Video"))
        self.action_bar = ActionBar(self.process_button)
        self.log_slot = QVBoxLayout()  # the Global Log Console is moved here while this page is open
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(6)
        self.main_layout.addWidget(panel)
        self.main_layout.addWidget(preview_panel, 1)
        self.main_layout.addWidget(self.action_bar)
        self.main_layout.addLayout(self.log_slot)
        self.setFixedWidth(RIGHT_WIDTH)


class CropPageV2(CropVideoTab):
    edited = pyqtSignal()  # 12222026 the crop box may have changed (page_undo)

    def __init__(self, main_window, parent=None):
        # 12212026 Not CropVideoTab.__init__: it would build a player of its own
        QWidget.__init__(self, parent)
        self.main_window = main_window
        self.overlay_widget = None
        self.current_video_path = None
        self.crop_worker = None
        self.bitrate = None
        self.bars_worker = None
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
        self.overlay_widget = CropOverlayV2()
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
        self.right_layout = RightLayoutV2(self.video_player_widget.scene)
        root.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot

    def connect_signals(self):
        super().connect_signals()
        self.follow = CropFollow(self)
        right = self.right_layout
        for name, button in right.ratio_buttons.items():
            button.clicked.connect(lambda _checked=False, n=name: self.choose_ratio(n))
        for where, button in right.place_buttons.items():
            button.clicked.connect(lambda _checked=False, w=where: self.place_box(w))
        right.bars_button.clicked.connect(self.find_black_bars)
        QCoreApplication.instance().aboutToQuit.connect(self.stop_black_bars)

    # ----- the crop box -----
    def picture_size(self) -> tuple:
        """Size of the video in pixels, or None while no video is open."""
        width, height = self.overlay_widget.video_width, self.overlay_widget.video_height
        return (width, height) if width > 1 and height > 1 else None

    def show_ratio(self, name: str):
        self.right_layout.ratio_buttons[name].setChecked(True)
        self.overlay_widget.ratio = geometry.RATIOS[name]

    def show_box(self, x: int, y: int, width: int, height: int):
        self.overlay_widget.show_box(QRect(x, y, width, height))

    def choose_ratio(self, name: str):
        self.show_ratio(name)
        size = self.picture_size()
        if size and self.overlay_widget.ratio is not None:
            self.overlay_widget.show_box(geometry.with_ratio(self.overlay_widget.crop_rect, self.overlay_widget.ratio, *size))

    def place_box(self, where: str):
        size, box = self.picture_size(), self.overlay_widget.crop_rect
        if not size:
            return
        if where == "largest":
            box = geometry.around(geometry.middle(box), geometry.largest(self.overlay_widget.ratio, *size), *size)
        else:
            box = geometry.align(box, where, *size)
        self.overlay_widget.show_box(box)

    def update_rect_from_spinboxes(self):
        """A typed number: the box stays inside the picture, and the other side follows a fixed ratio."""
        size, right, box = self.picture_size(), self.right_layout, self.overlay_widget.crop_rect
        if not size:
            return
        x, y = right.pos_x_spinbox.value(), right.pos_y_spinbox.value()
        w, h = right.width_spinbox.value(), right.height_spinbox.value()
        if (w, h) != (box.width(), box.height()):
            box = geometry.with_size(box, self.overlay_widget.ratio, *size, w=w, h=h)
        else:
            box = geometry.moved(box, x - box.x(), y - box.y(), *size)
        self.overlay_widget.show_box(box)

    def update_spinboxes_from_rect(self, rect):
        super().update_spinboxes_from_rect(rect)
        self.right_layout.preview.show_box(rect)
        self.edited.emit()

    def reset_crop_to_default(self):
        self.follow.stop()
        self.choose_ratio("free")
        super().reset_crop_to_default()

    def set_video_path_only(self, file_path):
        self.follow.stop()
        self.stop_black_bars()
        self.choose_ratio("free")
        super().set_video_path_only(file_path)

    # ----- export -----
    def start_crop_process(self):
        """A box that stands still is exported by the v1 code; one that follows a face has a worker of its own."""
        if not self.follow.active:
            with dated_output(tab_module, "CropWorker", "Crop", self.current_video_path):
                super().start_crop_process()
            return
        if self.crop_worker is not None and self.crop_worker.isRunning():
            return
        self.right_layout.process_button.setEnabled(False)
        self.right_layout.process_button.setText("⏳")
        self.crop_worker = CropFollowWorker(self.current_video_path, self.follow_output_path(),
                                            self.follow.camera, self.picture_size())
        self.crop_worker.log_signal.connect(self.log_message.emit)
        self.crop_worker.progress.connect(self.on_crop_progress)
        self.crop_worker.finished_signal.connect(self.on_crop_finished)
        self.crop_worker.start()

    def follow_output_path(self) -> str:
        """The service chooses the extension: a file that cannot hold H.264 becomes .mp4."""
        ext = os.path.splitext(output_path(self.current_video_path))[1]
        return dated_path(self.current_video_path, "Crop", ext)

    # ----- black bars -----
    def find_black_bars(self):
        if not self.current_video_path or not self.picture_size():
            self.log_message.emit(_("Please select a video file first."))
            return
        self.stop_black_bars()
        self.right_layout.bars_button.setEnabled(False)
        self.right_layout.bars_button.setText(_("Working..."))
        self.bars_worker = BlackBarsWorker(self.current_video_path, *self.picture_size(),
                                           self.main_window.engine.player.duration() / 1000)
        self.bars_worker.done.connect(self.on_black_bars)
        self.bars_worker.failed.connect(self.on_black_bars_failed)
        self.bars_worker.start()

    def stop_black_bars(self):
        if self.bars_worker is not None:
            self.bars_worker.cancel()
            self.bars_worker.wait()
            self.bars_worker = None
        self.right_layout.bars_button.setEnabled(True)
        self.right_layout.bars_button.setText(_("Find black bars"))

    def is_current_search(self, path: str) -> bool:
        """False for the answer of a search that was stopped: it may still wait in the signal queue."""
        return self.bars_worker is not None and self.bars_worker.path == path

    def on_black_bars(self, path, box):
        if not self.is_current_search(path):
            return
        self.stop_black_bars()
        if box is None:
            self.log_message.emit(_("No black bars found."))
            return
        self.follow.stop()
        self.choose_ratio("free")
        self.overlay_widget.show_box(QRect(*box))
        self.log_message.emit(_("Black bars found: the crop box is now {width} x {height}.").format(
            width=box[2], height=box[3]))

    def on_black_bars_failed(self, path, error):
        if self.is_current_search(path):
            self.stop_black_bars()
            self.log_message.emit(_("Could not look for black bars: {error}").format(error=error))

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def reset_ui(self):
        self.follow.stop()
        self.stop_black_bars()
        self.choose_ratio("free")
        super().reset_ui()
        self.right_layout.preview.show_box(QRect())
        self.main_window.engine.forget()
