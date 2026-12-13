# Author: Banh Vinh (@apacheservices68)
import os

from PyQt6.QtWidgets import (
    QFileDialog, QGroupBox, QHBoxLayout, QLabel, QRadioButton, QSizePolicy, QVBoxLayout, QWidget,
)

from app.core.i18n import _
from app.services.audio_fix_service import MODE_PREVENT_GIF, MODE_REPLACE_AUDIO
from app.ui.components.icon_button import IconButton, action_row

AUDIO_FILTER = "Audio Files (*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.opus);;All Files (*)"


class AudioFixWidget(QWidget):
    """Block that gives a silent video an audio track (Telegram turns silent videos into GIFs)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.audio_path = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        group = QGroupBox(_("Audio Fix (prevent gif)"))
        group_layout = QVBoxLayout()

        self.rb_prevent = QRadioButton(_("Prevent GIF (add a silent track)"))
        self.rb_prevent.setChecked(True)
        self.rb_replace = QRadioButton(_("Replace with audio"))
        group_layout.addWidget(self.rb_prevent)
        group_layout.addWidget(self.rb_replace)

        self.file_row = QWidget()
        row = QHBoxLayout(self.file_row)
        row.setContentsMargins(20, 0, 0, 0)
        self.lbl_file = QLabel(_("No file selected."))
        self.lbl_file.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.btn_browse = IconButton("📂", _("Browse..."))
        row.addWidget(self.lbl_file, 1)
        row.addWidget(self.btn_browse)
        group_layout.addWidget(self.file_row)

        # 13122026 The run button lives inside the block
        self.btn_run = IconButton("🎞️", _("Run Audio Fix"))
        group_layout.addLayout(action_row(self.btn_run))

        group.setLayout(group_layout)
        layout.addWidget(group)

        self.rb_replace.toggled.connect(self.update_state)
        self.btn_browse.clicked.connect(self.browse)
        self.update_state()

    @property
    def mode(self) -> str:
        return MODE_REPLACE_AUDIO if self.rb_replace.isChecked() else MODE_PREVENT_GIF

    def update_state(self, *args):
        self.file_row.setEnabled(self.rb_replace.isChecked())

    def can_run(self) -> bool:
        return self.mode == MODE_PREVENT_GIF or bool(self.audio_path)

    def browse(self):
        path, _filter = QFileDialog.getOpenFileName(self, _("Select Audio File"), "", AUDIO_FILTER)
        if path:
            self.set_audio_path(path)

    def set_audio_path(self, path):
        self.audio_path = path
        self.lbl_file.setText(os.path.basename(path) if path else _("No file selected."))
        self.lbl_file.setToolTip(path or "")

    def reset_ui(self):
        self.rb_prevent.setChecked(True)
        self.set_audio_path(None)
