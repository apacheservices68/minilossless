# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QGroupBox, QGridLayout, QSpinBox
)

from app.core.constants import UI_LAYOUT
from app.ui.components.icon_button import IconButton, action_row, icon_label
from app.core.i18n import _


class RightLayoutWidget(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
    
    def init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)

        # Controls Group
        self.controls_group = QGroupBox(_("Controls"))
        self.controls_layout = QGridLayout(self.controls_group)

        # Position
        self.pos_group = QGroupBox(_("Position"))
        self.pos_layout = QGridLayout()
        self.pos_layout.setColumnStretch(1, 1)
        self.pos_x_spinbox = QSpinBox()
        self.pos_layout.addWidget(icon_label("➡️", _("Pos X"), self.pos_x_spinbox), 0, 0)
        self.pos_layout.addWidget(self.pos_x_spinbox, 0, 1)
        self.pos_y_spinbox = QSpinBox()
        self.pos_layout.addWidget(icon_label("⬇️", _("Pos Y"), self.pos_y_spinbox), 1, 0)
        self.pos_layout.addWidget(self.pos_y_spinbox, 1, 1)
        self.pos_group.setLayout(self.pos_layout)

        # Size
        size_group = QGroupBox(_("Size"))
        self.size_layout = QGridLayout()
        self.size_layout.setColumnStretch(1, 1)
        self.width_spinbox = QSpinBox()
        self.size_layout.addWidget(icon_label("↔️", _("Width"), self.width_spinbox), 0, 0)
        self.size_layout.addWidget(self.width_spinbox, 0, 1)
        self.height_spinbox = QSpinBox()
        self.size_layout.addWidget(icon_label("↕️", _("Height"), self.height_spinbox), 1, 0)
        self.size_layout.addWidget(self.height_spinbox, 1, 1)
        size_group.setLayout(self.size_layout)

        self.controls_layout.addWidget(self.pos_group, 0, 0)
        self.controls_layout.addWidget(size_group, 0, 1)
        self.controls_group.setLayout(self.controls_layout)

        # Process Output Group
        self.process_group = QGroupBox(_("Process Output"))
        self.process_layout = QVBoxLayout()
        self.process_button = IconButton("✂️", _("Process Crop Video"))
        self.reset_button = IconButton("↩️", _("Reset"))
        self.process_layout.addLayout(action_row(self.process_button, self.reset_button))
        self.process_group.setLayout(self.process_layout)

        self.main_layout.addWidget(self.controls_group)
        self.main_layout.addWidget(self.process_group)
        # Slot for the Global Log Console (MainWindow moves it here while this tab is open)
        self.log_slot = QVBoxLayout()
        self.main_layout.addLayout(self.log_slot, 1)

        self.setFixedWidth(UI_LAYOUT.RIGHT_COLUMN_WIDTH)

    def reset_ui(self):
        self.pos_x_spinbox.setValue(0)
        self.pos_y_spinbox.setValue(0)
        self.width_spinbox.setValue(0)
        self.height_spinbox.setValue(0)
        self.process_button.setEnabled(True)
        self.process_button.setText("✂️")