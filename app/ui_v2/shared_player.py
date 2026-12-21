# Author: Banh Vinh (@apacheservices68)
"""
12212026 The one player of the v2 interface.

v1 gives every tab its own QMediaPlayer (about 25 threads and 140 MB each once it holds the video). v2 makes one of
these widgets for the whole window; a page shows it and puts its own overlay or timeline around it. It offers the
same attributes as VideoPlayerWidget (player, audio_output, slider_timeline, lbl_time, btn_*), so the v1 logic of a
tab (BasicCutTab and the others) works on it unchanged.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

from app.core.i18n import _
from app.ui.components.video_player_widget import VideoPlayerWidget


class SharedPlayerWidget(VideoPlayerWidget):
    """Viewer, timeline row and transport bar, in the v2 look. Create exactly one per window."""

    def init_ui(self):
        from PyQt6.QtMultimedia import QAudioOutput
        from PyQt6.QtMultimediaWidgets import QVideoWidget
        from app.ui.components.safe_media_player import SafeMediaPlayer

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.video_widget = QVideoWidget()
        # 12212026 Same two lines as v1: the video renders on the same layer as any overlay put on it
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, False)
        self.video_widget.setMinimumHeight(240)
        self.video_widget.setStyleSheet("background-color: black;")
        layout.addWidget(self.video_widget, 1)

        self.player = SafeMediaPlayer()  # see SafeMediaPlayer: avoids a GIL / Qt mutex freeze
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video_widget)

        # The segment timeline of a page replaces the slider (use_timeline); the slider still receives values
        self.timeline_layout = QHBoxLayout()
        self.timeline_layout.setContentsMargins(10, 6, 10, 6)
        self.slider_timeline = QSlider(Qt.Orientation.Horizontal)
        self.slider_timeline.setRange(0, 0)
        self.timeline_layout.addWidget(self.slider_timeline, 1)
        layout.addLayout(self.timeline_layout)

        bar = QHBoxLayout()
        bar.setContentsMargins(10, 4, 10, 8)
        bar.setSpacing(6)
        self.lbl_time = QLabel("00:00:00.000 / 00:00:00.000")
        self.lbl_time.setObjectName("mono")
        self.btn_prev_seg = QPushButton(_("Prev segment"))
        self.btn_play_pause = QPushButton("Play")
        self.btn_play_pause.setProperty("accent", True)
        self.btn_play_pause.setToolTip(_("Play (Space)"))
        self.btn_next_seg = QPushButton(_("Next segment"))
        self.btn_set_start = QPushButton(_("Set start ["))
        self.btn_set_end = QPushButton(_("Set end ]"))
        self.btn_prev_seg.setToolTip(_("Previous Segment"))
        self.btn_next_seg.setToolTip(_("Next Segment"))
        self.btn_set_start.setToolTip(_("Set Start ["))
        self.btn_set_end.setToolTip(_("Set End ]"))
        self.btn_mute = QPushButton("🔈")
        self.btn_mute.setCheckable(True)
        self.btn_mute.setToolTip(_("Mute / Unmute"))
        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(100)
        self.slider_volume.setFixedWidth(100)
        self.slider_volume.setToolTip(_("Volume"))
        self.btn_help_close = QPushButton("?")
        self.btn_help_close.setToolTip(_("Help"))

        bar.addWidget(self.lbl_time)
        bar.addSpacing(8)
        for widget in (self.btn_prev_seg, self.btn_play_pause, self.btn_next_seg):
            bar.addWidget(widget)
        bar.addSpacing(8)
        bar.addWidget(self.btn_set_start)
        bar.addWidget(self.btn_set_end)
        bar.addStretch()
        bar.addWidget(self.btn_mute)
        bar.addWidget(self.slider_volume)
        bar.addWidget(self.btn_help_close)
        layout.addLayout(bar)

        # Same wiring as VideoPlayerWidget.init_ui
        self.btn_mute.toggled.connect(self.on_mute_toggled)
        self.slider_volume.valueChanged.connect(self.on_volume_changed)
