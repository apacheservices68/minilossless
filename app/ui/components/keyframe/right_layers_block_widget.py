# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QGroupBox, QHBoxLayout, QListWidget, QVBoxLayout

from app.core.i18n import _
from app.ui.components.icon_button import IconButton


class RightLayersBlockWidget(QGroupBox):
    """The list of layers, bottom to top, with the buttons to add, delete and reorder them."""

    add_text_requested = pyqtSignal()
    add_image_requested = pyqtSignal()
    add_pixelate_requested = pyqtSignal()
    delete_requested = pyqtSignal()  # from the playhead on
    remove_requested = pyqtSignal()  # the whole layer
    move_requested = pyqtSignal(int)  # -1 up the list, +1 down
    selection_changed = pyqtSignal(int)  # row, or -1

    def __init__(self, parent=None):
        super().__init__(_("Layers"), parent)
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setMinimumHeight(70)
        self.list.setMaximumHeight(110)
        layout.addWidget(self.list)

        buttons = QHBoxLayout()
        self.btn_add_text = IconButton("🅣", _("Add a text layer at the playhead"))
        self.btn_add_image = IconButton("🖼️", _("Add a picture layer at the playhead"))
        self.btn_add_pixelate = IconButton("▦", _("Add a pixelate area at the playhead"))
        self.btn_delete = IconButton("✂️", _("Delete the layer from the playhead on"))
        self.btn_remove = IconButton("🗑️", _("Remove the whole layer"))
        self.btn_up = IconButton("▲", _("Move the layer up"))
        self.btn_down = IconButton("▼", _("Move the layer down"))
        for button in (self.btn_add_text, self.btn_add_image, self.btn_add_pixelate, self.btn_delete, self.btn_remove, self.btn_up,
                       self.btn_down):
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.btn_add_text.clicked.connect(self.add_text_requested.emit)
        self.btn_add_image.clicked.connect(self.add_image_requested.emit)
        self.btn_add_pixelate.clicked.connect(self.add_pixelate_requested.emit)
        self.btn_delete.clicked.connect(lambda: self.delete_requested.emit())
        self.btn_remove.clicked.connect(lambda: self.remove_requested.emit())
        self.btn_up.clicked.connect(lambda: self.move_requested.emit(-1))
        self.btn_down.clicked.connect(lambda: self.move_requested.emit(1))
        self.list.currentRowChanged.connect(self._row_changed)
        self._update_buttons()

    def _row_changed(self, row):
        self._update_buttons()
        self.selection_changed.emit(row)

    def _update_buttons(self):
        row = self.list.currentRow()
        self.btn_delete.setEnabled(row >= 0)
        self.btn_remove.setEnabled(row >= 0)
        self.btn_up.setEnabled(row > 0)
        self.btn_down.setEnabled(0 <= row < self.list.count() - 1)

    def current_row(self) -> int:
        return self.list.currentRow()

    def set_labels(self, labels: list, select: int = -1, notify: bool = False):
        """Show the layers. By default no selection signal is sent."""
        self.list.blockSignals(not notify)
        self.list.clear()
        self.list.addItems(labels)
        self.list.setCurrentRow(select if 0 <= select < len(labels) else -1)
        self.list.blockSignals(False)
        self._update_buttons()

    def select_row(self, row: int, notify: bool = False):
        self.list.blockSignals(not notify)
        self.list.setCurrentRow(row)
        self.list.blockSignals(False)
        self._update_buttons()

    def set_label(self, row: int, text: str):
        if 0 <= row < self.list.count():
            self.list.item(row).setText(text)

    def reset_ui(self):
        self.set_labels([])
