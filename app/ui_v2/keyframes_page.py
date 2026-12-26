# Author: Banh Vinh (@apacheservices68)
"""
12222026 The Keyframes page of the v2 interface.

It is KeyframeTab with a new constructor: layers, keyframes, interpolation, properties and the export are the v1 blocks
and v1 methods, unchanged. The preview is the v1 graphics scene (the layers are items of it) drawing the shared player.
"""
from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

import app.ui.components.keyframe.right_keyframes_block_widget as keyframes_module
import app.ui.components.keyframe.right_layers_block_widget as layers_module
import app.ui.components.keyframe.right_props_block_widget as props_module
from PyQt6.QtGui import QFontDatabase
from app.core.control import KeyboardVolumeController
from app.core.i18n import _
from app.core.watermark_constants import DEFAULT_FONT_FAMILY, DEFAULT_FONT_PATH
from app.services import keyframe_service as kf
from app.ui.components.keyframe.keyframe_tab import SAVE_DELAY_MS, KeyframeTab
from app.ui.components.keyframe.right_keyframes_block_widget import RightKeyframesBlockWidget
from app.ui.components.keyframe.right_layers_block_widget import RightLayersBlockWidget
from app.ui.components.keyframe.right_layout_widget import RightLayoutWidget
from app.ui.components.keyframe.right_props_block_widget import RightPropsBlockWidget
from app.ui_v2.cut_panels import SourceBarV2
from app.ui_v2.graphics_player import LeftHolder, RotatePlayerView, player_controls
from app.ui_v2.label_button import label_buttons
from app.ui_v2.pixelate_item_v2 import PixelateItemV2
from app.ui_v2.widgets import ActionBar, Panel, strip_group_titles, tighten

RIGHT_WIDTH = 420
BLOCK_MODULES = (keyframes_module, layers_module, props_module)


def regroup(layout, index, rows):
    """
    12222026 Put the widgets of the row layout at `index` of a box layout into several shorter rows (`rows` is a list of
    widget lists): with words on the buttons, v1's single row is wider than the column.
    """
    holder = QWidget()
    holder.setLayout(layout.takeAt(index).layout())  # drop the v1 row; the widgets are taken back below
    for offset, widgets in enumerate(rows):
        row = QHBoxLayout()
        for widget in widgets:
            row.addWidget(widget)
        row.addStretch()
        layout.insertLayout(index + offset, row)
    holder.deleteLater()


def regroup_widget(widget, rows):
    """The same for a widget whose own layout is the row: it gets a vertical layout of shorter rows."""
    widget.setObjectName("clear")
    old = widget.layout()
    while old.count():
        old.takeAt(0)
    sip.delete(old)
    column = QVBoxLayout(widget)
    column.setContentsMargins(0, 0, 0, 0)
    for widgets in rows:
        row = QHBoxLayout()
        for item in widgets:
            row.addWidget(item)
        row.addStretch()
        column.addLayout(row)


class RightLayoutV2(RightLayoutWidget):
    """The same blocks and attributes as v1's RightLayoutWidget, each in a Panel, in a column that scrolls."""

    def __init__(self, parent=None):
        QWidget.__init__(self, parent)
        with label_buttons(*BLOCK_MODULES):
            self.layers_block = RightLayersBlockWidget()
            self.keyframes_block = RightKeyframesBlockWidget()
            self.props_block = RightPropsBlockWidget()
        # v1 shows scissors / bin / clapper on these; the words say what they do here
        self.layers_block.btn_delete.setText(_("Delete from here"))
        self.layers_block.btn_remove.setText(_("Remove layer"))
        self.keyframes_block.btn_apply.setText(_("Apply"))
        self.apply_button = self.keyframes_block.btn_apply
        layers = self.layers_block
        regroup(layers.layout(), 1, [[layers.btn_add_text, layers.btn_add_image, layers.btn_add_pixelate],
                                     [layers.btn_delete, layers.btn_remove, layers.btn_up, layers.btn_down]])
        keys = self.keyframes_block
        visible = keys.time_from.parentWidget()  # the "Show from ... to ..." row
        captions = visible.findChildren(QLabel)
        regroup_widget(visible, [[captions[0], keys.time_from, captions[1], keys.time_to], [keys.chk_until_end]])

        # Room for a 768 px screen: "Follow face" takes the cell left of Rotation, which is empty for a pixelate area
        layers.list.setMinimumHeight(52)
        fields = next(keys.layout().itemAt(i).layout() for i in range(keys.layout().count())
                      if isinstance(keys.layout().itemAt(i).layout(), QGridLayout))
        size_row = fields.getItemPosition(fields.indexOf(keys.spins["font_size"]))[0]
        fields.addWidget(self.props_block.btn_follow, size_row, 0, 1, 2)

        inner = QVBoxLayout()
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(6)
        for block in (self.layers_block, self.keyframes_block, self.props_block):
            title = block.title()
            block.setTitle("")  # the block is itself the group box, which strip_group_titles does not reach
            strip_group_titles(block)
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


class KeyframesPageV2(KeyframeTab):
    def __init__(self, main_window, parent=None):
        # 12222026 Not KeyframeTab.__init__: it would build a player of its own
        QWidget.__init__(self, parent)
        self.main_window = main_window
        self.current_video_path = None
        self.worker = None
        self.follow_worker = None
        self.layers = []
        self.items = {}
        self._loading = False
        self._syncing = False
        font_id = QFontDatabase.addApplicationFont(DEFAULT_FONT_PATH)
        families = QFontDatabase.applicationFontFamilies(font_id) if font_id != -1 else []
        self.app_font_family = families[0] if families else DEFAULT_FONT_FAMILY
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

    # ----- the v2 look of a pixelate area; v1 and the export keep making their own items -----
    @staticmethod
    def preview_item(layer):
        values = layer.keyframes[0].values
        return PixelateItemV2(values["w"], values["h"])

    def _add_layer(self, layer, item=None):
        self._place_new(layer)
        if layer.kind == kf.KIND_PIXELATE:
            item = self.preview_item(layer)
        super()._add_layer(layer, item)

    def _place_new(self, layer):
        """12262026 v1 places a new text or area in the whole video, which may be outside the cropped picture."""
        view, values = self.player_view, layer.keyframes[0].values
        if view.crop is None:
            return
        seen = view.scene.sceneRect()
        if layer.kind == kf.KIND_PIXELATE:
            values["w"], values["h"] = max(kf.MIN_BOX, seen.width() * 0.3), max(kf.MIN_BOX, seen.height() * 0.2)
            values["x"] = seen.center().x() - values["w"] / 2
            values["y"] = seen.center().y() - values["h"] / 2
        elif layer.kind == kf.KIND_TEXT:
            step = len(self.layers) % 8
            values["x"] = seen.x() + seen.width() * (0.05 + step * 0.02)
            values["y"] = seen.y() + seen.height() * (0.05 + step * 0.05)

    def _attach(self, layer, item):
        """Undo and opening a project make their items in v1 code and pass them here."""
        if layer.kind == kf.KIND_PIXELATE and not isinstance(item, PixelateItemV2):
            item = self.preview_item(layer)
        super()._attach(layer, item)

    def on_apply(self):
        self.main_window.edited_frame.tell_page_only()
        super().on_apply()

    def load_player(self, file_path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(file_path) else None

    def reset_ui(self):
        super().reset_ui()
        self.main_window.engine.forget()
