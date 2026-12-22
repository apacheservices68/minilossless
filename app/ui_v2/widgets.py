# Author: Banh Vinh (@apacheservices68)
"""12212026 Small building blocks of the v2 look: panels, collapsible sections and the bar of the main button."""
from PyQt6.QtCore import QEasingCurve, QEvent, Qt, QVariantAnimation
from PyQt6.QtWidgets import (
    QAbstractSlider, QAbstractSpinBox, QComboBox, QFrame, QGroupBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
    QVBoxLayout, QWidget,
)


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
        self.body.setContentsMargins(12, 4, 12, 10)
        self.body.setSpacing(8)
        layout.addLayout(self.body)
        if content is not None:
            self.body.addWidget(content)


class Reveal(QWidget):
    """
    12222026 Slides its content open and closed. The content keeps its full height and is cut off at the bottom, so its
    fields are not squeezed on the way. Off the screen (building a page, another page open) the change is immediate.
    """
    DURATION_MS = 250
    NO_LIMIT = 16777215  # QWIDGETSIZE_MAX, which PyQt6 does not export

    def __init__(self, content: QWidget, opened: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("clear")
        self.content = content
        self.opened = opened
        self.content_minimum = None  # its own minimum height, while the animation replaces it
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(content)
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(self.DURATION_MS)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.animation.valueChanged.connect(self.setFixedHeight)
        self.animation.finished.connect(self.settle)
        self.settle()

    def set_open(self, opened: bool):
        if opened == self.opened:
            return
        start = self.height() if not self.isHidden() else 0
        self.opened = opened
        self.animation.stop()
        self.release()
        parent = self.parentWidget()
        if parent is None or not parent.isVisible():
            self.settle()
            return
        self.setFixedHeight(start)  # before it is shown, or the full height would flash
        self.content.show()
        self.show()
        full = self.full_height()
        self.content_minimum = self.content.minimumHeight()
        self.content.setMinimumHeight(full)
        self.animation.setStartValue(start)
        self.animation.setEndValue(full if opened else 0)
        self.animation.start()

    def full_height(self) -> int:
        # Its own width is not known before the first time it is shown
        layout, width = self.layout(), self.parentWidget().contentsRect().width()
        layout.activate()
        return layout.totalHeightForWidth(width) if layout.hasHeightForWidth() else layout.totalSizeHint().height()

    def release(self):
        """Give the heights back to the layouts."""
        if self.content_minimum is not None:
            self.content.setMinimumHeight(self.content_minimum)
            self.content_minimum = None
        self.setMinimumHeight(0)
        self.setMaximumHeight(self.NO_LIMIT)

    def settle(self):
        self.content.setVisible(self.opened)
        self.setVisible(self.opened)
        self.release()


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
        self.header.setObjectName("sectionHeader")  # 12222026 its look is in theme.py
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.header.toggled.connect(self.set_expanded)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        self.reveal = Reveal(content, expanded)
        layout.addWidget(self.reveal)

    def is_expanded(self) -> bool:
        return self.header.isChecked()

    def set_expanded(self, expanded: bool):
        self.header.setChecked(expanded)
        self.header.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        self.reveal.set_open(expanded)


class ActionBar(QFrame):
    """
    12222026 The place of the main button (Export, Apply, Burn...). Every page puts one at the same spot, at the bottom of
    its right column, outside the scroll area: it is always in sight, and it is the only blue button of the page.
    """

    def __init__(self, *buttons, parent=None):
        super().__init__(parent)
        self.setObjectName("actionBar")
        self.buttons = []
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(10, 10, 10, 10)
        self.box.setSpacing(6)
        self.button_row = QHBoxLayout()
        self.button_row.setSpacing(6)
        self.box.addLayout(self.button_row)
        for button in buttons:
            self.add_button(button)

    def add_button(self, button: QPushButton):
        """Take a button of the page (its signals stay connected). With several, show_only picks the visible one."""
        button.setProperty("accent", True)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.buttons.append(button)
        self.button_row.addWidget(button, 1)

    def add_side_button(self, button: QPushButton):
        """12222026 A plain button. It goes to the left, so the main button ends at the same spot on every page."""
        self.button_row.insertWidget(0, button)

    def add_status(self, *widgets):
        """Progress and status go above the button, so the button keeps the same place on every page."""
        for index, widget in enumerate(widgets):
            self.box.insertWidget(index, widget)

    def show_only(self, button: QPushButton):
        for other in self.buttons:
            other.setVisible(other is button)

    def current_button(self) -> QPushButton:
        return next(button for button in self.buttons if not button.isHidden())


class ToolSections(QFrame):
    """
    12222026 The tools of a page that has several. Each one opens and closes on its own click. The action bar shows the
    button of the current tool: the one opened or edited last, marked by the blue line at its title.
    """
    VALUE_WIDGETS = (QAbstractSpinBox, QComboBox, QAbstractSlider)  # the wheel changes them without a click

    def __init__(self, action_bar: ActionBar, parent=None):
        super().__init__(parent)
        self.setObjectName("panel")
        self.action_bar = action_bar
        self.sections = []
        self.tool_buttons = []
        self.recent = []  # indexes of the tools, the current one last
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(1, 1, 1, 1)
        self.box.setSpacing(0)

    def add_tool(self, title: str, content: QWidget, button: QPushButton):
        index = len(self.sections)
        section = CollapsibleSection(title, content, expanded=index == 0)
        section.header.setProperty("tool", True)
        section.header.toggled.connect(lambda opened, i=index: self.on_toggled(i, opened))
        self.sections.append(section)
        self.tool_buttons.append(button)
        self.recent.insert(0, index)
        self.box.addWidget(section)
        self.action_bar.add_button(button)
        for widget in (content, *content.findChildren(QWidget)):
            widget.installEventFilter(self)
        self.set_current(self.current_tool())

    def on_toggled(self, index: int, opened: bool):
        if opened:
            self.set_current(index)
        elif index == self.current_tool():
            # The tool used before it that is still open; with all closed, the button stays as it is
            still_open = [i for i in self.recent if self.sections[i].is_expanded()]
            if still_open:
                self.set_current(still_open[-1])

    def set_current(self, index: int):
        self.recent.remove(index)
        self.recent.append(index)
        for i, section in enumerate(self.sections):
            if section.header.property("current") != (i == index):
                section.header.setProperty("current", i == index)
                section.header.style().unpolish(section.header)
                section.header.style().polish(section.header)
        self.action_bar.show_only(self.tool_buttons[index])

    def current_tool(self) -> int:
        return self.recent[-1]

    def eventFilter(self, watched, event):
        """Work on the settings of an open tool makes it the current one, so the button never runs another tool."""
        kind = event.type()
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress) or (
                kind == QEvent.Type.Wheel and isinstance(watched, self.VALUE_WIDGETS)):
            for index, section in enumerate(self.sections):
                if index != self.current_tool() and section.is_expanded() and (
                        watched is section.content or section.content.isAncestorOf(watched)):
                    self.set_current(index)
                    break
        return super().eventFilter(watched, event)


def tighten(widget: QWidget) -> QWidget:
    """12222026 A v1 block brings the margins of its group box; inside a Panel, which has its own, they are wasted room."""
    for box in [widget, *widget.findChildren(QGroupBox)]:
        if box.layout() is not None:
            box.layout().setContentsMargins(0, 0, 0, 0)
    return widget


def strip_group_titles(widget: QWidget) -> QWidget:
    """12212026 A v1 widget wraps its content in a titled QGroupBox. Inside a Panel the Panel shows the title."""
    for group in widget.findChildren(QGroupBox):
        group.setTitle("")
    return widget
