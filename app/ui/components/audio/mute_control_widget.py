# Author: Banh Vinh (@apacheservices68)
import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QGroupBox, QCheckBox, QDoubleSpinBox,
    QSlider, QFileDialog, QHBoxLayout, QLabel, QSizePolicy, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal

from app.core import audio_constants as const
from app.core.i18n import _
from app.ui.components.elided_checkbox import ElidedCheckBox
from app.ui.components.icon_button import IconButton, action_row, icon_label

class MuteControlWidget(QWidget):
    state_changed = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)

        self.beep_file_path = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        mute_group = QGroupBox(_("Mute / Audio Controls"))
        mute_layout = QVBoxLayout()

        # === Main Checkboxes ===
        self.mute_all_checkbox = QCheckBox(_("🔇 Mute All"))
        self.mute_all_checkbox.setToolTip(_("Mute Video Completely"))
        self.smart_mute_checkbox = QCheckBox(_("🤖 Smart Mute"))
        self.smart_mute_checkbox.setToolTip(_("Enable Smart AI Mute"))

        mute_layout.addWidget(self.mute_all_checkbox)
        mute_layout.addWidget(self.smart_mute_checkbox)

        # === AI Controls Widget ===
        self.ai_controls_widget = QWidget()
        ai_controls_layout = QVBoxLayout(self.ai_controls_widget)
        ai_controls_layout.setContentsMargins(20, 0, 0, 0)

        self.threshold_slider, self.threshold_spinbox = self._create_slider_spinbox(
            "Threshold", const.THRESHOLD_MIN, const.THRESHOLD_MAX, const.THRESHOLD_DEFAULT, 3
        )
        ai_controls_layout.addLayout(self._create_labeled_control("🎚️", _("Threshold"), self.threshold_slider, self.threshold_spinbox))

        self.duration_slider, self.duration_spinbox = self._create_slider_spinbox(
            "Duration", const.DURATION_MIN, const.DURATION_MAX, const.DURATION_DEFAULT, 3
        )
        ai_controls_layout.addLayout(self._create_labeled_control("⏱️", _("Min Duration (s)"), self.duration_slider, self.duration_spinbox))

        self.padding_slider, self.padding_spinbox = self._create_slider_spinbox(
            "Padding", const.PADDING_MIN, const.PADDING_MAX, const.PADDING_DEFAULT, 3
        )
        ai_controls_layout.addLayout(self._create_labeled_control("↔️", _("Padding (s)"), self.padding_slider, self.padding_spinbox))

        # 13122026 The three options share one row so the block stays short
        options_row = QHBoxLayout()
        options_row.setContentsMargins(0, 0, 0, 0)
        self.speech_only_checkbox = ElidedCheckBox(_("🗣️ Speech only"))
        self.speech_only_checkbox.setToolTip(self.speech_only_checkbox.text() + "\n" + _("Skip laughter, screams and moans, mute only speech"))
        options_row.addWidget(self.speech_only_checkbox)

        self.whisper_checkbox = ElidedCheckBox(_("🤫 Include whispers"))
        self.whisper_checkbox.setToolTip(self.whisper_checkbox.text() + "\n" + _("Also mute quiet speech and whispers the voice detector misses (less precise edges)"))
        options_row.addWidget(self.whisper_checkbox)

        # === Beep Sound Replacement ===
        self.beep_checkbox = ElidedCheckBox(_("🔔 Beep"))
        self.beep_checkbox.setToolTip(self.beep_checkbox.text() + "\n" + _("Replace Muted Audio with Beep Sound"))
        options_row.addWidget(self.beep_checkbox)
        ai_controls_layout.addLayout(options_row)

        self.file_picker_widget = QWidget()
        file_picker_layout = QHBoxLayout(self.file_picker_widget)
        file_picker_layout.setContentsMargins(20, 0, 0, 0)
        self.beep_file_label = QLabel(_("No file selected."))
        self.beep_file_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.browse_button = IconButton("📂", _("Browse..."))

        file_picker_layout.addWidget(self.beep_file_label, 1)
        file_picker_layout.addWidget(self.browse_button)
        ai_controls_layout.addWidget(self.file_picker_widget)

        mute_layout.addWidget(self.ai_controls_widget)

        # === Export Button, inside the block ===
        self.export_button = IconButton("🚀", _("Run Export Process"))
        mute_layout.addLayout(action_row(self.export_button))

        mute_group.setLayout(mute_layout)
        layout.addWidget(mute_group)

        # === Connections ===
        self.mute_all_checkbox.toggled.connect(self._on_mute_all_toggled)
        self.smart_mute_checkbox.toggled.connect(self._on_smart_mute_toggled)
        self.beep_checkbox.toggled.connect(self._update_ui_states)

        self.browse_button.clicked.connect(self._browse_beep_file)

        self.mute_all_checkbox.stateChanged.connect(self.state_changed.emit)
        self.smart_mute_checkbox.stateChanged.connect(self.state_changed.emit)
        self.beep_checkbox.stateChanged.connect(self.state_changed.emit)
        self.speech_only_checkbox.stateChanged.connect(self.state_changed.emit)
        self.whisper_checkbox.stateChanged.connect(self.state_changed.emit)
        self.threshold_spinbox.valueChanged.connect(self.state_changed.emit)
        self.duration_spinbox.valueChanged.connect(self.state_changed.emit)
        self.padding_spinbox.valueChanged.connect(self.state_changed.emit)

        # Initial state setup
        self._update_ui_states()

    def _create_slider_spinbox(self, name, min_val, max_val, default_val, decimals):
        multiplier = 10 ** decimals
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setMinimum(int(min_val * multiplier))
        slider.setMaximum(int(max_val * multiplier))
        slider.setValue(int(default_val * multiplier))

        spinbox = QDoubleSpinBox()
        spinbox.setRange(min_val, max_val)
        spinbox.setSingleStep(1 / multiplier)
        spinbox.setValue(default_val)
        spinbox.setDecimals(decimals)

        slider.valueChanged.connect(lambda value: spinbox.setValue(value / float(multiplier)))
        spinbox.valueChanged.connect(lambda value: slider.setValue(int(value * multiplier)))

        return slider, spinbox

    def _create_labeled_control(self, icon, tooltip, slider, spinbox):
        layout = QHBoxLayout()
        label = icon_label(icon, tooltip, slider)
        label.setFixedWidth(28)
        spinbox.setToolTip(tooltip)
        layout.addWidget(label)
        layout.addWidget(slider)
        layout.addWidget(spinbox)
        return layout

    def _on_mute_all_toggled(self, checked):
        if checked:
            # Temporarily block the smart_mute signal to avoid loops/crashes
            self.smart_mute_checkbox.blockSignals(True)
            self.smart_mute_checkbox.setChecked(False)
            self.smart_mute_checkbox.blockSignals(False)
        self._update_ui_states()

    def _on_smart_mute_toggled(self, checked):
        if checked:
            # Temporarily block the mute_all signal to avoid loops/crashes
            self.mute_all_checkbox.blockSignals(True)
            self.mute_all_checkbox.setChecked(False)
            self.mute_all_checkbox.blockSignals(False)
        self._update_ui_states()

    def _update_ui_states(self):
        # DO NOT USE self.sender() HERE ANYMORE
        is_mute_all = self.mute_all_checkbox.isChecked()
        is_smart_mute = self.smart_mute_checkbox.isChecked()
        is_beep_replace = self.beep_checkbox.isChecked()

        self.smart_mute_checkbox.setVisible(not is_mute_all)
        self.mute_all_checkbox.setVisible(not is_smart_mute)
        self.ai_controls_widget.setVisible(is_smart_mute)
        self.file_picker_widget.setVisible(is_smart_mute and is_beep_replace)

    def _browse_beep_file(self):
        file_path, _filter = QFileDialog.getOpenFileName(
            self,
            _("Select Beep Audio File"),
            "",
            _("Audio Files (*.wav *.mp3)")
        )

        if not file_path:
            return

        # Validate file size
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        if file_size_mb > 1:
            QMessageBox.warning(
                self, _("File Too Large"),
                _("The selected file is {size} MB. Please choose a file smaller than 1 MB.").format(size=f"{file_size_mb:.2f}")
            )
            return

        self.beep_file_path = file_path
        self.beep_file_label.setText(os.path.basename(file_path))
        self.beep_file_label.setToolTip(file_path)
        self.state_changed.emit()

    def get_settings(self) -> dict:
        """Returns a dictionary of the current settings."""
        return {
            "mute_all": self.mute_all_checkbox.isChecked(),
            "smart_mute": self.smart_mute_checkbox.isChecked(),
            "threshold": self.threshold_spinbox.value(),
            "min_duration": self.duration_spinbox.value(),
            "padding": self.padding_spinbox.value(),
            "speech_only": self.speech_only_checkbox.isChecked(),
            "include_whispers": self.whisper_checkbox.isChecked(),
            "replace_beep": self.beep_checkbox.isChecked(),
            "beep_file": self.beep_file_path
        }
    
    def reset_ui(self):
        # 092826 Block signals during reset to avoid crashing the PyQt event loop
        self.mute_all_checkbox.blockSignals(True)
        self.smart_mute_checkbox.blockSignals(True)
        self.beep_checkbox.blockSignals(True)

        self.mute_all_checkbox.setChecked(False)
        self.smart_mute_checkbox.setChecked(False)
        self.beep_checkbox.setChecked(False)
        self.speech_only_checkbox.setChecked(False)
        self.whisper_checkbox.setChecked(False)

        self.threshold_slider.setValue(int(const.THRESHOLD_DEFAULT * 1000))
        self.duration_slider.setValue(int(const.DURATION_DEFAULT * 1000))
        self.padding_slider.setValue(int(const.PADDING_DEFAULT * 1000))

        self.beep_file_path = None
        self.beep_file_label.setText(_("No file selected."))
        self.beep_file_label.setToolTip("")

        # 092826 Re-enable signals
        self.mute_all_checkbox.blockSignals(False)
        self.smart_mute_checkbox.blockSignals(False)
        self.beep_checkbox.blockSignals(False)

        self._update_ui_states()

    def set_settings(self, settings: dict):
        """Sets the UI controls from a dictionary of settings."""
        self.mute_all_checkbox.setChecked(settings.get("mute_all", False))
        self.smart_mute_checkbox.setChecked(settings.get("smart_mute", False))
        self.threshold_spinbox.setValue(settings.get("threshold", const.THRESHOLD_DEFAULT))
        self.duration_spinbox.setValue(settings.get("min_duration", const.DURATION_DEFAULT))
        self.padding_spinbox.setValue(settings.get("padding", const.PADDING_DEFAULT))
        self.beep_checkbox.setChecked(settings.get("replace_beep", False))
        self.speech_only_checkbox.setChecked(settings.get("speech_only", False))
        self.whisper_checkbox.setChecked(settings.get("include_whispers", False))

        beep_file = settings.get("beep_file")
        if beep_file and os.path.exists(beep_file):
            self.beep_file_path = beep_file
            self.beep_file_label.setText(os.path.basename(beep_file))
            self.beep_file_label.setToolTip(beep_file)
        else:
            self.beep_file_path = None
            self.beep_file_label.setText(_("No file selected."))
            self.beep_file_label.setToolTip("")
            
        self._update_ui_states()

