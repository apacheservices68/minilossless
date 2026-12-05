# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import (
    QGroupBox, QVBoxLayout, QComboBox
)
from PyQt6.QtCore import pyqtSignal

from app.ui.components.icon_button import IconButton, action_row
from app.core.i18n import N_, _

class RightRotateBlockWidget(QGroupBox):
    """
    Widget block for Rotate & Flip controls.
    """
    preview_rotate_requested = pyqtSignal(str)
    apply_rotate_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(_("Rotate & Flip"), parent)
        self.init_ui()
        self.connect_signals()

    def init_ui(self):
        """
        Initializes the user interface for the rotate and flip block.
        """
        layout = QVBoxLayout(self)

        self.rotate_options_dropdown = QComboBox()
        # 12052026 The data stays English: the player and FFmpeg service match on it, only the label is translated
        for option in (N_("None"), N_("Rotate 90°"), N_("Rotate 180°"), N_("Rotate 270°"),
                       N_("Horizontal Flip"), N_("Vertical Flip")):
            self.rotate_options_dropdown.addItem(_(option), option)
        layout.addWidget(self.rotate_options_dropdown)

        self.preview_button = IconButton("👁️", _("Preview Rotate"))
        self.apply_button = IconButton("🔄", _("Apply Rotate"))

        layout.addLayout(action_row(self.preview_button, self.apply_button))
        self.setLayout(layout)

    def connect_signals(self):
        """
        Connects widget signals to appropriate slots.
        """
        self.preview_button.clicked.connect(self.on_preview)
        self.apply_button.clicked.connect(self.on_apply)

    def on_preview(self):
        """
        Emits a signal with the selected rotation/flip option for preview.
        """
        self.preview_rotate_requested.emit(self.get_values())

    def on_apply(self):
        """
        Emits a signal with the selected rotation/flip option to be applied.
        """
        self.apply_rotate_requested.emit(self.get_values())

    def get_values(self):
        """
        Returns the currently selected rotation or flip option.

        Returns:
            str: The selected option text.
        """
        return self.rotate_options_dropdown.currentData()

    def reset_ui(self):
        """
        Resets the UI elements to their default state.
        """
        self.rotate_options_dropdown.setCurrentIndex(0)
