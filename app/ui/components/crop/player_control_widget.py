# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QSlider, QLabel
from PyQt6.QtCore import Qt

from app.ui.components.icon_button import IconButton
from app.core.i18n import _

class PlayerControlsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        player_controls_layout = QHBoxLayout(self)
        player_controls_layout.setContentsMargins(0, 0, 0, 0)
        
        self.btn_play_pause = IconButton("Play", states={
            "Play": ("▶️", _("Play")),
            "Pause": ("⏸️", _("Pause")),
        })
        self.slider_timeline = QSlider(Qt.Orientation.Horizontal)
        self.lbl_time = QLabel("00:00:00.000 / 00:00:00.000")
        
        self.btn_mute = IconButton("Mute", states={
            "Mute": ("🔈", _("Mute")),
            "Unmute": ("🔇", _("Unmute")),
        })
        self.btn_mute.setCheckable(True)
        self.btn_mute.toggled.connect(
            lambda muted: self.btn_mute.setText("Unmute" if muted else "Mute")
        )
        
        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(100)
        self.slider_volume.setMaximumWidth(100)
        self.slider_volume.setToolTip(_("Volume"))
        
        player_controls_layout.addWidget(self.btn_play_pause)
        player_controls_layout.addWidget(self.slider_timeline)
        player_controls_layout.addWidget(self.lbl_time)
        player_controls_layout.addWidget(self.btn_mute)
        player_controls_layout.addWidget(self.slider_volume)

    def reset_ui(self):
        """Reset the whole state of the player control bar"""
        # Reset the Play/Pause button
        self.btn_play_pause.setText("Play")
        
        # Reset the timeline slider and the time label
        self.slider_timeline.blockSignals(True)
        self.slider_timeline.setRange(0, 0)
        self.slider_timeline.setValue(0)
        self.slider_timeline.blockSignals(False)
        
        self.lbl_time.setText("00:00:00.000 / 00:00:00.000")
        
        # Reset the Mute button and volume
        self.btn_mute.setChecked(False)
        
        # Signals are not blocked: the tab needs valueChanged to bring the audio output to the same level
        self.slider_volume.setValue(100)