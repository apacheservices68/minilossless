# Author: Banh Vinh (@apacheservices68)
import os
import cv2
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QMessageBox, QFileDialog
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QFontDatabase

from app.services.ai_process_worker import AIProcessWorker
from app.services.image_validation import FILE_DIALOG_FILTER, validate_overlay_image
from app.services.overlay_renderer import render_overlay_image
from app.ui.components.video_player_preview_widget import VideoPlayerPreviewWidget
from app.ui.overlay.image_overlay_item import ImageOverlayItem
from app.ui.overlay.overlay_item import OverlayItem
from app.ui.overlay.text_overlay_item import TextOverlayItem
from app.ui.components.text_overlay_editor_widget import TextOverlayEditorWidget
from app.ui.components.ai_filters_widget import AIFiltersWidget
from app.ui.components.export_pipeline_widget import ExportPipelineWidget
from app.ui.components.video_source_widget import VideoSourceWidget
from app.core.constants import UI_LAYOUT
from app.core.helpers import check_cuda_support
from app.core.watermark_constants import DEFAULT_FONT_PATH, DEFAULT_FONT_FAMILY
from app.core.i18n import _

class AdvanceWatermarkTab(QWidget):
    log_message = pyqtSignal(str)
    auto_save_needed = pyqtSignal()
    video_processed = pyqtSignal(str, list)  # source path, output paths

    def init_ui(self):
        main_layout = QHBoxLayout(self)

        # The left column takes all the spare width so the player is as large as possible
        left_layout = QVBoxLayout()
        main_layout.addLayout(left_layout, 1)

        self.video_source_widget = VideoSourceWidget(self, compact=True, single_line=True)
        if hasattr(self.main_window, 'set_active_video'):
            self.video_source_widget.file_selected.connect(self.main_window.set_active_video)
        left_layout.addWidget(self.video_source_widget)

        self.video_player_widget = VideoPlayerPreviewWidget(self)
        left_layout.addWidget(self.video_player_widget, 1)

        right_column = QWidget()
        right_column.setFixedWidth(UI_LAYOUT.RIGHT_COLUMN_WIDTH)
        right_layout = QVBoxLayout(right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(right_column)

        self.text_editor_widget = TextOverlayEditorWidget(self)
        right_layout.addWidget(self.text_editor_widget)

        self.ai_filters_widget = AIFiltersWidget(self)
        right_layout.addWidget(self.ai_filters_widget)

        self.export_widget = ExportPipelineWidget(self)
        right_layout.addWidget(self.export_widget)

        # Slot for the Global Log Console (MainWindow moves it here while this tab is open)
        self.log_slot = QVBoxLayout()
        right_layout.addLayout(self.log_slot, 1)

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        font_id = QFontDatabase.addApplicationFont(DEFAULT_FONT_PATH)
        if font_id != -1:
            self.app_font_family = QFontDatabase.applicationFontFamilies(font_id)[0]
        else:
            self.app_font_family = DEFAULT_FONT_FAMILY

        self.selected_video_path = ""
        # 12062026 Texts and pictures together, from the bottom of the stack to the top
        self.overlay_items = []
        self.selected_item = None
        # True right after Add: the new text is selected, but typing composes the next text
        self.composing_new_text = False

        self.init_ui()
        self.connect_signals()

    def trigger_auto_save(self):
        self.auto_save_needed.emit()

    def connect_signals(self):
        self.video_player_widget.scene.selectionChanged.connect(self.on_scene_selection_changed)
        self.text_editor_widget.add_text_overlay.connect(self.add_new_text_overlay)
        self.text_editor_widget.add_image_overlay.connect(self.add_new_image_overlay)
        self.text_editor_widget.delete_selected_text.connect(self.delete_selected_text)
        self.text_editor_widget.selection_changed.connect(self.on_list_selection_changed)
        self.text_editor_widget.properties_changed.connect(self.on_control_properties_changed)
        self.ai_filters_widget.cuda_state_changed.connect(self.on_check_cuda_support)
        self.ai_filters_widget.state_changed.connect(self.trigger_auto_save)
        self.export_widget.start_export.connect(self.start_ai_processing)

    def on_check_cuda_support(self, is_checked):
        if is_checked and not check_cuda_support():
            QMessageBox.warning(
                self, _("CUDA Not Available"),
                _("NVIDIA GPU with CUDA support was not detected on your system. Reverting to CPU mode.")
            )
            self.ai_filters_widget.chk_cuda.setChecked(False)

    def set_video_path_only(self, path):
        self.selected_video_path = path
        self.video_source_widget.set_video_path(path)
        self.video_player_widget.set_video(path)
        self._clear_overlay_items()

    def load_player(self, path):
        self.video_player_widget.load_source(path)
        return self.video_player_widget.player

    # --- The list of overlays ---
    def _clear_overlay_items(self):
        for item in self.overlay_items:
            self.video_player_widget.scene.removeItem(item)
        self.overlay_items.clear()
        self.text_editor_widget.clear_overlays()
        self.selected_item = None
        self.composing_new_text = False

    def _add_overlay_item(self, item: OverlayItem):
        """Put an item on top of the others, in the scene and in the list."""
        item.setZValue(100 + len(self.overlay_items))
        item.set_change_listener(self.on_overlay_item_changed)
        self.video_player_widget.scene.addItem(item)
        self.overlay_items.append(item)
        self.text_editor_widget.add_overlay_item(item.list_label())

    def add_new_text_overlay(self):
        # Use the content and properties currently entered; assign an automatic name only if left empty
        props = self.text_editor_widget.get_properties()
        if not props["text"].strip():
            props["text"] = _("Text {number}").format(number=len(self.overlay_items) + 1)
        item = TextOverlayItem(font_family=self.app_font_family, **props)
        item.setPos(50 + len(self.overlay_items) * 15, 50 + len(self.overlay_items) * 15)
        self._add_overlay_item(item)

        # 12062026 Select the new text so size, rotation and opacity act on it at once
        self.select_new_item(item)
        self.log_message.emit(_("Added text overlay: '{text_val}'").format(text_val=props["text"]))
        self.trigger_auto_save()

    def add_new_image_overlay(self):
        path, _unused = QFileDialog.getOpenFileName(
            self, _("Select Watermark Image"), "",
            _("Image Files ({patterns})").format(patterns=FILE_DIALOG_FILTER)
        )
        if not path:
            return
        error = validate_overlay_image(path)
        item = None if error else ImageOverlayItem.from_file(path)
        if item is None:
            QMessageBox.warning(self, _("Invalid Image"), error or _("The image cannot be read."))
            return

        item.place_in(self.video_player_widget.scene.sceneRect())
        self._add_overlay_item(item)
        self.select_new_item(item)
        self.log_message.emit(_("Added image overlay: '{name}'").format(name=os.path.basename(path)))
        self.trigger_auto_save()

    def delete_selected_text(self):
        item = self.selected_item
        if item not in self.overlay_items:
            QMessageBox.warning(self, _("Warning"), _("Please select a text or an image to delete first."))
            return

        index = self.overlay_items.index(item)
        self.overlay_items.pop(index)
        self.text_editor_widget.take_item(index)
        self.video_player_widget.scene.removeItem(item)

        self.clear_text_selection()
        self.log_message.emit(_("Deleted the selected overlay."))
        self.trigger_auto_save()

    # --- Selection ---
    def select_new_item(self, item: OverlayItem):
        """Select an item just added. For a text the field stays empty, so typing composes the next text."""
        self.selected_item = item
        self.composing_new_text = item.has_text_style
        scene = self.video_player_widget.scene
        scene.blockSignals(True)
        scene.clearSelection()
        item.setSelected(True)
        scene.blockSignals(False)
        self.text_editor_widget.select_row_with_empty_text(self.overlay_items.index(item))
        if not item.has_text_style:
            self.text_editor_widget.load_item(item)

    def on_overlay_item_changed(self, item: OverlayItem):
        """The user finished moving or reshaping an item."""
        if self.composing_new_text and item is self.selected_item:
            # A click or drag on the selected text means the user now wants to edit it
            self.composing_new_text = False
            self.text_editor_widget.load_item(item)
        self.trigger_auto_save()

    def clear_text_selection(self):
        self.composing_new_text = False
        self.selected_item = None
        self.video_player_widget.scene.blockSignals(True)
        self.video_player_widget.scene.clearSelection()
        self.video_player_widget.scene.blockSignals(False)
        self.text_editor_widget.clear_selection()

    def on_scene_selection_changed(self):
        selected = [i for i in self.video_player_widget.scene.selectedItems() if isinstance(i, OverlayItem)]

        if selected:
            item = selected[0]
            self.selected_item = item
            self.composing_new_text = False
            self.text_editor_widget.load_item(item)

            if item in self.overlay_items:
                # Guard against a signal loop when re-syncing the selected row
                self.text_editor_widget.blockSignals(True)
                self.text_editor_widget.set_selected_row(self.overlay_items.index(item))
                self.text_editor_widget.blockSignals(False)
        elif self.selected_item:
            # Click on an empty area of the player
            self.clear_text_selection()

    def on_list_selection_changed(self, row):
        if 0 <= row < len(self.overlay_items):
            item = self.overlay_items[row]
            self.selected_item = item
            self.composing_new_text = False

            # Block the scene signals so a reverse trigger does not overwrite selected_item
            scene = self.video_player_widget.scene
            scene.blockSignals(True)
            scene.clearSelection()
            item.setSelected(True)
            scene.blockSignals(False)

            self.text_editor_widget.load_item(item)

    def on_control_properties_changed(self):
        item = self.selected_item
        if not item:
            return
        props = self.text_editor_widget.get_properties()
        if not item.has_text_style:
            props = {"opacity": props["opacity"]}
        elif self.composing_new_text:
            # 12062026 The text field belongs to the next text; only size, rotation and opacity apply here
            del props["text"]
        item.apply_properties(props)

        if "text" in props:
            self.text_editor_widget.item(self.overlay_items.index(item)).setText(props["text"])
        self.trigger_auto_save()

    # --- Export ---
    def start_ai_processing(self):
        if not self.selected_video_path:
            QMessageBox.warning(self, _("Warning"), _("Please load a video from the main interface first."))
            return

        cap = cv2.VideoCapture(self.selected_video_path)
        if not cap.isOpened():
            QMessageBox.critical(self, _("Error"), _("Cannot open loaded video."))
            return
        video_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        video_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()

        overlay_image = render_overlay_image(
            self.overlay_items, self.video_player_widget.video_item, video_w, video_h
        )

        folder, filename = os.path.split(self.selected_video_path)
        name, ext = os.path.splitext(filename)
        output_path = os.path.join(folder, f"{name}_watermark_output{ext}")

        ai_state = self.ai_filters_widget.get_state()

        self.export_widget.set_processing_state(True)
        self.log_message.emit(_("Starting AI processing thread..."))

        self.worker = AIProcessWorker(
            input_path=self.selected_video_path,
            output_path=output_path,
            overlay_image=overlay_image,
            use_cuda=ai_state["cuda"],
            face_blur=ai_state["face_blur"],
            face_blur_pct=ai_state["face_blur_pct"],
            face_blur_type=ai_state["face_blur_type"],
            face_blur_image_path=ai_state["face_blur_image_path"] if ai_state["face_blur_type"] == "Image" else None,
            face_blur_style=ai_state["face_blur_style"],
            face_blur_strength=ai_state["face_blur_strength"],
            bg_blur=ai_state["bg_blur"],
            bg_blur_strength=ai_state["bg_blur_strength"]
        )

        self.worker.progress.connect(self.on_worker_progress)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.start()

    def on_worker_progress(self, percent, text):
        self.export_widget.set_progress(percent, text)

    def on_worker_finished(self, success, msg):
        self.export_widget.set_processing_state(False)
        if success:
            self.export_widget.set_progress(100, _("Finished Successfully!"))
            self.log_message.emit(_("AI Processing thread completed successfully."))
            worker = getattr(self, "worker", None)
            if worker is not None:
                # 12052026 The signal is emitted from inside run(): let the thread clean up first
                worker.wait()
                self.video_processed.emit(worker.input_path, [worker.output_path])
        else:
            self.export_widget.set_progress(0, _("Error during process!"))
            self.log_message.emit(_("AI Process Error: {msg}").format(msg=msg))

    # --- Project file ---
    def get_state(self):
        texts, images = [], []
        for stack_position, item in enumerate(self.overlay_items):
            state = item.to_state()
            state['z'] = stack_position
            (texts if item.kind == "text" else images).append(state)

        return {
            'video_path': self.selected_video_path,
            'texts': texts,
            'images': images,
            'ai_filters': self.ai_filters_widget.get_state(),
        }

    def set_state(self, state):
        if not state or not isinstance(state, dict):
            return

        video_path = state.get("video_path")
        if video_path and os.path.exists(video_path):
            self.set_video_path_only(video_path)
        self._clear_overlay_items()

        for item in self._items_from_state(state):
            self._add_overlay_item(item)

        if state.get("ai_filters"):
            self.ai_filters_widget.set_state(state["ai_filters"])

    def _items_from_state(self, state):
        """Build the saved texts and pictures, in their saved stacking order."""
        entries = []  # (stacking position, tie-breaker, kind, saved values)
        for kind, key in (("text", "texts"), ("image", "images")):
            for saved in state.get(key, []):
                if isinstance(saved, dict):
                    # A file written before pictures existed has no stacking position
                    entries.append((saved.get("z", len(entries)), len(entries), kind, saved))

        for _position, _order, kind, saved in sorted(entries, key=lambda entry: entry[:2]):
            if kind == "text":
                yield TextOverlayItem.from_state(saved, self.app_font_family)
                continue
            item = ImageOverlayItem.from_state(saved)
            if item is None:
                self.log_message.emit(_("Skipped an image that is missing or unreadable: {path}").format(
                    path=saved.get("path", "")))
                continue
            yield item

    # Add on 08172026 @apacheservice68 | editor encapsulating all reset actions
    def reset_tab(self):
        # 1. Safely cancel the worker if AI is running in the background
        if hasattr(self, 'worker') and self.worker is not None:
            if self.worker.isRunning():
                self.worker.cancel()
                self.worker.quit()
                # 12052026 Wait for a clean exit: terminate() could crash the whole app
                self.worker.wait()
            # Disconnect signals to avoid callbacks on a destroyed object
            try:
                self.worker.progress.disconnect()
                self.worker.finished.disconnect()
            except (TypeError, RuntimeError):
                pass  # not connected
            self.worker = None

        # 2. Reset the data variables and the child widgets
        self.selected_video_path = ""
        self.video_source_widget.set_video_path("")
        self.overlay_items.clear()
        self.selected_item = None
        self.composing_new_text = False

        self.video_player_widget.reset_video()
        self.text_editor_widget.reset_ui()
        self.ai_filters_widget.reset_ui()
        self.export_widget.reset()  # Also reset the progress bar and the Export button

        self.log_message.emit(_("Advance Watermark Tab workspace reset."))
