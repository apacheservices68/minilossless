# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
from PyQt6.QtCore import Qt

from app.core import i18n, user_cache


class LanguageDialog(QDialog):
    """First-run choice. It is bilingual because no language has been picked yet."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Language / Ngôn ngữ")
        self.language = i18n.DEFAULT_LANGUAGE

        layout = QVBoxLayout(self)
        label = QLabel("Choose your language\nChọn ngôn ngữ")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)

        row = QHBoxLayout()
        self.buttons = {}
        for code, name in i18n.LANGUAGES.items():
            button = QPushButton(name)
            button.setMinimumWidth(130)
            button.clicked.connect(lambda _checked, value=code: self.choose(value))
            self.buttons[code] = button
            row.addWidget(button)
        layout.addLayout(row)

    def choose(self, code: str):
        self.language = code
        self.accept()


def init_language() -> str:
    """Apply the saved language; ask once when nothing is saved. Closing the popup means English."""
    code = user_cache.load_language()
    if code not in i18n.LANGUAGES:
        dialog = LanguageDialog()
        dialog.exec()
        code = dialog.language
        try:
            user_cache.save_language(code)
        except OSError as e:
            print(f"Could not save the language: {e}")
    i18n.set_language(code)
    return code
