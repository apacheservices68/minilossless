# app/ui/components/segments_widget.py
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QTableWidget, QLineEdit, 
    QComboBox, QCheckBox, QLabel, QAbstractItemView, QHeaderView
)

from app.ui.components.icon_button import IconButton

class SegmentsWidget(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.selected_segment_index = -1
        self.init_ui()

    def init_ui(self):
        segments_group = QGroupBox("Segments Manager")
        segments_layout = QVBoxLayout()

        self.table_segments = QTableWidget()
        self.table_segments.setColumnCount(4)
        self.table_segments.setHorizontalHeaderLabels(["Index", "Start", "End", "Duration"])
        self.table_segments.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_segments.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        # Số thứ tự đã có ở cột Index; các cột còn lại chia đều để vừa cột hẹp
        self.table_segments.verticalHeader().setVisible(False)
        header = self.table_segments.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_segments.setMinimumHeight(100)
        self.table_segments.setMaximumHeight(180)
        segments_layout.addWidget(self.table_segments)

        manual_layout = QHBoxLayout()
        self.txt_manual_start = QLineEdit()
        self.txt_manual_start.setPlaceholderText("Start (e.g. 00:01:15)")
        self.txt_manual_end = QLineEdit()
        self.txt_manual_end.setPlaceholderText("End (e.g. 00:02:30)")
        
        manual_layout.addWidget(QLabel("Start:"))
        manual_layout.addWidget(self.txt_manual_start)
        manual_layout.addWidget(QLabel("End:"))
        manual_layout.addWidget(self.txt_manual_end)
        segments_layout.addLayout(manual_layout)

        actions_layout = QHBoxLayout()
        self.btn_add_seg = IconButton("➕", "Add Segment")
        self.btn_update_seg = IconButton("✏️", "Update Selected")
        self.btn_delete_seg = IconButton("🗑️", "Delete Selected")

        actions_layout.addWidget(self.btn_add_seg)
        actions_layout.addWidget(self.btn_update_seg)
        actions_layout.addWidget(self.btn_delete_seg)
        segments_layout.addLayout(actions_layout)

        export_layout = QHBoxLayout()
        self.btn_export = IconButton("⚡ Export", "Export Segments (Lossless)")
        self.btn_export.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; font-size: 13px; padding: 6px;")
        self.cb_export_mode = QComboBox()
        self.cb_export_mode.addItem("Separate files", "separate")
        self.cb_export_mode.addItem("Merge & Separate", "merge")

        export_layout.addWidget(self.btn_export, 1)
        export_layout.addWidget(self.cb_export_mode)
        segments_layout.addLayout(export_layout)

        cleanup_layout = QHBoxLayout()
        self.chk_cleanup = QCheckBox("Delete separate files after merging")
        self.chk_cleanup.setChecked(True)
        self.chk_cleanup.setEnabled(False)
        cleanup_layout.addWidget(self.chk_cleanup)
        segments_layout.addLayout(cleanup_layout)

        self.smart_cut_checkbox = QCheckBox("Enable Smart Cut (Exact Cut)")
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


