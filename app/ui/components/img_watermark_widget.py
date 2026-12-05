# Author: Banh Vinh (@apacheservices68)
# Added on 08132026: Import necessary libraries
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QCheckBox, QLineEdit, QFileDialog, QLabel
)
from app.ui.components.icon_button import IconButton
from app.core.i18n import _

# Added on 08132026: Define the image watermark widget
class ImgWatermarkWidget(QWidget):
    # Added on 08132026: Initialize the widget
    def __init__(self, parent=None):
        # Added on 08132026: Call parent constructor
        super().__init__(parent)
        # Added on 08132026: Initialize the UI
        self.init_ui()

    # Added on 08132026: Initialize the UI
    def init_ui(self):
        # Added on 08132026: Create the main layout
        layout = QVBoxLayout(self)
        # Added on 08132026: Remove margins
        layout.setContentsMargins(0, 5, 0, 0)

        # Added on 08132026: Create checkbox to enable/disable image watermark
        self.chk_use_image = QCheckBox(_("Use Image Watermark"))
        # Added on 08132026: Connect the toggled signal
        self.chk_use_image.toggled.connect(self.on_toggle_image_watermark)
        # Added on 08132026: Add to layout
        layout.addWidget(self.chk_use_image)

        # Added on 08132026: Create a container widget for the file picker
        self.file_picker_widget = QWidget()
        # Added on 08132026: Create layout for the file picker
        file_picker_layout = QHBoxLayout(self.file_picker_widget)
        # Added on 08132026: Remove margins
        file_picker_layout.setContentsMargins(0, 0, 0, 0)

        # Added on 08132026: Create line edit for the file path
        self.txt_image_path = QLineEdit()
        # Added on 08132026: Set as read-only
        self.txt_image_path.setReadOnly(True)
        # Added on 08132026: Add to layout
        file_picker_layout.addWidget(self.txt_image_path)

        # Added on 08132026: Create _("Browse...") button
        btn_browse = IconButton("📂", _("Browse..."))
        # Added on 08132026: Connect click signal
        btn_browse.clicked.connect(self.browse_image)
        # Added on 08132026: Add to layout
        file_picker_layout.addWidget(btn_browse)

        # Added on 08132026: Add file picker widget to the main layout
        layout.addWidget(self.file_picker_widget)

        # Added on 08132026: Hide the file picker widget initially
        self.file_picker_widget.setVisible(False)

    # Added on 08132026: Handle the checkbox toggle event
    def on_toggle_image_watermark(self, checked):
        # Added on 08132026: Show/Hide the file picker widget
        self.file_picker_widget.setVisible(checked)
        # Added on 08132026: If unchecked, clear the path
        if not checked:
            # Added on 08132026: Clear text
            self.txt_image_path.clear()

    # Added on 08132026: Handle the _("Browse...") button click event
    def browse_image(self):
        # Added on 08132026: Open file dialog
        file_path, _unused = QFileDialog.getOpenFileName(self, _("Select Watermark Image"), "", _("Image Files (*.png *.jpg *.jpeg *.bmp)"))
        # Added on 08132026: If a file was selected
        if file_path:
            # Added on 08132026: Set the file path
            self.txt_image_path.setText(file_path)

    def reset_ui(self):
        # 12052026 Unchecking also hides the picker and clears the path
        self.chk_use_image.setChecked(False)
        self.txt_image_path.clear()
