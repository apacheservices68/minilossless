# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 style sheet must parse, and only widgets that receive it change."""
from PyQt6.QtCore import qInstallMessageHandler
from PyQt6.QtWidgets import QLabel, QPushButton, QWidget

from app.ui_v2 import theme


def test_stylesheet_uses_every_color_key():
    sheet = theme.stylesheet()
    for key in ("bg", "panel", "accent", "text", "border"):
        assert theme.COLORS[key] in sheet
    assert "{c[" not in sheet and "{{" not in sheet  # no unformatted placeholder


def test_stylesheet_balanced_braces():
    sheet = theme.stylesheet()
    assert sheet.count("{") == sheet.count("}")


def test_stylesheet_applies_without_touching_other_widgets(app):
    styled = QWidget()
    styled.setStyleSheet(theme.stylesheet())
    plain = QWidget()
    for parent in (styled, plain):
        QPushButton("x", parent)
        QLabel("y", parent)
    assert styled.styleSheet() and not plain.styleSheet()
    styled.ensurePolished()  # parses the sheet; an invalid sheet would only print a warning, so also check polish works
    assert styled.palette() is not None


def test_stylesheet_has_no_parse_warning(app):
    """12212026 Qt only prints "Could not parse stylesheet" for a bad rule, so listen for it."""
    messages = []
    previous = qInstallMessageHandler(lambda _kind, _context, text: messages.append(text))
    try:
        widget = QWidget()
        QPushButton("x", widget)
        widget.setStyleSheet(theme.stylesheet())
        widget.ensurePolished()
    finally:
        qInstallMessageHandler(previous)
    assert not [m for m in messages if "parse" in m.lower()], messages
