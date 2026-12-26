# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Subtitle page of the v2 interface.

It is SubtitleTab with a new constructor: lines, auto caption, style, preview and burn-in are the v1 blocks and v1
methods, unchanged. The preview is drawn on the shared player (graphics item), as the subtitle preview items live in
its scene.
"""
from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QGraphicsItem, QGraphicsRectItem, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

import app.ui.components.subtitle.right_edit_block_widget as edit_module
import app.ui.components.subtitle.right_layout_widget as layout_module
import app.ui.components.subtitle.right_source_block_widget as source_module
import app.ui.components.subtitle.right_style_block_widget as style_module
from app.core.control import KeyboardVolumeController
from app.core.i18n import _
from app.services import subtitle_service
from app.ui.components.subtitle.right_edit_block_widget import RightEditBlockWidget
from app.ui.components.subtitle.right_layout_widget import RightLayoutWidget
from app.ui.components.subtitle.right_source_block_widget import RightSourceBlockWidget
from app.ui.components.subtitle.right_style_block_widget import RightStyleBlockWidget
from app.ui.components.subtitle.subtitle_preview_item import SubtitlePreviewItem
from app.ui.components.subtitle.subtitle_tab import SAVE_DELAY_MS, SubtitleTab
from app.ui_v2.cut_panels import SourceBarV2
from app.ui_v2.edited_frame import visible_part
from app.ui_v2.graphics_player import LeftHolder, RotatePlayerView, player_controls
from app.ui_v2.label_button import LabelButton, label_buttons, wordify_labels
from app.ui_v2.widgets import ActionBar, CollapsibleSection, Panel, strip_group_titles, tighten

RIGHT_WIDTH = 400
BLOCK_MODULES = (edit_module, layout_module, source_module, style_module)


class RightLayoutV2(RightLayoutWidget):
    """The same blocks and attributes as v1's RightLayoutWidget: lines and edit in panels, style opens on click."""

    def init_ui(self):
        with label_buttons(*BLOCK_MODULES):
            self.source_block = RightSourceBlockWidget()
            self.edit_block = RightEditBlockWidget()
            self.style_block = RightStyleBlockWidget()
            self.apply_button = LabelButton("🎬", _("Apply (burn the subtitles into a new video)"))

        inner = QVBoxLayout()
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(6)
        for block in (self.source_block, self.edit_block, self.style_block):
            title = block.title()
            block.setTitle("")  # the block is itself the group box, which strip_group_titles does not reach
            strip_group_titles(block)
            wordify_labels(block)
            if block is self.style_block:
                inner.addWidget(CollapsibleSection(title, block))
            else:
                inner.addWidget(Panel(title, tighten(block)))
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
        self.action_bar = ActionBar(self.apply_button)
        self.action_bar.add_status(self.lbl_progress_status)
        layout.addWidget(self.action_bar)
        layout.addLayout(self.log_slot)
        self.setFixedWidth(RIGHT_WIDTH)


class FramedPreviewItem(SubtitlePreviewItem):
    """
    12262026 A subtitle belongs to the finished picture, so with a crop box it is placed and sized inside the box, as
    Project > Render burns it. The parent item stands at the corner of the box; the positions of this one are in the box.
    """

    def __init__(self, on_moved, corner, view):
        super().__init__(on_moved)
        self.view = view
        self.setParentItem(corner)

    def set_content(self, text, style, scene_width, scene_height, ghost=False):
        if self.view.crop is not None:
            box = visible_part(self.view.video_item, self.view.crop)
            self.parentItem().setPos(box.topLeft())
            scene_width, scene_height = box.width(), box.height()
        else:
            self.parentItem().setPos(0, 0)
        super().set_content(text, style, scene_width, scene_height, ghost)


class SubtitlePageV2(SubtitleTab):
    edited = pyqtSignal()  # 12222026 the lines or their style may have changed (page_undo)

    def __init__(self, main_window, parent=None):
        # 12212026 Not SubtitleTab.__init__: it would build a player of its own
        QWidget.__init__(self, parent)
        self.main_window = main_window
        self.current_video_path = None
        self.worker = None
        self.transcriber = None
        self.download_dialog = None
        self.default_style = subtitle_service.SubtitleStyle()
        self._preview_row = -1
        self._loading = False
        self._show_selected = False
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(SAVE_DELAY_MS)
        self._save_timer.timeout.connect(self.auto_save_needed.emit)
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

        # 12062026 (v1) The preview lives in the video scene, so it keeps its place when the view is resized
        self.previews = []
        self._preview_rows = []
        self.preview = self._new_preview()

    def _new_preview(self):
        if not self.previews:
            self.preview_corner = QGraphicsRectItem()
            self.preview_corner.setFlag(QGraphicsItem.GraphicsItemFlag.ItemHasNoContents)
            self.preview_corner.setZValue(10)
            self.player_view.scene.addItem(self.preview_corner)
        index = len(self.previews)
        item = FramedPreviewItem(lambda x, y: self.on_preview_moved(index, x, y), self.preview_corner, self.player_view)
        item.setVisible(False)
        self.previews.append(item)
        return item

    def on_apply(self):
        self.main_window.edited_frame.tell_page_only()
        super().on_apply()

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def request_save(self, *args):
        """Every change of the lines and the style ends here."""
        super().request_save(*args)
        self.edited.emit()

    def reset_ui(self):
        super().reset_ui()
        self.main_window.engine.forget()
