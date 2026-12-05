# Author: Banh Vinh (@apacheservices68)
import os
from PyQt6.QtWidgets import QWidget, QGroupBox, QHBoxLayout, QLabel, QPushButton, QFileDialog, QSizePolicy
from PyQt6.QtCore import Qt, pyqtSignal

from app.ui.components.icon_button import IconButton
from app.core.i18n import _

class VideoSourceWidget(QWidget):
    # Signal carrying the video file path once the user has picked a file
    file_selected = pyqtSignal(str)

    def __init__(self, parent=None, compact=False, single_line=False):
        super().__init__(parent)
        self.compact = compact
        self.single_line = single_line
        self.selected_file = ""
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        file_group = QGroupBox(_("Video Input Source"))
        file_layout = QHBoxLayout()

        self.lbl_video_path = QLabel(_("No video selected. Click 'Open Video' to select one."))
        # Fixed height of 1 or 2 lines; excess name/path text is clipped (overflow hidden)
        # so the video player is not pushed down over the control bar
        self.lbl_video_path.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_video_path.ensurePolished()
        self.lbl_video_path.setFixedHeight(self.lbl_video_path.fontMetrics().lineSpacing() * (1 if self.single_line else 2) + 4)
        # Ignored: the text length does not stretch the layout horizontally
        self.lbl_video_path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        if self.compact:
            self.btn_open = IconButton("📂", _("Open Video"))
        else:
            self.btn_open = QPushButton(_("Open Video"))
        self.btn_open.setObjectName("btn_open")
        self.btn_open.clicked.connect(self.open_video_dialog)

        file_layout.addWidget(self.lbl_video_path, 1)
        file_layout.addWidget(self.btn_open)
        file_group.setLayout(file_layout)

        if self.single_line:
            margins = file_layout.contentsMargins()
            file_layout.setContentsMargins(margins.left(), 2, margins.right(), 2)

        main_layout.addWidget(file_group)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def open_video_dialog(self):
        file_path, _filter = QFileDialog.getOpenFileName(
            self,
            _("Select Video File"),
            "",
            _("Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.MOV);;All Files (*)")
        )
        if file_path:
            self.file_selected.emit(file_path)

    def set_video_path(self, path: str):
        """Update the video path display"""
        self.selected_file = path
        if path:
            filename = os.path.basename(path)
            separator = "  —  " if self.single_line else "\n"
            self.lbl_video_path.setText(_("Selected: {name}{separator}Full Path: {path}").format(
                name=filename, separator=separator, path=path))
            self.lbl_video_path.setToolTip(path)
        else:
            self.lbl_video_path.setText(_("No video selected. Click 'Open Video' to select one."))
            self.lbl_video_path.setToolTip("")

    def get_video_path(self) -> str:
        """Get the current video path"""
        return self.selected_file