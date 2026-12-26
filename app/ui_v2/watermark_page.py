# Author: Banh Vinh (@apacheservices68)
"""
12212026 The Watermark & AI page of the v2 interface.

It is AdvanceWatermarkTab with a new layout: text and picture overlays, AI filters and the export pipeline are the v1
widgets and v1 methods, unchanged. The preview is the v1 graphics scene (the overlays are items of it) drawing the
shared player.
"""
from PyQt6.QtCore import Qt, QSizeF
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import (
    QFrame, QGraphicsScene, QHBoxLayout, QLabel, QScrollArea, QSlider, QVBoxLayout, QWidget,
)

import app.ui.advance_watermark_tab as tab_module
import app.ui.components.ai_filters_widget as ai_module
import app.ui.components.export_pipeline_widget as export_module
import app.ui.components.text_overlay_editor_widget as overlay_module
import app.ui.components.video_player_preview_widget as preview_module
from app.core.i18n import N_, _
from app.ui.advance_watermark_tab import AdvanceWatermarkTab
from app.ui.components.ai_filters_widget import AIFiltersWidget
from app.ui.components.export_pipeline_widget import ExportPipelineWidget
from app.ui.components.text_overlay_editor_widget import TextOverlayEditorWidget
from app.ui.components.video_player_preview_widget import VideoPlayerPreviewWidget
from app.ui_v2.blur_sample import BlurSample
from app.ui_v2.cut_panels import SourceBarV2
from app.ui_v2.edited_frame import ResizableFrameView, visible_part
from app.ui_v2.label_button import LabelButton, label_buttons, wordify_labels
from app.ui_v2.output_names import dated_output
from app.ui_v2.viewer_tools import SpeedButton, ZoomButton
from app.ui_v2.widgets import ActionBar, CollapsibleSection, Panel, strip_group_titles, tighten
from app.ui_v2.zoom import leave_actual_size, show_actual_size

RIGHT_WIDTH = 400
MODULES = (ai_module, export_module, overlay_module, preview_module)


class PreviewV2(VideoPlayerPreviewWidget):
    """The v1 preview (scene, video item, overlays) on the shared player instead of one of its own."""

    def __init__(self, engine, parent=None):
        self.engine = engine  # init_ui needs it, and the v1 constructor calls init_ui
        super().__init__(parent)

    def init_ui(self):
        self.player = self.engine.player
        self.audio_output = self.engine.audio_output
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.scene = QGraphicsScene(self)
        self.scene.setSceneRect(0, 0, self.video_w, self.video_h)
        self.view = ResizableFrameView(self.scene, self)
        self.crop = None  # 12262026 see EditedFrame
        self.view.setMinimumHeight(240)
        self.view.resized.connect(self.fit_video_in_view)
        self.video_item = QGraphicsVideoItem()
        self.scene.addItem(self.video_item)
        self.video_item.setZValue(0)
        self.video_item.setPos(0, 0)
        self.video_item.setSize(QSizeF(float(self.video_w), float(self.video_h)))
        layout.addWidget(self.view, 1)

        self.player.positionChanged.connect(self.on_player_position_changed)
        self.player.durationChanged.connect(self.on_player_duration_changed)

        bar = QHBoxLayout()
        bar.setContentsMargins(10, 6, 10, 8)
        bar.setSpacing(6)
        self.btn_play_pause = LabelButton("Play", states={"Play": ("▶️", _("Play (Space)")),
                                                          "Pause": ("⏸️", _("Pause (Space)"))})
        self.btn_play_pause.clicked.connect(self.toggle_play_pause)
        self.slider_timeline = QSlider(Qt.Orientation.Horizontal)
        self.slider_timeline.setRange(0, 0)
        self.slider_timeline.sliderPressed.connect(self.on_slider_pressed)
        self.slider_timeline.sliderReleased.connect(self.on_slider_released)
        self.slider_timeline.sliderMoved.connect(self.on_slider_moved)
        self.lbl_time = QLabel("00:00:00.000 / 00:00:00.000")
        self.lbl_time.setObjectName("mono")
        self.btn_help_close = LabelButton("❓")
        self.btn_help_close.setToolTip(_("Press Ctrl + W (Windows/Linux) or Cmd + W (macOS) to close the current video."))
        from app.ui.utils import show_close_video_help
        self.btn_help_close.clicked.connect(lambda: show_close_video_help(self))
        bar.addWidget(self.btn_play_pause)
        bar.addWidget(self.slider_timeline, 1)
        bar.addWidget(self.lbl_time)
        self.btn_speed, self.btn_zoom = SpeedButton(self.engine), ZoomButton(self.engine)
        bar.addWidget(self.btn_speed)
        bar.addWidget(self.btn_zoom)
        bar.addWidget(self.btn_help_close)
        layout.addLayout(bar)

    def show_crop(self, crop):
        if crop != self.crop:
            self.crop = crop
            self.scene.setSceneRect(visible_part(self.video_item, crop))
            self.fit_video_in_view()

    def fit_video_in_view(self):
        if self.crop is not None:  # v1 has just set the whole picture (a video was loaded)
            self.scene.setSceneRect(visible_part(self.video_item, self.crop))
        if self.engine.actual_size:
            show_actual_size(self.view)
        else:
            leave_actual_size(self.view)
            super().fit_video_in_view()

    def load_source(self, path):
        self.engine.load(path)

    def reset_video(self):
        super().reset_video()
        self.engine.forget()

    def claim(self):
        """This page is open: the shared player draws into the graphics item that the overlays sit on."""
        self.engine.player.setVideoOutput(self.video_item)
        self.fit_video_in_view()


class WatermarkPageV2(AdvanceWatermarkTab):
    def init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        centre = QVBoxLayout()
        centre.setSpacing(6)
        self.video_source_widget = SourceBarV2(self, compact=True)
        self.video_source_widget.file_selected.connect(self.main_window.set_active_video)
        self.video_source_widget.close_requested.connect(self.main_window.close_video)
        centre.addWidget(self.video_source_widget)
        self.video_player_widget = PreviewV2(self.main_window.engine)
        self.player_view = self.video_player_widget  # the window calls claim() when this page opens
        centre.addWidget(self.video_player_widget, 1)
        root.addLayout(centre, 1)

        with label_buttons(*MODULES):
            self.text_editor_widget = TextOverlayEditorWidget(self)
            self.ai_filters_widget = AIFiltersWidget(self)
            self.export_widget = ExportPipelineWidget(self)
        for widget in (self.text_editor_widget, self.ai_filters_widget, self.export_widget):
            strip_group_titles(widget)
        wordify_labels(self.text_editor_widget)
        wordify_labels(self.ai_filters_widget, {"🎨": N_("Style")})
        for button in self.text_editor_widget.findChildren(LabelButton):
            if button.toolTip() == _("Add New Text Overlay"):
                button.setText(_("Add text"))

        inner = QVBoxLayout()
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(6)
        inner.addWidget(Panel(_("Text & Image Overlays"), tighten(self.text_editor_widget)))
        inner.addWidget(CollapsibleSection(_("AI Filters"), self.ai_filters_widget))  # opens when it is needed
        inner.addStretch()
        content = QWidget()
        content.setLayout(inner)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        self.options_scroll = scroll

        self.log_slot = QVBoxLayout()  # the Global Log Console is moved here while this page is open
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(6)
        right.addWidget(scroll, 1)
        # 12222026 The v1 export widget keeps its button, bar and status; only their place is new
        export = self.export_widget
        export.setParent(self)
        export.hide()
        self.action_bar = ActionBar(export.btn_start_process)
        self.action_bar.add_status(export.lbl_progress_status, export.progress_bar)
        right.addWidget(self.action_bar)
        right.addLayout(self.log_slot)
        right_box = QWidget()
        right_box.setFixedWidth(RIGHT_WIDTH)
        right_box.setLayout(right)
        root.addWidget(right_box)
        self.blur_sample = BlurSample(self)

    def showEvent(self, event):
        super().showEvent(event)
        self.blur_sample.refresh()

    def add_new_text_overlay(self):
        """v1 puts a new text near the corner of the whole video, which may be outside the cropped picture."""
        super().add_new_text_overlay()
        view = self.video_player_widget
        if view.crop is not None:
            seen, step = view.scene.sceneRect(), len(self.overlay_items) % 8
            self.overlay_items[-1].setPos(seen.x() + seen.width() * (0.05 + step * 0.02),
                                          seen.y() + seen.height() * (0.05 + step * 0.05))
            self.trigger_auto_save()

    def start_ai_processing(self):
        self.main_window.edited_frame.tell_page_only()
        with dated_output(tab_module, "AIProcessWorker", "Watermark", self.selected_video_path):
            super().start_ai_processing()

    def load_player(self, path):
        """The shared player already holds the video when another page loaded it: nothing changes, no spinner."""
        engine = self.main_window.engine
        return engine.player if engine.load(path) else None
