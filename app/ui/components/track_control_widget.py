# Author: Banh Vinh (@apacheservices68)
# app/ui/components/track_control_widget.py
from PyQt6.QtWidgets import QWidget, QGroupBox, QHBoxLayout

from app.ui.components.icon_button import IconButton
from app.core.i18n import _

class TrackControlWidget(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.tracks = []
        self.is_audio_discarded = False
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox(_("Tracks"))
        layout = QHBoxLayout(group)
        main_layout.addWidget(group)

        self.btn_tracks_status = IconButton("")
        self.set_track_count(0, 0)
        self.btn_toggle_audio = IconButton("Keep audio", states={
            "Keep audio": ("🔊", _("Keep audio (click to discard)")),
            "Discard audio": ("🔇", _("Discard audio (click to keep)")),
        })
        self.btn_toggle_audio.setCheckable(True)
        self.btn_toggle_audio.setChecked(False)

        layout.addWidget(self.btn_tracks_status)
        layout.addWidget(self.btn_toggle_audio)

    def set_track_count(self, enabled: int, total: int):
        self.btn_tracks_status.setText(f"🎞️ {enabled}/{total}")
        self.btn_tracks_status.setToolTip(_("Tracks ({enabled}/{total})").format(enabled=enabled, total=total))

    def set_audio_discarded(self, discarded: bool):
        self.is_audio_discarded = discarded
        self.btn_toggle_audio.setChecked(discarded)
        self.btn_toggle_audio.setText("Discard audio" if discarded else "Keep audio")
