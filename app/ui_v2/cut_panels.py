# Author: Banh Vinh (@apacheservices68)
"""
12212026 Panels of the v2 Cut page. Each one subclasses the v1 widget and replaces only init_ui, so it keeps the same
attributes, signals and helper methods (set_video_path, set_track_count, ...) that the v1 tab logic calls.
"""
import os

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QSpinBox,
    QSizePolicy, QTableWidget, QVBoxLayout,
)

from app.core.i18n import _
from app.ui.components.segments_widget import SegmentsWidget
from app.ui.components.snapshot_widget import SnapshotWidget
from app.ui.components.track_control_widget import TrackControlWidget
from app.ui.components.video_source_widget import VideoSourceWidget


class SourcePanelV2(VideoSourceWidget):
    """Name and path of the open video, with Open and Close buttons."""

    close_requested = pyqtSignal()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.lbl_video_path = QLabel(_("No video selected. Click 'Open Video' to select one."))
        self.lbl_video_path.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_video_path.setWordWrap(True)
        self.lbl_video_path.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.lbl_video_path)
        row = QHBoxLayout()
        self.btn_open = QPushButton(_("Open Video"))
        self.btn_open.setObjectName("btn_open")
        self.btn_open.clicked.connect(self.open_video_dialog)
        self.btn_close = QPushButton(_("Close video"))
        self.btn_close.setToolTip(_("Press Ctrl + W (Windows/Linux) or Cmd + W (macOS) to close the current video."))
        self.btn_close.clicked.connect(self.close_requested.emit)
        row.addWidget(self.btn_open)
        row.addWidget(self.btn_close)
        layout.addLayout(row)

    def set_video_path(self, path: str):
        """Same state as v1, shown as a name line and a path line."""
        self.selected_file = path
        if path:
            self.lbl_video_path.setText(f"{os.path.basename(path)}\n{path}")
            self.lbl_video_path.setToolTip(path)
        else:
            self.lbl_video_path.setText(_("No video selected. Click 'Open Video' to select one."))
            self.lbl_video_path.setToolTip("")


class ElidedLabel(QLabel):
    """12222026 A label that ends with "..." when its text is too long, instead of widening the window."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def shown_text(self) -> str:
        return self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideMiddle, self.contentsRect().width())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(self.contentsRect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self.shown_text())


class SourceBarV2(SourcePanelV2):
    """
    12222026 The same as SourcePanelV2 in one row, for the pages that show it above the video: name, folder, buttons.
    """

    def init_ui(self):
        frame = QFrame()
        frame.setObjectName("panel")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        row = QHBoxLayout(frame)
        row.setContentsMargins(12, 6, 8, 6)
        row.setSpacing(8)
        self.lbl_video_path = ElidedLabel(_("No video selected. Click 'Open Video' to select one."))
        self.lbl_folder = ElidedLabel()
        self.lbl_folder.setObjectName("muted")
        self.btn_open = QPushButton(_("Open Video"))
        self.btn_open.setObjectName("btn_open")
        self.btn_open.clicked.connect(self.open_video_dialog)
        self.btn_close = QPushButton(_("Close video"))
        self.btn_close.setToolTip(_("Press Ctrl + W (Windows/Linux) or Cmd + W (macOS) to close the current video."))
        self.btn_close.clicked.connect(self.close_requested.emit)
        row.addWidget(self.lbl_video_path, 1)
        row.addWidget(self.lbl_folder, 1)
        row.addWidget(self.btn_open)
        row.addWidget(self.btn_close)

    def set_video_path(self, path: str):
        super().set_video_path(path)
        if path:
            self.lbl_video_path.setText(os.path.basename(path))
        self.lbl_folder.setText(os.path.dirname(path or ""))
        self.lbl_folder.setToolTip(path or "")


class TracksPanelV2(TrackControlWidget):
    """Track count (opens the Tracks dialog) and the Keep / Discard audio switch."""

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.btn_tracks_status = QPushButton()
        self.set_track_count(0, 0)
        self.btn_toggle_audio = QPushButton(_("Keep audio"))
        self.btn_toggle_audio.setCheckable(True)
        self.btn_toggle_audio.setChecked(False)
        self.btn_toggle_audio.setToolTip(_("Keep audio (click to discard)"))
        layout.addWidget(self.btn_tracks_status, 1)
        layout.addWidget(self.btn_toggle_audio, 1)

    def set_track_count(self, enabled: int, total: int):
        self.btn_tracks_status.setText(_("Tracks {enabled}/{total}").format(enabled=enabled, total=total))
        self.btn_tracks_status.setToolTip(_("Tracks ({enabled}/{total})").format(enabled=enabled, total=total))

    def set_audio_discarded(self, discarded: bool):
        super().set_audio_discarded(discarded)
        self.btn_toggle_audio.setText(_("Discard audio") if discarded else _("Keep audio"))
        self.btn_toggle_audio.setToolTip(
            _("Discard audio (click to keep)") if discarded else _("Keep audio (click to discard)"))


class CapturePanelV2(SnapshotWidget):
    """Image format, file name pattern and the Capture button."""

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.cb_snapshot_format = QComboBox()
        self.cb_snapshot_format.addItem("JPG", "jpg")
        self.cb_snapshot_format.addItem("PNG", "png")
        self.cb_snapshot_format.setToolTip(_("Snapshot format"))
        self.txt_snapshot_pattern = QLineEdit("[filename]_Frame_[timestamp].[ext]")
        self.txt_snapshot_pattern.setToolTip(_("Snapshot file name pattern"))
        layout.addWidget(self.cb_snapshot_format)
        layout.addWidget(self.txt_snapshot_pattern)  # 12222026 a row of its own: next to the format it was cut off
        self.btn_snapshot = QPushButton(_("Capture frame"))
        layout.addWidget(self.btn_snapshot)


class SegmentsPanelV2(SegmentsWidget):
    """Segment table with Start / End, then the export settings. The Export button goes to the action bar."""

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.table_segments = QTableWidget()
        self.table_segments.setColumnCount(4)
        self.table_segments.setHorizontalHeaderLabels([_("Index"), _("Start"), _("End"), _("Duration")])
        self.table_segments.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_segments.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_segments.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_segments.verticalHeader().setVisible(False)
        header = self.table_segments.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_segments.setMinimumHeight(110)
        self.table_segments.setMaximumHeight(200)
        layout.addWidget(self.table_segments)

        fields = QGridLayout()
        fields.setHorizontalSpacing(8)
        self.txt_manual_start = QLineEdit()
        self.txt_manual_start.setPlaceholderText(_("Start (e.g. 00:01:15)"))
        self.txt_manual_end = QLineEdit()
        self.txt_manual_end.setPlaceholderText(_("End (e.g. 00:02:30)"))
        for column, (text, edit) in enumerate(((_("Start:"), self.txt_manual_start), (_("End:"), self.txt_manual_end))):
            label = QLabel(text)
            label.setObjectName("muted")
            fields.addWidget(label, 0, column)
            fields.addWidget(edit, 1, column)
        layout.addLayout(fields)

        row = QHBoxLayout()
        self.btn_add_seg = QPushButton(_("Add"))
        self.btn_update_seg = QPushButton(_("Update"))
        self.btn_delete_seg = QPushButton(_("Delete"))
        self.btn_add_seg.setToolTip(_("Add Segment"))
        self.btn_update_seg.setToolTip(_("Update Selected"))
        self.btn_delete_seg.setToolTip(_("Delete Selected"))
        for button in (self.btn_add_seg, self.btn_update_seg, self.btn_delete_seg):
            row.addWidget(button, 1)
        layout.addLayout(row)

        # 12232026 Fills the table with parts of the same length
        split_row = QHBoxLayout()
        self.spin_split = QSpinBox()
        self.spin_split.setRange(2, 999)
        self.spin_split.setValue(5)
        self.btn_split = QPushButton(_("Split"))
        self.btn_split.setToolTip(_("Divide the whole video into this many parts (replaces the segment list)"))
        split_row.addWidget(QLabel(_("Number of equal parts:")), 1)
        split_row.addWidget(self.spin_split)
        split_row.addWidget(self.btn_split)
        layout.addLayout(split_row)

        title = QLabel(_("Export").upper())
        title.setObjectName("panelTitle")
        title.setContentsMargins(0, 6, 0, 0)
        layout.addWidget(title)
        self.cb_export_mode = QComboBox()
        self.cb_export_mode.addItem(_("Separate files"), "separate")
        self.cb_export_mode.addItem(_("Merge & Separate"), "merge")
        layout.addWidget(self.cb_export_mode)
        self.smart_cut_checkbox = QCheckBox(_("Enable Smart Cut (Exact Cut)"))
        layout.addWidget(self.smart_cut_checkbox)
        self.chk_cleanup = QCheckBox(_("Delete separate files after merging"))
        self.chk_cleanup.setChecked(True)
        self.chk_cleanup.setEnabled(False)
        layout.addWidget(self.chk_cleanup)
        # 12222026 The page puts it in its action bar, under the scroll area
        self.btn_export = QPushButton(_("Export Segments (Lossless)"), self)

        self.btn_add_seg.clicked.connect(self.main_window.add_segment_action)
        self.btn_update_seg.clicked.connect(self.main_window.update_segment_action)
        self.btn_delete_seg.clicked.connect(self.main_window.delete_segment_action)
        self.btn_split.clicked.connect(self.main_window.split_action)
