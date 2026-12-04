import os
from PyQt6.QtWidgets import QWidget, QGroupBox, QHBoxLayout, QLabel, QPushButton, QFileDialog, QSizePolicy
from PyQt6.QtCore import Qt, pyqtSignal

from app.ui.components.icon_button import IconButton

class VideoSourceWidget(QWidget):
    # Signal phát ra đường dẫn file video khi người dùng chọn xong file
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

        file_group = QGroupBox("Video Input Source")
        file_layout = QHBoxLayout()

        self.lbl_video_path = QLabel("No video selected. Click 'Open Video' to select one.")
        # Cố định chiều cao 1 hoặc 2 dòng, phần tên/đường dẫn dư ra bị cắt (overflow hidden)
        # để không đẩy video player xuống che mất control bar
        self.lbl_video_path.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_video_path.ensurePolished()
        self.lbl_video_path.setFixedHeight(self.lbl_video_path.fontMetrics().lineSpacing() * (1 if self.single_line else 2) + 4)
        # Ignored: độ dài text không làm giãn chiều ngang của layout
        self.lbl_video_path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        if self.compact:
            self.btn_open = IconButton("📂", "Open Video")
        else:
            self.btn_open = QPushButton("Open Video")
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
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video File",
            "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.flv *.MOV);;All Files (*)"
        )
        if file_path:
            self.file_selected.emit(file_path)

    def set_video_path(self, path: str):
        """Cập nhật giao diện hiển thị đường dẫn video"""
        self.selected_file = path
        if path:
            filename = os.path.basename(path)
            separator = "  —  " if self.single_line else "\n"
            self.lbl_video_path.setText(f"Selected: {filename}{separator}Full Path: {path}")
            self.lbl_video_path.setToolTip(path)
        else:
            self.lbl_video_path.setText("No video selected. Click 'Open Video' to select one.")
            self.lbl_video_path.setToolTip("")

    def get_video_path(self) -> str:
        """Lấy đường dẫn video hiện tại"""
        return self.selected_file