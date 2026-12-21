# Author: Banh Vinh (@apacheservices68)
"""
12212026 The one player of the v2 interface.

v1 gives every tab its own QMediaPlayer (about 25 threads and 140 MB each once it holds the video). v2 makes one
PlayerEngine (player + audio output + video widget) for the whole window. Each page has its own PlayerViewV2: the
transport bar and timeline row of that page, with the same attributes as VideoPlayerWidget, so the v1 logic of a
tab works on it unchanged. The video widget is a single widget that moves into the page that is open (claim), and
the position, volume and mute state go with it, because they belong to the engine.
"""
from PyQt6.QtCore import QObject, Qt, QUrl
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

from app.core.i18n import _
from app.ui.components.safe_media_player import SafeMediaPlayer
from app.ui.components.video_player_widget import VideoPlayerWidget
from app.ui.utils import get_formatted_time_str, show_first_frame


class PlayerEngine(QObject):
    """Exactly one per window. Holds the media player, the audio output and the video widget."""

    def __init__(self, parent_widget=None):
        super().__init__(parent_widget)
        self.video_widget = QVideoWidget(parent_widget)
        # 12212026 Same two lines as v1: the video renders on the same layer as any overlay put on it
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, False)
        self.video_widget.setMinimumHeight(240)
        self.video_widget.setStyleSheet("background-color: black;")
        self.video_widget.hide()  # until a page claims it
        self.player = SafeMediaPlayer()  # see SafeMediaPlayer: avoids a GIL / Qt mutex freeze
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.player.setVideoOutput(self.video_widget)
        self.loaded_path = ""

    def load(self, path: str) -> bool:
        """Give the player a video. Returns False (and keeps the position) when it already holds that video."""
        if not path or path == self.loaded_path:
            return False
        self.player.setSource(QUrl.fromLocalFile(path))
        show_first_frame(self.player)
        self.loaded_path = path
        return True

    def use_widget(self):
        """Draw the video in the video widget (the Crop page moves it to its own graphics item)."""
        if self.player.videoOutput() is not self.video_widget:
            self.player.setVideoOutput(self.video_widget)

    def forget(self):
        """The workspace was reset: the next load always sets the source again."""
        self.loaded_path = ""


class PlayerViewV2(VideoPlayerWidget):
    """Viewer slot, timeline row and transport bar of one page, on top of the window's PlayerEngine."""

    def __init__(self, engine: PlayerEngine, main_window=None):
        self.engine = engine  # init_ui needs it, and VideoPlayerWidget.__init__ calls init_ui
        super().__init__(main_window, compact=True)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.video_widget = self.engine.video_widget
        self.player = self.engine.player
        self.audio_output = self.engine.audio_output
        self.viewer_layout = QVBoxLayout()  # the video widget is put here by claim()
        self.viewer_layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.viewer_layout, 1)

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

    # ----- sharing -----
    def claim(self):
        """Show the video in this page and bring this page's controls up to date with the engine."""
        video = self.engine.video_widget
        self.engine.use_widget()  # the Crop page draws the video in a graphics view instead
        if video.parentWidget() is not self or self.viewer_layout.indexOf(video) < 0:
            self.viewer_layout.addWidget(video)
        video.show()
        for widget, setter in ((self.btn_mute, lambda: self.btn_mute.setChecked(self.audio_output.isMuted())),
                               (self.slider_volume,
                                lambda: self.slider_volume.setValue(round(self.audio_output.volume() * 100)))):
            widget.blockSignals(True)
            setter()
            widget.blockSignals(False)
        self.btn_mute.setText("🔇" if self.audio_output.isMuted() else "🔈")
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play_pause.setText("Pause" if playing else "Play")
        duration = self.player.duration()
        self.slider_timeline.setRange(0, duration)
        self.slider_timeline.setValue(self.player.position())
        self.lbl_time.setText(get_formatted_time_str(self.player.position(), duration))

    def load_video(self, video_path):
        self.engine.load(video_path)

    def reset_player(self):
        super().reset_player()
        self.engine.forget()
