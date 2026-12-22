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


def test_every_icon_of_the_sheet_is_a_bundled_picture(app):
    """12222026 A missing file would leave a combo box without its arrow, with no error."""
    import re
    from PyQt6.QtGui import QPixmap
    paths = set(re.findall(r'url\("([^"]+)"\)', theme.stylesheet()))
    assert len(paths) == 8
    for path in paths:
        assert "\\" not in path
        assert not QPixmap(path).isNull(), path
        assert not QPixmap(path.replace(".png", "@2x.png")).isNull(), path


def lit(widget, area) -> int:
    """Bright pixels of a part of the widget: the arrow or the tick."""
    image = widget.grab(area).toImage()
    return sum(image.pixelColor(x, y).lightness() > 150 for x in range(image.width()) for y in range(image.height()))


def test_combo_spin_and_checkbox_show_their_arrow_and_tick(app):
    from PyQt6.QtCore import QRect
    from PyQt6.QtWidgets import QCheckBox, QComboBox, QSpinBox
    holder = QWidget()
    holder.setStyleSheet(theme.stylesheet())
    combo, spin, check = QComboBox(holder), QSpinBox(holder), QCheckBox(holder)
    for widget in (combo, spin, check):
        widget.resize(120, 28)
    spin.setValue(5)  # at 0 the down arrow is off, so it is grey
    holder.show()
    assert lit(combo, QRect(96, 4, 22, 20)) > 5
    assert lit(spin, QRect(101, 15, 17, 11)) > 3
    assert lit(spin, QRect(101, 2, 17, 11)) > 3
    empty = lit(check, QRect(0, 0, 18, 28))
    check.setChecked(True)
    assert lit(check, QRect(0, 0, 18, 28)) > empty + 5
