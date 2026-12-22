# Author: Banh Vinh (@apacheservices68)
"""12222026 "Export settings" of the pages that encode the picture again: one choice for the whole window."""
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)

from app.core.i18n import _
from app.services import export_options
from app.services.export_options import H264, H265, HEIGHTS, HIGH, MEDIUM, PRESETS, SMALL, SOURCE, ExportOptions

CUSTOM = ""


def preset_names() -> dict:
    return {"source": _("Original"), "tiktok": _("TikTok / Reels"), "youtube": _("YouTube"),
            "chat": _("Zalo / Telegram"), CUSTOM: _("Custom")}


class ExportSettings(QObject):
    """The choice of the window. It is not kept for the next start: a new session exports as the source again."""
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.set_options(export_options.DEFAULT)

    @property
    def options(self) -> ExportOptions:
        return export_options.current()

    def set_options(self, options: ExportOptions):
        export_options.use(options)
        self.changed.emit()

    def summary(self) -> str:
        """Short, so the main button beside it keeps most of a narrow column."""
        name = export_options.preset_of(self.options)
        short = {"tiktok": "TikTok", "chat": "Zalo"}.get(name) or preset_names()[name]
        return _("Settings: {name}").format(name=short)

    def make_button(self) -> "ExportButton":
        return ExportButton(self)


class ExportButton(QPushButton):
    """Stands beside the main button, shows the choice and opens the dialog."""

    def __init__(self, settings: ExportSettings):
        super().__init__()
        self.settings = settings
        self.setToolTip(_("Export settings: quality, H.264 / H.265, resolution"))
        self.clicked.connect(self.open_dialog)
        settings.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.setText(self.settings.summary())

    def open_dialog(self):
        dialog = ExportDialog(self.settings.options, self.window())
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.settings.set_options(dialog.options())


class ExportDialog(QDialog):
    def __init__(self, options: ExportOptions, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Export settings"))
        self.setMinimumWidth(400)
        self.cb_preset, self.cb_quality, self.cb_codec, self.cb_height = (QComboBox() for _i in range(4))
        for name, text in preset_names().items():
            self.cb_preset.addItem(text, name)
        for value, text in ((SOURCE, _("Original")), (HIGH, _("High")), (MEDIUM, _("Medium")),
                            (SMALL, _("Small file"))):
            self.cb_quality.addItem(text, value)
        self.cb_codec.addItem(_("H.264 (plays everywhere)"), H264)
        self.cb_codec.addItem(_("H.265 (smaller file)"), H265)
        for height in HEIGHTS:
            self.cb_height.addItem(f"{height}p" if height else _("Original"), height)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for text, field in ((_("Preset"), self.cb_preset), (_("Quality"), self.cb_quality),
                            (_("Codec"), self.cb_codec), (_("Resolution"), self.cb_height)):
            form.addRow(text, field)
        note = QLabel(_("Used by Watermark & AI, Crop, Resize & Rotate, Subtitle and Keyframes. Cut and Audio do not "
                        "encode the picture, so they keep it as it is. A smaller video is never enlarged. H.265 needs "
                        "an MP4, MOV, MKV or TS file; other files stay H.264."))
        note.setObjectName("dim")
        note.setWordWrap(True)
        self.btn_ok, self.btn_cancel = QPushButton(_("Use these settings")), QPushButton(_("Cancel"))
        self.btn_ok.setProperty("accent", True)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.btn_cancel)
        row.addWidget(self.btn_ok)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(14)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addLayout(row)
        self.show_options(options)
        self.cb_preset.activated.connect(self.on_preset)
        for box in (self.cb_quality, self.cb_codec, self.cb_height):
            box.activated.connect(self.show_preset)

    def options(self) -> ExportOptions:
        return ExportOptions(self.cb_quality.currentData(), self.cb_codec.currentData(), self.cb_height.currentData())

    def show_options(self, options: ExportOptions):
        for box, value in ((self.cb_quality, options.quality), (self.cb_codec, options.codec),
                           (self.cb_height, options.height)):
            box.setCurrentIndex(box.findData(value))
        self.show_preset()

    def show_preset(self):
        self.cb_preset.setCurrentIndex(self.cb_preset.findData(export_options.preset_of(self.options())))

    def on_preset(self):
        if self.cb_preset.currentData() in PRESETS:
            self.show_options(PRESETS[self.cb_preset.currentData()])
