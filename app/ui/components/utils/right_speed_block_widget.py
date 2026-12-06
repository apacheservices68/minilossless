# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QButtonGroup, QCheckBox, QGroupBox, QHBoxLayout, QLabel, QRadioButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from app.core.i18n import _
from app.services import speed_service as svc
from app.ui.components.icon_button import IconButton, action_row

SCALE = round(1 / svc.SPEED_STEP)  # sliders hold integers in steps of 0.05: 30 means x1.5
DEFAULTS = {"up": 1.5, "slow": 0.5}


def to_slider(speed: float) -> int:
    return int(round(speed * SCALE))


class RightSpeedBlockWidget(QGroupBox):
    """Controls for speeding up or slowing down a video, with optional separate audio speed and fps."""

    def __init__(self, parent=None):
        super().__init__(_("Speed up & Slow down video"), parent)
        self._audio_follows_video = True
        self._syncing = False
        self._idle = True

        layout = QVBoxLayout(self)

        mode_row = QHBoxLayout()
        self.rb_up = QRadioButton(_("Speed up"))
        self.rb_slow = QRadioButton(_("Slow down"))
        self.rb_up.setChecked(True)
        mode_row.addWidget(self.rb_up)
        mode_row.addWidget(self.rb_slow)
        layout.addLayout(mode_row)

        self.video_slider, self.lbl_video = self._add_slider(layout, _("Video speed"))

        self.chk_audio = QCheckBox(_("Speed audio too"))
        self.chk_audio.setChecked(True)
        layout.addWidget(self.chk_audio)

        self.audio_row = QWidget()
        audio_layout = QVBoxLayout(self.audio_row)
        audio_layout.setContentsMargins(20, 0, 0, 0)
        self.audio_slider, self.lbl_audio = self._add_slider(audio_layout, _("Audio speed"))
        self.audio_slider.setRange(to_slider(svc.AUDIO_SPEED_MIN), to_slider(svc.AUDIO_SPEED_MAX))
        layout.addWidget(self.audio_row)

        fps_row = QHBoxLayout()
        fps_row.addWidget(QLabel(_("FPS:")))
        self.rb_fps_auto = QRadioButton(_("Auto"))
        self.rb_fps_manual = QRadioButton(_("Manual"))
        self.rb_fps_auto.setChecked(True)
        self.spin_fps = QSpinBox()
        self.spin_fps.setRange(svc.MANUAL_FPS_MIN, svc.MANUAL_FPS_MAX)
        self.spin_fps.setValue(30)
        fps_row.addWidget(self.rb_fps_auto)
        fps_row.addWidget(self.rb_fps_manual)
        fps_row.addWidget(self.spin_fps)
        fps_row.addStretch(1)
        layout.addLayout(fps_row)
        self.rb_fps_auto.setToolTip(_("Output fps = source fps x speed (between 1 and 60)"))

        self.apply_button = IconButton("⏩", _("Apply Speed Change"))
        layout.addLayout(action_row(self.apply_button))

        # 12062026 Radios with the same parent exclude each other, so each pair gets its own group
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.rb_up)
        self.mode_group.addButton(self.rb_slow)
        self.fps_group = QButtonGroup(self)
        self.fps_group.addButton(self.rb_fps_auto)
        self.fps_group.addButton(self.rb_fps_manual)
        self.rb_up.toggled.connect(self._on_mode_changed)
        self.video_slider.valueChanged.connect(self._on_video_changed)
        self.audio_slider.valueChanged.connect(self._on_audio_changed)
        self.chk_audio.toggled.connect(self._on_audio_checkbox)
        self.rb_fps_manual.toggled.connect(self._update_state)
        self._on_mode_changed()

    @staticmethod
    def _add_slider(layout, title):
        row = QHBoxLayout()
        row.addWidget(QLabel(title))
        slider = QSlider(Qt.Orientation.Horizontal)
        label = QLabel()
        label.setMinimumWidth(52)
        slider.setSingleStep(1)
        slider.setPageStep(2)
        row.addWidget(slider, 1)
        row.addWidget(label)
        layout.addLayout(row)
        return slider, label

    # --- values ---
    def is_speed_up(self) -> bool:
        return self.rb_up.isChecked()

    def video_speed(self) -> float:
        return self.video_slider.value() / SCALE

    def audio_speed(self) -> float:
        """The separate audio speed, or None when the audio follows the video."""
        return None if self.chk_audio.isChecked() else self.audio_slider.value() / SCALE

    def options(self) -> svc.SpeedOptions:
        return svc.SpeedOptions(
            video_speed=self.video_speed(), audio_speed=self.audio_speed(),
            fps_mode=svc.FPS_MANUAL if self.rb_fps_manual.isChecked() else svc.FPS_AUTO,
            manual_fps=float(self.spin_fps.value()),
        )

    def can_apply(self) -> bool:
        return self.video_speed() != 1.0

    # --- behaviour ---
    def _on_mode_changed(self, *args):
        up = self.is_speed_up()
        low, high = (svc.SPEED_UP_MIN, svc.SPEED_UP_MAX) if up else (svc.SLOW_DOWN_MIN, svc.SLOW_DOWN_MAX)
        self.video_slider.setRange(to_slider(low), to_slider(high))
        self.video_slider.setValue(to_slider(DEFAULTS["up" if up else "slow"]))
        self._on_video_changed()

    def _on_video_changed(self, *args):
        self.lbl_video.setText(f"x{self.video_speed():.2f}")
        if self._audio_follows_video:
            self._sync_audio_to_video()
        self._update_state()

    def _sync_audio_to_video(self):
        self._syncing = True
        self.audio_slider.setValue(self.video_slider.value())
        self._syncing = False
        self.lbl_audio.setText(f"x{self.audio_slider.value() / SCALE:.2f}")

    def _on_audio_changed(self, *args):
        self.lbl_audio.setText(f"x{self.audio_slider.value() / SCALE:.2f}")
        # 12062026 Once the user drags it, the audio slider stops following the video slider
        if not self._syncing:
            self._audio_follows_video = False

    def _on_audio_checkbox(self, checked):
        # 12062026 Every time the checkbox changes, the audio slider starts from the video speed again
        self._audio_follows_video = True
        self._sync_audio_to_video()
        self._update_state()

    def _update_state(self, *args):
        self.audio_row.setVisible(not self.chk_audio.isChecked())
        self.spin_fps.setEnabled(self.rb_fps_manual.isChecked())
        self.apply_button.setEnabled(self.can_apply() and self._idle)

    def set_idle(self, idle: bool):
        """The tab calls this while another job runs, so the button stays locked until all are done."""
        self._idle = idle
        self._update_state()

    def reset_ui(self):
        self.rb_up.setChecked(True)
        self.chk_audio.setChecked(True)
        self.rb_fps_auto.setChecked(True)
        self.spin_fps.setValue(30)
        self._audio_follows_video = True
        self._on_mode_changed()
        self.set_idle(True)
