# Author: Banh Vinh (@apacheservices68)
"""
12212026 The one player of the v2 interface.

v1 gives every tab its own QMediaPlayer (about 25 threads and 140 MB each once it holds the video). v2 makes one
PlayerEngine (player + audio output + video widget) for the whole window. Each page has its own PlayerViewV2: the
transport bar and timeline row of that page, with the same attributes as VideoPlayerWidget, so the v1 logic of a
tab works on it unchanged. The video widget is a single widget that moves into the page that is open (claim), and
the position, volume and mute state go with it, because they belong to the engine.
"""
from PyQt6.QtCore import Q_ARG, QObject, Qt, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoFrame
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

from app.core.i18n import _
from app.ui.components.safe_media_player import SafeMediaPlayer
from app.ui.components.video_player_widget import VideoPlayerWidget
from app.ui.utils import get_formatted_time_str, show_first_frame
from app.ui_v2.transport_bar import TransportBar
from app.ui_v2.viewer_tools import SpeedButton, ZoomButton
from app.ui_v2.zoom import ActualSizeView


class EnginePlayer(SafeMediaPlayer):
    def set_rate(self, rate: float):
        """12222026 Queued like the other calls of SafeMediaPlayer, so it cannot freeze with the audio thread."""
        self._queue("setPlaybackRate", Q_ARG(float, rate))


class PlayerEngine(QObject):
    """Exactly one per window. Holds the media player, the audio output and the video widget."""

    speed_changed = pyqtSignal(float)
    zoom_changed = pyqtSignal(bool)  # True: 1:1, False: fit
    SPEED_MIN, SPEED_MAX, SPEED_STEP = 0.2, 10.0, 0.1

    def __init__(self, parent_widget=None):
        super().__init__(parent_widget)
        self.video_widget = QVideoWidget(parent_widget)
        # 12212026 Same two lines as v1: the video renders on the same layer as any overlay put on it
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)
        self.video_widget.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, False)
        self.video_widget.setMinimumHeight(240)
        self.video_widget.setStyleSheet("background-color: black;")
        # 12222026 A click on the video leaves the text field that was being typed in, so Space plays again
        self.video_widget.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.video_widget.hide()  # until a page claims it
        self.player = EnginePlayer()  # see SafeMediaPlayer: avoids a GIL / Qt mutex freeze
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self._outputs = []  # 12282026 every widget or item the video was drawn on
        self.draw_on(self.video_widget)
        self.loaded_path = ""
        self.speed = 1.0
        self.actual_size = False
        self.actual_view = ActualSizeView(parent_widget)  # takes the place of the video widget in 1:1
        self.actual_view.hide()

    def set_actual_size(self, actual: bool):
        """12222026 1:1 or fit, for every page; the open page draws itself again on zoom_changed."""
        if actual != self.actual_size:
            self.actual_size = actual
            self.zoom_changed.emit(actual)

    def set_speed(self, speed: float):
        """12222026 Playback speed of the preview, kept for the next video too. No export reads it."""
        speed = round(max(self.SPEED_MIN, min(speed, self.SPEED_MAX)), 1)
        if speed == self.speed:
            return
        self.speed = speed
        self.player.set_rate(speed)
        self.speed_changed.emit(speed)

    def load(self, path: str) -> bool:
        """Give the player a video. Returns False (and keeps the position) when it already holds that video."""
        if not path or path == self.loaded_path:
            return False
        self.player.setSource(QUrl.fromLocalFile(path))
        show_first_frame(self.player)
        self.loaded_path = path
        self.clear_pictures()
        return True

    def draw_on(self, output):
        """12282026 The only way to move the video to another widget or item, so that clear_pictures knows them all."""
        if output not in self._outputs:
            self._outputs.append(output)
        if self.player.videoOutput() is not output:
            self.player.setVideoOutput(output)

    def clear_pictures(self):
        """
        12282026 Qt empties only the output in use when the source changes. The others keep the last frame they got, and
        a closed video was seen again on every page that had shown it.
        """
        for output in self._outputs:
            output.videoSink().setVideoFrame(QVideoFrame())

    def use_widget(self):
        """Draw the video in the widget of the Cut and Audio pages; the other pages have a graphics item of their own."""
        output = self.actual_view.video_item if self.actual_size else self.video_widget
        self.draw_on(output)

    def forget(self):
        """The workspace was reset: the next load always sets the source again."""
        self.loaded_path = ""
        self.clear_pictures()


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

        self.lbl_time = QLabel("00:00:00.000 / 00:00:00.000")
        self.lbl_time.setObjectName("mono")
        self.btn_prev_seg = QPushButton(_("Prev segment"))
        self.btn_play_pause = QPushButton("Play")
        self.btn_play_pause.setToolTip(_("Play (Space)"))
        self.btn_next_seg = QPushButton(_("Next segment"))
        self.btn_set_start = QPushButton(_("Set start (I)"))
        self.btn_set_end = QPushButton(_("Set end (O)"))
        self.btn_prev_seg.setToolTip(_("Previous Segment"))
        self.btn_next_seg.setToolTip(_("Next Segment"))
        self.btn_set_start.setToolTip(_("Set the start of the segment at the playhead (key I)"))
        self.btn_set_end.setToolTip(_("Set the end of the segment at the playhead (key O)"))
        self.btn_mute = QPushButton("🔈")
        self.btn_mute.setCheckable(True)
        self.btn_mute.setToolTip(_("Mute / Unmute"))
        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(100)
        self.slider_volume.setFixedWidth(80)
        self.slider_volume.setToolTip(_("Volume"))
        self.btn_help_close = QPushButton("?")
        self.btn_help_close.setToolTip(_("Help"))

        self.btn_speed, self.btn_zoom = SpeedButton(self.engine), ZoomButton(self.engine)
        self.transport = TransportBar(
            [self.lbl_time, self.btn_speed, self.btn_zoom],
            [self.btn_prev_seg, self.btn_play_pause, self.btn_next_seg, self.btn_set_start, self.btn_set_end],
            [self.btn_mute, self.slider_volume, self.btn_help_close])
        layout.addWidget(self.transport)

        # Same wiring as VideoPlayerWidget.init_ui
        self.btn_mute.toggled.connect(self.on_mute_toggled)
        self.slider_volume.valueChanged.connect(self.on_volume_changed)

    # ----- sharing -----
    def claim(self):
        """Show the video in this page and bring this page's controls up to date with the engine."""
        video, other = self.engine.video_widget, self.engine.actual_view
        if self.engine.actual_size:
            video, other = other, video
        other.hide()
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
