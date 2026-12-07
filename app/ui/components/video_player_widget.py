# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QSlider, QLabel, QPushButton
)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from app.ui.components.safe_media_player import SafeMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtCore import Qt, QUrl

from app.core.control import KeyboardSeekController, KeyboardVolumeController
from app.core.i18n import _
from app.ui.utils import show_first_frame
from app.ui.components.icon_button import IconButton

class VideoPlayerWidget(QWidget):
    def __init__(self, main_window=None, parent=None, compact=False):
        super().__init__()
        self.main_window = main_window
        self.compact = compact
        self.is_slider_moving = False
        self.init_ui()
        self.seek_controller = KeyboardSeekController(self.player, self)
        self.volume_controller = KeyboardVolumeController(self.player, self, self.slider_volume)

    def init_ui(self):
        player_group = QGroupBox(_("Video Player"))
        player_layout = QVBoxLayout()

        self.video_widget = QVideoWidget()
        # These 2 lines force QVideoWidget to render on the same layer as the overlay
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, False)
        
        self.video_widget.setMinimumHeight(480)
        self.video_widget.setStyleSheet("background-color: black;")
        player_layout.addWidget(self.video_widget, 1)

        self.player = SafeMediaPlayer()  # 12072026 see SafeMediaPlayer: avoids a GIL / Qt mutex freeze
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video_widget)

        self.timeline_layout = timeline_layout = QHBoxLayout()
        self.slider_timeline = QSlider(Qt.Orientation.Horizontal)
        self.slider_timeline.setRange(0, 0)
        self.lbl_time = QLabel("00:00:00.000 / 00:00:00.000")
        timeline_layout.addWidget(self.slider_timeline, 1)
        timeline_layout.addWidget(self.lbl_time)
        player_layout.addLayout(timeline_layout)

        controls_layout = QHBoxLayout()
        if self.compact:
            self.btn_play_pause = IconButton("Play", states={
                "Play": ("▶️", _("Play (Space)")),
                "Pause": ("⏸️", _("Pause (Space)")),
            })
            self.btn_set_start = IconButton("🟢[", _("Set Start ["))
            self.btn_set_end = IconButton("]🔴", _("Set End ]"))
            self.btn_prev_seg = IconButton("⏮️", _("Previous Segment"))
            self.btn_next_seg = IconButton("⏭️", _("Next Segment"))
        else:
            self.btn_play_pause = QPushButton("Play")
            self.btn_set_start = QPushButton(_("Set Start ["))
            self.btn_set_end = QPushButton(_("Set End ]"))
            self.btn_prev_seg = QPushButton(_("< Prev Segment"))
            self.btn_next_seg = QPushButton(_("Next Segment >"))
        self.btn_help_close = IconButton("❓")

        controls_layout.addWidget(self.btn_play_pause)
        controls_layout.addWidget(self.btn_set_start)
        controls_layout.addWidget(self.btn_set_end)
        controls_layout.addWidget(self.btn_prev_seg)
        controls_layout.addWidget(self.btn_next_seg)
        controls_layout.addStretch()

        # Volume Controls
        self.btn_mute = IconButton("🔈")
        self.btn_mute.setCheckable(True)
        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(100)
        self.slider_volume.setFixedWidth(100)

        controls_layout.addWidget(self.btn_mute)
        controls_layout.addWidget(self.slider_volume)
        controls_layout.addWidget(self.btn_help_close)

        player_layout.addLayout(controls_layout)
        player_group.setLayout(player_layout)

        if self.compact:
            self.btn_mute.setToolTip(_("Mute / Unmute"))
            self.slider_volume.setToolTip(_("Volume"))
            self.btn_help_close.setToolTip(_("Help"))

        main_layout = QVBoxLayout(self)
        if self.compact:
            main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(player_group)
        self.setLayout(main_layout)

        # Connect signals
        self.btn_mute.toggled.connect(self.on_mute_toggled)
        self.slider_volume.valueChanged.connect(self.on_volume_changed)

    def use_timeline(self, timeline):
        """Show `timeline` instead of the default slider (the slider still receives values but is hidden)."""
        self.timeline_layout.replaceWidget(self.slider_timeline, timeline)
        self.timeline_layout.setStretchFactor(timeline, 1)
        self.slider_timeline.hide()
        timeline.bind_player(self.player)

    def on_mute_toggled(self, is_muted):
        self.audio_output.setMuted(is_muted)
        self.btn_mute.setText("🔇" if is_muted else "🔈")

    def on_volume_changed(self, value):
        self.audio_output.setVolume(value / 100.0)

    def on_slider_pressed(self):
        self.is_slider_moving = True

    def on_slider_released(self):
        self.is_slider_moving = False
        self.player.setPosition(self.slider_timeline.value())

    def on_slider_moved(self, position):
        self.player.setPosition(position)

    def load_video(self, video_path):
        if video_path:
            self.player.setSource(QUrl.fromLocalFile(video_path))
            show_first_frame(self.player)

    def reset_player(self):
        self.player.pause()
        self.player.setSource(QUrl())
        self.slider_timeline.setValue(0)
        self.lbl_time.setText("00:00:00.000 / 00:00:00.000")
        self.btn_play_pause.setText("Play")
