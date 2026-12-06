# Author: Banh Vinh (@apacheservices68)
from datetime import datetime
import os
import cv2
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QMessageBox, QFileDialog
from PyQt6.QtCore import pyqtSignal, QUrl
from PyQt6.QtGui import QFontDatabase

from app.services.ai_process_worker import AIProcessWorker
from app.services.text_overlay_renderer import render_text_overlay_image
from app.ui.components.video_player_preview_widget import VideoPlayerPreviewWidget, DraggableTextItem
from app.ui.components.text_overlay_editor_widget import TextOverlayEditorWidget
from app.ui.components.ai_filters_widget import AIFiltersWidget
from app.ui.components.export_pipeline_widget import ExportPipelineWidget
from app.ui.components.video_source_widget import VideoSourceWidget
from app.core.constants import UI_LAYOUT
from app.core.helpers import check_cuda_support
from app.core.watermark_constants import (
    DEFAULT_FONT_PATH, DEFAULT_FONT_FAMILY, 
    DEFAULT_VIDEO_WIDTH, DEFAULT_VIDEO_HEIGHT
)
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
        self.text_items = []
        self.selected_item = None
        # 12062026 True right after Add: the new text is selected, but typing composes the next text
        self.composing_new_text = False
        
        self.init_ui()
        self.connect_signals()

    def trigger_auto_save(self):
        self.auto_save_needed.emit()

    def connect_signals(self):
        self.video_player_widget.scene.selectionChanged.connect(self.on_scene_selection_changed)
        self.text_editor_widget.add_text_overlay.connect(self.add_new_text_overlay)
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

    def reset_tab(self):
        self.selected_video_path = ""
        self.video_player_widget.reset_video()
        
        for item in self.text_items:
            try:
                self.video_player_widget.scene.removeItem(item)
            except Exception:
                pass
        self.text_items.clear()
        self.text_editor_widget.clear_overlays()
        self.selected_item = None

    def set_video_path_only(self, path):
        self.selected_video_path = path
        if hasattr(self, 'video_source_widget'):
            self.video_source_widget.set_video_path(path)
        self.video_player_widget.set_video(path)

        for item in self.text_items:
            try:
                self.video_player_widget.scene.removeItem(item)
            except Exception:
                pass
        self.text_items.clear()
        self.text_editor_widget.clear_overlays()
        self.selected_item = None

    def add_new_text_overlay(self):
        # Use the content and properties currently entered; assign an automatic name only if left empty
        props = self.text_editor_widget.get_properties()
        if not props["text"].strip():
            props["text"] = _("Text {number}").format(number=len(self.text_items) + 1)
        text_val = props["text"]
        item = DraggableTextItem(font_family=self.app_font_family, **props)
        
        item.setZValue(100 + len(self.text_items))
        item.setPos(50 + len(self.text_items) * 15, 50 + len(self.text_items) * 15)
        
        self.video_player_widget.scene.addItem(item)
        self.text_items.append(item)
        
        self.text_editor_widget.add_overlay_item(text_val)
        # 12062026 Select the new text so size, rotation and opacity act on it at once
        self.select_new_text(item, len(self.text_items) - 1)
        self.log_message.emit(_("Added text overlay: '{text_val}'").format(text_val=text_val))
        self.trigger_auto_save()

    def delete_selected_text(self):
        # Prefer the item of the row selected in list_widget
        current_row = -1
        if hasattr(self.text_editor_widget, "list_widget"):
            current_row = self.text_editor_widget.list_widget.currentRow()

        target_item = None
        if 0 <= current_row < len(self.text_items):
            target_item = self.text_items[current_row]
        elif self.selected_item in self.text_items:
            target_item = self.selected_item

        if not target_item or target_item not in self.text_items:
            QMessageBox.warning(self, _("Warning"), _("Please select a text overlay to delete first."))
            return

        idx = self.text_items.index(target_item)
        
        # Remove from the list and the UI list
        self.text_items.pop(idx)
        self.text_editor_widget.take_item(idx)

        # Remove from the QGraphicsScene
        try:
            self.video_player_widget.scene.removeItem(target_item)
        except Exception:
            pass

        self.clear_text_selection()
        self.log_message.emit(_("Deleted selected text overlay."))
        self.trigger_auto_save()

    def select_new_text(self, item, row):
        """Select a text just added; the text field stays empty so typing composes the next text."""
        self.selected_item = item
        self.composing_new_text = True
        scene = self.video_player_widget.scene
        scene.blockSignals(True)
        scene.clearSelection()
        item.setSelected(True)
        scene.blockSignals(False)
        self.text_editor_widget.select_row_with_empty_text(row)

    def on_text_item_released(self, item):
        """A click or drag on the selected text means the user now wants to edit it."""
        if self.composing_new_text and item is self.selected_item:
            self.composing_new_text = False
            self.text_editor_widget.set_properties(
                item.toPlainText(), item.font_size, item.angle, item.opacity_val
            )

    def clear_text_selection(self):
        self.composing_new_text = False
        self.selected_item = None
        self.video_player_widget.scene.blockSignals(True)
        self.video_player_widget.scene.clearSelection()
        self.video_player_widget.scene.blockSignals(False)
        self.text_editor_widget.clear_selection()

    def on_scene_selection_changed(self):
        selected = self.video_player_widget.scene.selectedItems()
        text_selected = [i for i in selected if isinstance(i, DraggableTextItem)]

        if text_selected:
            item = text_selected[0]
            self.selected_item = item
            self.composing_new_text = False

            self.text_editor_widget.set_properties(
                item.toPlainText(), item.font_size, item.angle, item.opacity_val
            )

            if item in self.text_items:
                idx = self.text_items.index(item)
                # Guard against a signal loop when re-syncing the selected row
                self.text_editor_widget.blockSignals(True)
                self.text_editor_widget.set_selected_row(idx)
                self.text_editor_widget.blockSignals(False)
        elif self.selected_item:
            # Click on an empty area of the player
            self.clear_text_selection()

    def on_list_selection_changed(self, row):
        if 0 <= row < len(self.text_items):
            item = self.text_items[row]
            self.selected_item = item
            self.composing_new_text = False

            # Block the scene signals so a reverse trigger does not overwrite selected_item
            self.video_player_widget.scene.blockSignals(True)
            self.video_player_widget.scene.clearSelection()
            item.setSelected(True)
            self.video_player_widget.scene.blockSignals(False)

            self.text_editor_widget.set_properties(
                item.toPlainText(), item.font_size, item.angle, item.opacity_val
            )

    def on_control_properties_changed(self):
        if self.selected_item:
            props = self.text_editor_widget.get_properties()
            if self.composing_new_text:
                # 12062026 The text field belongs to the next text; only size, rotation and opacity apply here
                del props["text"]
            self.selected_item.update_style(**props)

            if "text" in props:
                idx = self.text_items.index(self.selected_item)
                self.text_editor_widget.item(idx).setText(props["text"])
            
            self.trigger_auto_save()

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

        overlay_image = render_text_overlay_image(
            self.text_items, self.video_player_widget.video_item, video_w, video_h
        )

        # ext = os.path.splitext(self.selected_video_path)[1]
        # output_path, _unused = QFileDialog.getSaveFileName(
        #     self, "Save AI Exported Video As", f"ai_output{ext}", f"Video Files (*{ext});;All Files (*)"
        # )

        folder, filename = os.path.split(self.selected_video_path)
        name, ext = os.path.splitext(filename)
        output_path = os.path.join(folder, f"{name}_watermark_output{ext}")
        if not output_path:
            return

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

    def get_state(self):
        text_states = []
        for item in self.text_items:
            # Get the actual position of the item on the QGraphicsScene
            # pos = item.scenePos()
            pos = item.pos() # Use .pos() to get the relative position within the QGraphicsScene
            
            text_states.append({
                'text': item.toPlainText(),
                'font_size': item.font_size,
                'angle': item.angle,
                'opacity': item.opacity_val,
                'pos_x': float(pos.x()),  # Call .x() of the QPointF
                'pos_y': float(pos.y()),  # Call .y() of the QPointF
            })
        
        state = {
            'video_path': self.selected_video_path,
            'texts': text_states,
            'ai_filters': self.ai_filters_widget.get_state(),
        }
        return state

    def set_state(self, state):
        # 1. Validate the input data
        if not state or not isinstance(state, dict):
            return

        # 2. Restore the video path using the method in this file (set_video_path_only)
        video_path = state.get("video_path")
        if video_path and os.path.exists(video_path):
            self.set_video_path_only(video_path)

        # 3. Remove the old text items shown on the QGraphicsScene
        for item in self.text_items:
            try:
                self.video_player_widget.scene.removeItem(item)
            except Exception:
                pass
        self.text_items.clear()
        self.text_editor_widget.clear_overlays()
        self.selected_item = None
        self.composing_new_text = False

        # 4. Load the text overlay list from the state
        text_states = state.get("texts", [])
        for t_state in text_states:
            if not isinstance(t_state, dict):
                continue

            item = DraggableTextItem(
                text=t_state.get("text", "Text"),
                font_size=t_state.get("font_size", 32),
                angle=t_state.get("angle", 0.0),
                opacity=t_state.get("opacity", 1.0),
                font_family=self.app_font_family
            )

            item.setPos(t_state.get("pos_x", 50.0), t_state.get("pos_y", 50.0))
            item.setZValue(100 + len(self.text_items))
            
            self.video_player_widget.scene.addItem(item)
            self.text_items.append(item)
            self.text_editor_widget.add_overlay_item(t_state.get("text", "Text"))

        # 5. Pass the AI filter settings (CUDA, face blur, BG blur) to AIFiltersWidget
        if state.get("ai_filters"):
            self.ai_filters_widget.set_state(state["ai_filters"])

    # Add on 08172026 @apacheservice68 | editor encapsulating all reset actions
    def reset_tab(self):
        # 1. Cancel the worker if AI is running in the background
        # if hasattr(self, 'worker') and self.worker and self.worker.isRunning():
        #     self.worker.cancel()  # <--- Changed terminate() to cancel()
        #     self.worker.quit()
        #     self.worker.wait(2000) 
        #     self.worker = None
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
            except Exception:
                pass
            self.worker = None

        # 2. Reset the data variables
        self.selected_video_path = ""
        if hasattr(self, 'video_source_widget'):
            self.video_source_widget.set_video_path("")
        self.text_items.clear()
        self.selected_item = None
        self.composing_new_text = False
        
        # 3. Call the reset method of each child widget
        self.video_player_widget.reset_video()
        self.text_editor_widget.reset_ui()
        self.ai_filters_widget.reset_ui()

        self.export_widget.reset()  # Also reset the progress bar and the Export button

        self.log_message.emit(_("Advance Watermark Tab workspace reset."))