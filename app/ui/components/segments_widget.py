# Author: Banh Vinh (@apacheservices68)
# app/ui/components/segments_widget.py
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QTableWidget, QLineEdit, 
    QComboBox, QCheckBox, QLabel, QAbstractItemView, QHeaderView
)

from app.ui.components.icon_button import IconButton, action_row
from app.core.i18n import _

class SegmentsWidget(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.selected_segment_index = -1
        self.init_ui()

    def init_ui(self):
        segments_group = QGroupBox(_("Segments Manager"))
        segments_layout = QVBoxLayout()

        self.table_segments = QTableWidget()
        self.table_segments.setColumnCount(4)
        self.table_segments.setHorizontalHeaderLabels([_("Index"), _("Start"), _("End"), _("Duration")])
        self.table_segments.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_segments.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        # The number is already in the Index column; the other columns share the width to fit the narrow column
        self.table_segments.verticalHeader().setVisible(False)
        header = self.table_segments.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_segments.setMinimumHeight(100)
        self.table_segments.setMaximumHeight(180)
        segments_layout.addWidget(self.table_segments)

        manual_layout = QHBoxLayout()
        self.txt_manual_start = QLineEdit()
        self.txt_manual_start.setPlaceholderText(_("Start (e.g. 00:01:15)"))
        self.txt_manual_end = QLineEdit()
        self.txt_manual_end.setPlaceholderText(_("End (e.g. 00:02:30)"))
        
        manual_layout.addWidget(QLabel(_("Start:")))
        manual_layout.addWidget(self.txt_manual_start)
        manual_layout.addWidget(QLabel(_("End:")))
        manual_layout.addWidget(self.txt_manual_end)
        segments_layout.addLayout(manual_layout)

        self.btn_add_seg = IconButton("➕", _("Add Segment"))
        self.btn_update_seg = IconButton("✏️", _("Update Selected"))
        self.btn_delete_seg = IconButton("🗑️", _("Delete Selected"))

        segments_layout.addLayout(action_row(self.btn_add_seg, self.btn_update_seg, self.btn_delete_seg))

        export_layout = QHBoxLayout()
        self.btn_export = IconButton("⚡", _("Export Segments (Lossless)"))
        self.cb_export_mode = QComboBox()
        self.cb_export_mode.addItem(_("Separate files"), "separate")
        self.cb_export_mode.addItem(_("Merge & Separate"), "merge")

        export_layout.addWidget(self.btn_export)
        export_layout.addWidget(self.cb_export_mode, 1)
        segments_layout.addLayout(export_layout)

        cleanup_layout = QHBoxLayout()
        self.chk_cleanup = QCheckBox(_("Delete separate files after merging"))
        self.chk_cleanup.setChecked(True)
        self.chk_cleanup.setEnabled(False)
        cleanup_layout.addWidget(self.chk_cleanup)
        segments_layout.addLayout(cleanup_layout)

        self.smart_cut_checkbox = QCheckBox(_("Enable Smart Cut (Exact Cut)"))
        segments_layout.addWidget(self.smart_cut_checkbox)

        segments_group.setLayout(segments_layout)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(segments_group)
        self.setLayout(main_layout)

        # Connect signals
        self.btn_add_seg.clicked.connect(self.main_window.add_segment_action)
        self.btn_update_seg.clicked.connect(self.main_window.update_segment_action)
        self.btn_delete_seg.clicked.connect(self.main_window.delete_segment_action)


