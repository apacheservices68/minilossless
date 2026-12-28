# Author: Banh Vinh (@apacheservices68)
"""
12212026 Chooses the interface at start-up: the old one (v1) or the new one (v2).

12272026 v1 is switched off (V1_ENABLED): the app always opens v2, asks nothing and has no menu entry for v1. Its code
stays, the pages of v2 are built on it. With V1_ENABLED = True everything below works again:

Nothing is remembered. A plain start asks; `--ui v1` / `--ui v2` skips the question. Switching inside the app restarts
it with that argument (app/core/restart.py reuses sys.argv), so the choice made in the menu is not asked again.
"""
import sys

from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.core.i18n import _
from app.ui_v2 import theme

V1, V2 = "v1", "v2"
ARGUMENT = "--ui"
V1_ENABLED = False


def choice_from_args(argv) -> str:
    """Return "v1" or "v2" when argv has `--ui <value>`, else "" (ask the user)."""
    for index, value in enumerate(argv):
        if value == ARGUMENT and index + 1 < len(argv) and argv[index + 1] in (V1, V2):
            return argv[index + 1]
        if value.startswith(ARGUMENT + "=") and value.split("=", 1)[1] in (V1, V2):
            return value.split("=", 1)[1]
    return ""


def with_choice(argv, choice: str) -> list:
    """Return argv with any earlier `--ui` removed and `--ui <choice>` added after the program name."""
    rest, skip = [], False
    for index, value in enumerate(argv[1:], start=1):
        if skip:
            skip = False
        elif value == ARGUMENT:
            skip = True
        elif not value.startswith(ARGUMENT + "="):
            rest.append(value)
    return [argv[0], ARGUMENT, choice, *rest]


class UiChoiceDialog(QDialog):
    """Asks whether to try the new interface. Closing the box (Esc) keeps the classic one."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.choice = V1
        self.setWindowTitle(_("Try the new interface?"))
        self.setStyleSheet(theme.stylesheet())
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)
        message = QLabel(_(
            "Mini LosslessCut v2 has a dark, editor-style layout. Your files and projects stay the same.\n"
            "You can switch back at any time from the Help menu; the app restarts when you switch."))
        message.setWordWrap(True)
        layout.addWidget(message)
        row = QHBoxLayout()
        row.addStretch()
        self.btn_classic = QPushButton(_("Keep classic UI"))
        self.btn_try = QPushButton(_("Try v2"))
        self.btn_try.setProperty("accent", True)
        self.btn_classic.setDefault(True)
        self.btn_classic.clicked.connect(lambda: self.pick(V1))
        self.btn_try.clicked.connect(lambda: self.pick(V2))
        row.addWidget(self.btn_classic)
        row.addWidget(self.btn_try)
        layout.addLayout(row)

    def pick(self, choice: str):
        self.choice = choice
        self.accept()


def ask_choice() -> str:
    dialog = UiChoiceDialog()
    dialog.exec()
    return dialog.choice


def create_window(choice: str):
    """Return the main window of the chosen interface (v1 when the choice is anything else)."""
    if choice == V2:
        from app.ui_v2.main_window_v2 import MainWindowV2
        window = MainWindowV2()
        window.switch_to_classic.connect(lambda: switch_interface(window, V1))
        window.start_hardware_probe()
        window.start_update_check()
        return window
    from app.ui.main_window import MainWindow
    return MainWindow()


def switch_interface(window, choice: str):
    """Restart the app in the other interface; the window asks about running jobs while it closes."""
    previous = sys.argv
    sys.argv = with_choice(sys.argv, choice)
    window.restart_app()
    if window.isVisible():  # closing was refused (a job is running and the user said no): stay as we were
        sys.argv = previous


def start_window(argv=None):
    """Window for this start-up: from `--ui`, or from asking the user."""
    if not V1_ENABLED:
        return create_window(V2)
    choice = choice_from_args(argv if argv is not None else sys.argv) or ask_choice()
    return create_window(choice)
