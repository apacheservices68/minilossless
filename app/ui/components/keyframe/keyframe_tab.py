# Author: Banh Vinh (@apacheservices68)
import os

from PyQt6.QtCore import QEvent, QTimer, pyqtSignal
from PyQt6.QtGui import QFontDatabase, QKeySequence, QShortcut
from PyQt6.QtWidgets import QAbstractSpinBox, QFileDialog, QHBoxLayout, QLineEdit, QMessageBox, QWidget

from app.core.control import KeyboardVolumeController
from app.core.i18n import _
from app.core.watermark_constants import DEFAULT_FONT_FAMILY, DEFAULT_FONT_PATH
from app.services import keyframe_renderer, keyframe_service as kf
from app.services import face_follow_service
from app.services.face_follow_worker import FaceFollowWorker
from app.services.image_validation import FILE_DIALOG_FILTER, validate_overlay_image
from app.services.keyframe_export_worker import KeyframeExportWorker
from app.services.undo_history import UndoHistory
from app.ui.components.utils.left_layout_widget import LeftLayoutWidget
from app.ui.overlay.image_overlay_item import ImageOverlayItem
from app.ui.overlay.overlay_item import OverlayItem
from app.ui.overlay.text_overlay_item import TextOverlayItem
from app.ui.utils import get_formatted_time_str, toggle_play_pause

from .pixelate_dialog import PixelateDialog
from .right_layout_widget import RightLayoutWidget

REDO_KEY = "Ctrl+Shift+Z"  # 12222026 Qt makes it Cmd+Shift+Z on macOS
SAVE_DELAY_MS = 500  # wait for editing to pause before the project file is written
TEXT_SIZE_FRACTION = 0.06  # a new text is this fraction of the video height
STACK_BASE = 100  # z value of the bottom layer


def values_from_item(layer: kf.Layer, item) -> dict:
    """What the item looks like right now, as keyframe values."""
    if layer.kind == kf.KIND_TEXT:
        return {"x": float(item.pos().x()), "y": float(item.pos().y()), "font_size": float(item.font_size),
                "angle": float(item.angle), "opacity": float(item.opacity_val)}
    if layer.kind == kf.KIND_PIXELATE:
        return item.rect_values()
    values = {f"q{2 * i + axis}": float(point.x() if axis == 0 else point.y())
              for i, point in enumerate(item.quad()) for axis in (0, 1)}
    values["opacity"] = float(item.opacity_val)
    return values


class KeyframeTab(QWidget):
    log_message = pyqtSignal(str)
    auto_save_needed = pyqtSignal()
    video_processed = pyqtSignal(str, list)  # source path, output paths

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.current_video_path = None
        self.worker = None
        self.follow_worker = None  # 12222026 looks for the face a pixelate area should follow
        self.layers = []  # bottom to top
        self.items = {}  # layer id -> its item in the preview scene
        self._loading = False
        self._syncing = False  # True while the items are being moved to the playhead, which is not a user edit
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
        main_layout = QHBoxLayout(self)
        self.left_layout = LeftLayoutWidget(self.main_window)
        self.right_layout = RightLayoutWidget()
        main_layout.addWidget(self.left_layout, 1)
        main_layout.addWidget(self.right_layout)
        self.log_slot = self.right_layout.log_slot

    @property
    def scene(self):
        return self.left_layout.video_player_widget.scene

    @property
    def player(self):
        return self.left_layout.video_player_widget.player

    def connect_signals(self):
        player = self.player
        controls = self.left_layout.player_controls_widget
        controls.btn_play_pause.clicked.connect(lambda: toggle_play_pause(player, controls.btn_play_pause))
        player.positionChanged.connect(self.update_time_label)
        player.durationChanged.connect(self.update_time_label)
        player.positionChanged.connect(self.on_playhead_moved)
        player.durationChanged.connect(self.on_playhead_moved)
        controls.slider_timeline.sliderMoved.connect(player.setPosition)
        controls.btn_mute.toggled.connect(player.audioOutput().setMuted)
        controls.slider_volume.valueChanged.connect(lambda vol: player.audioOutput().setVolume(vol / 100.0))
        self.left_layout.video_player_widget.video_item.videoSink().videoSizeChanged.connect(self.on_playhead_moved)
        self.scene.selectionChanged.connect(self.on_scene_selection_changed)

        right = self.right_layout
        right.layers_block.add_text_requested.connect(self.add_text_layer)
        right.layers_block.add_image_requested.connect(self.add_image_layer)
        right.layers_block.add_pixelate_requested.connect(self.add_pixelate_layer)
        right.layers_block.delete_requested.connect(self.delete_layer)
        right.layers_block.remove_requested.connect(self.remove_layer)
        right.layers_block.move_requested.connect(self.move_layer)
        right.layers_block.selection_changed.connect(self.on_list_selection_changed)
        keys = right.keyframes_block
        keys.seek_requested.connect(player.setPosition)
        keys.previous_requested.connect(lambda: self.go_to_neighbour(0))
        keys.next_requested.connect(lambda: self.go_to_neighbour(1))
        keys.toggle_requested.connect(self.toggle_keyframe)
        keys.value_edited.connect(self.on_value_edited)
        keys.range_changed.connect(self.on_range_changed)
        keys.interpolation_changed.connect(self.on_interpolation_changed)
        keys.apply_requested.connect(self.on_apply)
        right.props_block.changed.connect(self.on_props_changed)
        right.props_block.follow_requested.connect(self.on_follow_clicked)

        # 12222026 Ctrl+Z (Cmd+Z on macOS) while this tab is open: a shortcut of a hidden tab does not fire
        self.history = UndoHistory([])
        self.undo_shortcut = QShortcut(QKeySequence(QKeySequence.StandardKey.Undo), self)
        self.undo_shortcut.activated.connect(self.undo)
        self.redo_shortcut = QShortcut(QKeySequence(REDO_KEY), self)
        self.redo_shortcut.activated.connect(self.redo)
        for kind in (QLineEdit, QAbstractSpinBox):
            for field in right.findChildren(kind):
                field.installEventFilter(self)

    # ---- undo ----
    def eventFilter(self, watched, event):
        """12222026 The number and text fields would keep Ctrl+Z and Ctrl+Shift+Z for themselves; here they are for the layers."""
        if event.type() == QEvent.Type.ShortcutOverride and (
                event.matches(QKeySequence.StandardKey.Undo)
                or QKeySequence(event.keyCombination()) == QKeySequence(REDO_KEY)):
            event.ignore()
            return True
        return super().eventFilter(watched, event)

    def undo(self):
        """12222026 Take back the last change of the layers: adding, moving, keyframes, following a face..."""
        if not self.current_video_path:
            return
        data = self.history.undo()
        if data is None:
            self.log_message.emit(_("Nothing to undo."))
            return
        self._show_state(data)
        self.log_message.emit(_("Undid the last change."))

    def redo(self):
        """12222026 Make the change again that Undo took back; not possible once something else was changed."""
        if not self.current_video_path:
            return
        data = self.history.redo()
        if data is None:
            self.log_message.emit(_("Nothing to redo."))
            return
        self._show_state(data)
        self.log_message.emit(_("Made the change again."))

    def _show_state(self, data: list):
        """Replace the layers by those of an earlier or later step; the selected layer stays selected if it is there."""
        selected = self.selected_layer()
        old_row = self.layers.index(selected) if selected is not None else 0
        old_items = dict(self.items)
        self._loading = True  # not an edit of its own
        try:
            self._clear_layers()
            for layer in kf.from_data(data):
                # A picture whose file is gone by now is still held by its old item
                item = keyframe_renderer.make_item(layer) or old_items.get(layer.id)
                if item is None:
                    self.log_message.emit(_("Skipped a layer whose picture cannot be read: {path}").format(
                        path=layer.static.get("path", "")))
                    continue
                self.layers.append(layer)
                self._attach(layer, item)
            row = next((i for i, layer in enumerate(self.layers) if selected is not None and layer.id == selected.id),
                       min(old_row, len(self.layers) - 1))
            self._refresh_list(row)
        finally:
            self._loading = False
        self.sync_items()
        self.on_list_selection_changed(row)
        self._save_timer.start()

    # ---- playhead ----
    def playhead_seconds(self) -> float:
        return self.player.position() / 1000.0

    def duration_ms(self) -> int:
        return max(0, self.player.duration())

    def frame_size(self) -> tuple:
        size = self.left_layout.video_player_widget.video_item.size()
        return size.width(), size.height()

    def selected_layer(self):
        row = self.right_layout.layers_block.current_row()
        return self.layers[row] if 0 <= row < len(self.layers) else None

    def on_playhead_moved(self, *_args):
        """Every layer takes the shape it has at the playhead; the panel shows the selected one."""
        self.sync_items()
        self.refresh_panel()

    def sync_items(self):
        t = self.playhead_seconds()
        self._syncing = True
        try:
            for layer in self.layers:
                item = self.items.get(layer.id)
                if item is None:
                    continue
                shown = kf.visible_at(layer, t) and bool(layer.keyframes)
                item.setVisible(shown)
                if shown:
                    keyframe_renderer.apply_values(layer, item, kf.values_at(layer, t))
        finally:
            self._syncing = False

    def refresh_panel(self):
        layer = self.selected_layer()
        block = self.right_layout.keyframes_block
        if layer is None:
            block.set_layer_view(None, duration_ms=self.duration_ms(), position_ms=self.player.position())
            self.right_layout.props_block.set_layer(None)
            return
        t = self.playhead_seconds()
        previous, following = kf.neighbour_times(layer, t)
        block.set_layer_view(layer, kf.values_at(layer, t), kf.keyframe_at(layer, t) is not None, previous, following,
                             self.duration_ms(), self.player.position())
        self.right_layout.props_block.set_layer(layer)

    # ---- layers ----
    def layer_label(self, layer: kf.Layer) -> str:
        if layer.kind == kf.KIND_TEXT:
            return "🅣 " + {**kf.TEXT_STATIC_DEFAULTS, **layer.static}["text"]
        if layer.kind == kf.KIND_PIXELATE:
            return "▦ " + layer.static.get("name", _("Pixelate"))
        return "🖼️ " + os.path.basename(layer.static.get("path", ""))

    def _refresh_list(self, select: int = -1):
        self.right_layout.layers_block.set_labels([self.layer_label(layer) for layer in self.layers], select)

    def _attach(self, layer: kf.Layer, item) -> None:
        """Put a layer's item in the preview, on top of the ones below it."""
        item.set_change_listener(self.on_item_changed)
        self.items[layer.id] = item
        self.scene.addItem(item)
        self._restack()

    def _restack(self):
        for index, layer in enumerate(self.layers):
            item = self.items.get(layer.id)
            if item is not None:
                item.setZValue(STACK_BASE + index)

    def _detach(self, layer: kf.Layer) -> None:
        item = self.items.pop(layer.id, None)
        if item is not None:
            self.scene.removeItem(item)

    def _layer_of(self, item):
        return next((layer for layer in self.layers if self.items.get(layer.id) is item), None)

    def add_text_layer(self):
        if not self._require_video():
            return
        width, height = self.frame_size()
        count = len(self.layers)
        size = round(height * TEXT_SIZE_FRACTION) if height else 48
        layer = kf.new_text_layer(self.playhead_seconds(), 50 + count * 15, 50 + count * 15,
                                  {"text": _("Text {number}").format(number=count + 1),
                                   "font_family": self.app_font_family}, font_size=size)
        self._add_layer(layer)

    def add_pixelate_layer(self):
        """Ask for the block size and interpolation (they stay as chosen), then add the area."""
        if not self._require_video():
            return
        dialog = PixelateDialog(self)
        if dialog.exec():
            self.add_pixelate(*dialog.values())

    def add_pixelate(self, block_x: int, block_y: int, interp: str) -> kf.Layer:
        width, height = self.frame_size()
        width, height = (width or 1280), (height or 720)
        box_w, box_h = round(width * 0.3), round(height * 0.2)
        layer = kf.new_pixelate_layer(self.playhead_seconds(), ((width - box_w) / 2, (height - box_h) / 2, box_w, box_h),
                                      block_x, block_y, interp)
        count = len(kf.pixelate_layers(self.layers)) + 1
        layer.static["name"] = _("Pixelate {number}").format(number=count)
        self._add_layer(layer)
        return layer

    def add_image_layer(self):
        if not self._require_video():
            return
        path, _unused = QFileDialog.getOpenFileName(
            self, _("Select Watermark Image"), "", _("Image Files ({patterns})").format(patterns=FILE_DIALOG_FILTER))
        if path:
            self.add_image_from_path(path)

    def add_image_from_path(self, path: str) -> bool:
        error = validate_overlay_image(path)
        item = None if error else ImageOverlayItem.from_file(path)
        if item is None:
            QMessageBox.warning(self, _("Invalid Image"), error or _("The image cannot be read."))
            return False
        item.place_in(self.scene.sceneRect())
        layer = kf.new_image_layer(self.playhead_seconds(), path,
                                   [value for p in item.quad() for value in (p.x(), p.y())])
        self._add_layer(layer, item)
        return True

    def _add_layer(self, layer: kf.Layer, item=None):
        item = item or keyframe_renderer.make_item(layer)
        self.layers.append(layer)
        self._attach(layer, item)
        self._refresh_list(len(self.layers) - 1)
        self.sync_items()
        self.scene.blockSignals(True)
        self.scene.clearSelection()
        item.setSelected(True)
        self.scene.blockSignals(False)
        self.refresh_panel()
        self.log_message.emit(_("Added layer: {name}").format(name=self.layer_label(layer)))
        self.request_save()

    def delete_layer(self):
        """Delete from the playhead on: the layer keeps showing up to here. Nothing before here: it goes entirely."""
        layer = self.selected_layer()
        if layer is None:
            return
        if kf.cut_at(layer, self.playhead_seconds()) == "cut":
            self.sync_items()
            self.refresh_panel()
            self.log_message.emit(_("The layer now ends at the playhead."))
            self.request_save()
            return
        self.remove_layer()

    def remove_layer(self):
        layer = self.selected_layer()
        if layer is None:
            return
        row = self.layers.index(layer)
        self._detach(layer)
        self.layers.remove(layer)
        self._refresh_list(min(row, len(self.layers) - 1))
        self.refresh_panel()
        self.log_message.emit(_("Deleted the selected layer."))
        self.request_save()

    def move_layer(self, direction: int):
        layer = self.selected_layer()
        if layer is None:
            return
        row = self.layers.index(layer)
        target = row + direction
        if not 0 <= target < len(self.layers):
            return
        self.layers[row], self.layers[target] = self.layers[target], self.layers[row]
        self._restack()
        self._refresh_list(target)
        self.request_save()

    # ---- selection ----
    def on_list_selection_changed(self, row):
        item = self.items.get(self.layers[row].id) if 0 <= row < len(self.layers) else None
        self.scene.blockSignals(True)
        self.scene.clearSelection()
        if item is not None and item.isVisible():
            item.setSelected(True)
        self.scene.blockSignals(False)
        self.refresh_panel()

    def on_scene_selection_changed(self):
        selected = [i for i in self.scene.selectedItems() if isinstance(i, OverlayItem)]
        layer = self._layer_of(selected[0]) if selected else None
        if layer is not None:
            self.right_layout.layers_block.select_row(self.layers.index(layer))
            self.refresh_panel()

    # ---- keyframes ----
    def on_item_changed(self, item):
        """The user finished moving or reshaping an item: that is a keyframe at the playhead."""
        layer = self._layer_of(item)
        if layer is None or self._syncing:
            return
        t = self.playhead_seconds()
        values = values_from_item(layer, item)
        # 12072026 A click that moved nothing is not an edit: no keyframe unless one is already here
        if kf.keyframe_at(layer, t) is None and not self._differs(layer, t, values):
            return
        kf.set_keyframe(layer, t, values)
        self.refresh_panel()
        self.request_save()

    @staticmethod
    def _differs(layer: kf.Layer, t: float, values: dict) -> bool:
        current = kf.values_at(layer, t)
        return any(abs(value - current.get(name, value)) > (0.005 if name == "opacity" else 0.51)
                   for name, value in values.items())

    def toggle_keyframe(self):
        layer = self.selected_layer()
        if layer is None:
            return
        t = self.playhead_seconds()
        if kf.keyframe_at(layer, t) is not None:
            kf.remove_keyframe(layer, t)
        else:
            kf.set_keyframe(layer, t, kf.values_at(layer, t))
        self.sync_items()
        self.refresh_panel()
        self.request_save()

    def go_to_neighbour(self, which: int):
        layer = self.selected_layer()
        if layer is None:
            return
        target = kf.neighbour_times(layer, self.playhead_seconds())[which]
        if target is not None:
            self.player.setPosition(int(round(target * 1000)))

    def on_value_edited(self, name: str, value: float):
        """A number typed in the panel is a keyframe at the playhead, like dragging the layer."""
        layer = self.selected_layer()
        if layer is None or name not in kf.FIELDS[layer.kind]:
            return
        kf.set_keyframe(layer, self.playhead_seconds(), {name: value})
        self.sync_items()
        self.refresh_panel()
        self.request_save(merge_key=("value", layer.id, name))

    def on_interpolation_changed(self, interp: str):
        """12072026 Picked in the combo: it takes effect on the preview and the export at once."""
        layer = self.selected_layer()
        if layer is None or interp not in kf.INTERPOLATIONS:
            return
        layer.interp = interp
        self.sync_items()
        self.refresh_panel()
        self.request_save()

    def on_range_changed(self, start: float, end):
        layer = self.selected_layer()
        if layer is None:
            return
        layer.start = max(0.0, start)
        layer.end = end if end is not None and end > layer.start else None
        self.sync_items()
        self.refresh_panel()
        self.request_save()

    def on_props_changed(self, values: dict):
        layer = self.selected_layer()
        item = self.items.get(layer.id) if layer is not None else None
        if layer is None or item is None or layer.kind != kf.KIND_TEXT:
            return
        layer.static.update(values)
        item.update_style(**{key: value for key, value in values.items()
                             if key in ("text", "color", "border_color", "border")})
        self.right_layout.layers_block.set_label(self.layers.index(layer), self.layer_label(layer))
        self.request_save(merge_key=("props", layer.id, *values))

    # ---- follow a face ----
    def on_follow_clicked(self):
        if self.follow_worker is not None:
            self.follow_worker.cancel()
        else:
            self.follow_face()

    def follow_face(self):
        """12222026 Keyframes that keep the selected pixelate area on a face, from the playhead to the area's end."""
        if self.follow_worker is not None or (self.worker is not None and self.worker.isRunning()):
            return
        if not self._require_video():
            return
        layer = self.selected_layer()
        if layer is None or layer.kind != kf.KIND_PIXELATE:
            self.log_message.emit(_("Select a pixelate area first."))
            return
        start = max(layer.start, self.playhead_seconds())
        if start - layer.start <= kf.SAME_TIME:
            start = layer.start
        end = self.duration_ms() / 1000.0
        if layer.end is not None:
            end = min(end, layer.end)
        if end - start <= kf.SAME_TIME:
            self.log_message.emit(_("The playhead is at the end of the pixelate area: nothing to follow."))
            return
        if any(key.time > start + kf.SAME_TIME for key in layer.keyframes) and not self._confirm_replace():
            return
        values = kf.values_at(layer, start)
        center = (values["x"] + values["w"] / 2, values["y"] + values["h"] / 2)
        worker = FaceFollowWorker(self.current_video_path, layer.id, start, end, center, self.frame_size())
        worker.progress.connect(self.on_follow_progress)
        worker.finished_signal.connect(self.on_follow_finished)
        self.follow_worker = worker
        self.right_layout.apply_button.setEnabled(False)
        self.right_layout.props_block.set_following(True)
        self.on_follow_progress(0)
        self.log_message.emit(_("Looking for the face..."))
        worker.start()

    def _confirm_replace(self) -> bool:
        return self.main_window.ask_yes_no(
            _("Follow a face"), _("The keyframes of this area after the playhead will be replaced. Continue?"))

    def on_follow_progress(self, percent):
        self.right_layout.lbl_progress_status.setText(_("Following the face... {percent}%").format(percent=percent))

    def _drop_follow_worker(self):
        worker, self.follow_worker = self.follow_worker, None
        if worker is not None:
            worker.wait()
            worker.deleteLater()
        self.right_layout.apply_button.setEnabled(True)
        self.right_layout.props_block.set_following(False)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        return worker

    def on_follow_finished(self):
        # The signal of a worker that was dropped (another video was opened) may still arrive
        if self.follow_worker is None or not self.follow_worker.done:
            return
        worker = self._drop_follow_worker()
        if worker.error:
            self.log_message.emit(_("The area does not follow a face: {error}").format(error=worker.error))
            return
        layer = next((item for item in self.layers if item.id == worker.layer_id), None)
        if layer is None:
            return  # deleted meanwhile
        face_follow_service.apply_to_layer(layer, worker.start_time, worker.keyframes)
        self.sync_items()
        self.refresh_panel()
        self.request_save()
        self.log_message.emit(_("{name} now follows the face ({count} keyframes). Play the video to check it.").format(
            name=self.layer_label(layer), count=len(worker.keyframes)))
        if worker.path.longest_gap > 1.0:
            self.log_message.emit(_("The face was not seen for {seconds:.1f} s from {time:.1f} s on. Check the area there.").format(
                seconds=worker.path.longest_gap, time=worker.path.gap_at))

    def _stop_following(self):
        if self.follow_worker is not None:
            self.follow_worker.cancel()
            self._drop_follow_worker()

    # ---- export ----
    def on_apply(self):
        if self.follow_worker is not None or (self.worker is not None and self.worker.isRunning()):
            return
        if not self._require_video():
            return
        try:
            kf.validate_layers(self.layers)
        except ValueError as error:
            self.log_message.emit(str(error))
            return
        self.player.pause()
        self._save_timer.stop()
        self.auto_save_needed.emit()  # the project file keeps what was exported, right away
        self.right_layout.apply_button.setEnabled(False)
        self.right_layout.lbl_progress_status.setText(_("Processing..."))
        # A copy, so editing while it exports does not change the video that is being made
        worker = KeyframeExportWorker(self.current_video_path, kf.from_data(kf.to_data(self.layers)))
        worker.log_signal.connect(self.log_message.emit)
        worker.progress.connect(self.on_progress)
        worker.finished_signal.connect(self.on_worker_finished)
        self.worker = worker
        worker.start()

    def on_progress(self, percent):
        self.right_layout.lbl_progress_status.setText(_("Processing... {percent}%").format(percent=percent))

    def on_worker_finished(self, success, result_msg):
        self.right_layout.apply_button.setEnabled(True)
        self.right_layout.lbl_progress_status.setText(_("Idle"))
        if success:
            self.log_message.emit(_("Process finished successfully! Output saved to: {result_msg}").format(result_msg=result_msg))
        else:
            self.log_message.emit(_("Process failed: {result_msg}").format(result_msg=result_msg))
        worker = self.worker
        if worker is not None:
            # The signal is emitted from inside run(): wait for the thread to exit before dropping the reference
            worker.wait()
            source_path = worker.input_path
            worker.deleteLater()
            self.worker = None
            if success:
                self.video_processed.emit(source_path, [result_msg])

    # ---- project file ----
    def request_save(self, *_args, merge_key=None):
        """
        12062026 Ask for the project JSON to be written soon; nothing while a state is being loaded.
        12222026 Every change of the layers ends here, so this is also where a step for Undo is recorded.
        """
        if not self._loading:
            self.history.record(kf.to_data(self.layers), merge_key)
            self._save_timer.start()

    def get_state(self) -> dict:
        return {"layers": kf.to_data(self.layers)}

    def set_state(self, state: dict):
        """Restore the layers from the project file; a damaged layer or picture is skipped."""
        if not isinstance(state, dict):
            return
        self._loading = True
        try:
            self._clear_layers()
            for layer in kf.from_data(state.get("layers")):
                item = keyframe_renderer.make_item(layer)
                if item is None:
                    self.log_message.emit(_("Skipped a layer whose picture cannot be read: {path}").format(
                        path=layer.static.get("path", "")))
                    continue
                self.layers.append(layer)
                self._attach(layer, item)
            # 12072026 The first layer is selected, so its keyframes show on the bar at once
            self._refresh_list(0 if self.layers else -1)
        finally:
            self._loading = False
            self.history.reset(kf.to_data(self.layers))
        if self.layers:
            self.on_list_selection_changed(0)
        self.on_playhead_moved()

    def _clear_layers(self):
        for layer in self.layers:
            self._detach(layer)
        self.layers = []
        self.items = {}

    # ---- video ----
    def _require_video(self) -> bool:
        if not self.current_video_path:
            self.log_message.emit(_("Please select a video file first."))
            return False
        return True

    def load_player(self, file_path):
        self.left_layout.video_player_widget.load_video(file_path)
        return self.left_layout.video_player_widget.player

    def set_video_path(self, file_path):
        self.current_video_path = file_path
        self.left_layout.video_source_widget.set_video_path(file_path)

    def update_time_label(self, *_args):
        player = self.player
        controls = self.left_layout.player_controls_widget
        if player.duration() > 0:
            controls.slider_timeline.blockSignals(True)
            controls.slider_timeline.setRange(0, player.duration())
            controls.slider_timeline.setValue(player.position())
            controls.slider_timeline.blockSignals(False)
        controls.lbl_time.setText(get_formatted_time_str(player.position(), player.duration()))

    def terminate(self):
        self.log_message.emit(_("Terminating Keyframe Tab..."))
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait()
        self._stop_following()
        self.player.stop()

    def cancel(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.log_message.emit(_("Keyframe export cancelled."))
        if self.follow_worker is not None:
            self.follow_worker.cancel()  # it reports through on_follow_finished

    def reset_ui(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait()
            self.worker = None
        self._stop_following()
        self.current_video_path = None
        self._loading = True  # clearing is not an edit to save
        try:
            self._save_timer.stop()
            self._clear_layers()
            self.history.reset([])
            self.left_layout.reset_ui()
            self.right_layout.reset_ui()
        finally:
            self._loading = False
