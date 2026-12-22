# Author: Banh Vinh (@apacheservices68)
"""
12222026 Lays the v1 mute controls out for v2: names in place of emoji, the sliders and the numbers in straight columns,
one option per row. The widgets and their logic stay those of v1's MuteControlWidget.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from app.core.i18n import _

INDENT = 24  # the settings of Smart Mute start under its text, not under its check box
NUMBER_WIDTH = 84


def without_emoji(text: str) -> str:
    """"🔔 Beep" -> "Beep". The translations carry the emoji too."""
    first, _space, rest = text.partition(" ")
    return rest if rest and not any(char.isalnum() for char in first) else text


def clear_background(*widgets):
    """A plain QWidget is painted in the colour of the window, a dark box inside a panel."""
    for widget in widgets:
        widget.setObjectName("clear")


def arrange_mute_controls(mute):
    controls = mute.ai_controls_widget
    clear_background(mute, controls, mute.file_picker_widget)
    options = (mute.speech_only_checkbox, mute.whisper_checkbox, mute.beep_checkbox)
    for box in (mute.mute_all_checkbox, mute.smart_mute_checkbox, *options):
        box.setText(without_emoji(box.text()))

    old_icons = controls.findChildren(QLabel)
    body = QWidget()
    clear_background(body)
    column = QVBoxLayout(body)
    column.setContentsMargins(0, 4, 0, 0)
    column.setSpacing(8)
    grid = QGridLayout()
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(8)
    grid.setColumnStretch(1, 1)
    rows = ((_("Threshold"), mute.threshold_slider, mute.threshold_spinbox),
            (_("Min Duration (s)"), mute.duration_slider, mute.duration_spinbox),
            (_("Padding (s)"), mute.padding_slider, mute.padding_spinbox))
    for row, (name, slider, number) in enumerate(rows):
        label = QLabel(name)
        label.setBuddy(slider)
        number.setFixedWidth(NUMBER_WIDTH)
        slider.setToolTip(name)
        grid.addWidget(label, row, 0)
        grid.addWidget(slider, row, 1, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(number, row, 2)
    column.addLayout(grid)
    column.addSpacing(2)
    for box in options:
        column.addWidget(box)
    file_row = mute.file_picker_widget.layout()
    file_row.setContentsMargins(INDENT, 0, 0, 0)
    column.addWidget(mute.file_picker_widget)
    for icon in old_icons:
        if icon is not mute.beep_file_label:
            icon.deleteLater()
            icon.hide()
    controls.layout().setContentsMargins(INDENT, 0, 0, 0)
    controls.layout().setSpacing(0)
    controls.layout().addWidget(body)
    mute._update_ui_states()  # moving a widget to another parent hides or shows it
