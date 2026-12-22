# Author: Banh Vinh (@apacheservices68)
"""12212026 Small building blocks of the v2 look: a titled panel and a collapsible section."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QGroupBox, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget


def escape_mnemonic(text: str) -> str:
    """12212026 Qt reads a single "&" as a keyboard mnemonic and hides it; "&&" shows the character."""
    return text.replace("&", "&&")


class Panel(QFrame):
    """A framed block with an upper-case title row, like the panels of an editor."""

    def __init__(self, title: str, content: QWidget = None, parent=None):
        super().__init__(parent)
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.title_label = QLabel(title.upper())
        self.title_label.setObjectName("panelTitle")
        self.title_label.setFixedHeight(30)
        layout.addWidget(self.title_label)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(12, 4, 12, 12)
        self.body.setSpacing(8)
        layout.addLayout(self.body)
        if content is not None:
            self.body.addWidget(content)


class CollapsibleSection(QWidget):
    """A header you click to show or hide its content. Collapsed by default, so a tall tool list stays short."""

    def __init__(self, title: str, content: QWidget, expanded: bool = False, parent=None):
        super().__init__(parent)
        self.content = content
        self.header = QToolButton()
        self.header.setText(escape_mnemonic(title))
        self.header.setCheckable(True)
        self.header.setChecked(expanded)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.header.setStyleSheet("QToolButton { border: none; border-top: 1px solid #2b2e34; padding: 8px 12px;"
                                  " font-weight: 600; text-align: left; background: #1f2227; }")
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.header.toggled.connect(self.set_expanded)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        layout.addWidget(content)
        content.setVisible(expanded)

    def is_expanded(self) -> bool:
        return self.header.isChecked()

    def set_expanded(self, expanded: bool):
        self.header.setChecked(expanded)
        self.header.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.content.setVisible(expanded)


def strip_group_titles(widget: QWidget) -> QWidget:
    """12212026 A v1 widget wraps its content in a titled QGroupBox. Inside a Panel the Panel shows the title."""
    for group in widget.findChildren(QGroupBox):
        group.setTitle("")
    return widget
