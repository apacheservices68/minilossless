# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import (
    QGroupBox, QGridLayout, QSpinBox, QCheckBox
)

from app.ui.components.icon_button import IconButton, action_row, icon_label
from app.core.i18n import _

class RightResizeBlockWidget(QGroupBox):
    """
    Widget block for video resizing controls.
    """
    def __init__(self, parent=None):
        super().__init__(_("Resize Video"), parent)
        self.original_width = 0
        self.original_height = 0
        self.aspect_ratio = 1.0
        self.init_ui()
        self.connect_signals()

    def init_ui(self):
        """
        Initializes the user interface for the resize block.
        """
        layout = QGridLayout(self)

        # Width and Height sit side by side to save space
        self.width_spinbox = QSpinBox()
        self.width_spinbox.setRange(0, 9999)
        layout.addWidget(icon_label("↔️", _("Width"), self.width_spinbox), 0, 0)
        layout.addWidget(self.width_spinbox, 0, 1)

        self.height_spinbox = QSpinBox()
        self.height_spinbox.setRange(0, 9999)
        layout.addWidget(icon_label("↕️", _("Height"), self.height_spinbox), 0, 2)
        layout.addWidget(self.height_spinbox, 0, 3)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(3, 1)

        self.keep_aspect_ratio_checkbox = QCheckBox(_("🔒 Keep Ratio"))
        self.keep_aspect_ratio_checkbox.setToolTip(_("Keep Aspect Ratio"))
        self.keep_aspect_ratio_checkbox.setChecked(True)
        layout.addWidget(self.keep_aspect_ratio_checkbox, 1, 0, 1, 4)

        self.apply_button = IconButton("📐", _("Apply Resize"))
        layout.addLayout(action_row(self.apply_button), 2, 0, 1, 4)

        self.setLayout(layout)

    def connect_signals(self):
        """
        Connects widget signals to appropriate slots.
        """
        self.width_spinbox.valueChanged.connect(self.on_width_changed)
        self.height_spinbox.valueChanged.connect(self.on_height_changed)

    def set_original_dimensions(self, width, height):
        """
        Sets the original video dimensions and calculates the aspect ratio.
        """
        self.original_width = width
        self.original_height = height
        if self.original_height > 0:
            self.aspect_ratio = self.original_width / self.original_height
        else:
            self.aspect_ratio = 1.0
        
        self.width_spinbox.blockSignals(True)
        self.height_spinbox.blockSignals(True)
        self.width_spinbox.setValue(self.original_width)
        self.height_spinbox.setValue(self.original_height)
        self.width_spinbox.blockSignals(False)
        self.height_spinbox.blockSignals(False)


    def on_width_changed(self, width):
        """
        Adjusts height based on width if 'Keep Aspect Ratio' is checked.
        """
        if self.keep_aspect_ratio_checkbox.isChecked():
            self.height_spinbox.blockSignals(True)
            new_height = int(width / self.aspect_ratio)
            self.height_spinbox.setValue(new_height)
            self.height_spinbox.blockSignals(False)

    def on_height_changed(self, height):
        """
        Adjusts width based on height if 'Keep Aspect Ratio' is checked.
        """
        if self.keep_aspect_ratio_checkbox.isChecked():
            self.width_spinbox.blockSignals(True)
            new_width = int(height * self.aspect_ratio)
            self.width_spinbox.setValue(new_width)
            self.width_spinbox.blockSignals(False)

    def get_values(self):
        """
        Returns the current width and height values.

        Returns:
            tuple: A tuple containing (width, height).
        """
        return self.width_spinbox.value(), self.height_spinbox.value()

    def reset_ui(self):
        """
        Resets the UI elements to their default state.
        """
        self.original_width = 0
        self.original_height = 0
        self.aspect_ratio = 1.0
        
        self.width_spinbox.blockSignals(True)
        self.height_spinbox.blockSignals(True)
        self.width_spinbox.setValue(0)
        self.height_spinbox.setValue(0)
        self.width_spinbox.blockSignals(False)
        self.height_spinbox.blockSignals(False)
        self.keep_aspect_ratio_checkbox.setChecked(True)
