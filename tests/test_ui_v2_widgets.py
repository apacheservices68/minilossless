# Author: Banh Vinh (@apacheservices68)
"""12212026 Panel and CollapsibleSection."""
from PyQt6.QtWidgets import QLabel

from PyQt6.QtWidgets import QGroupBox

from app.ui_v2.widgets import CollapsibleSection, Panel, strip_group_titles


def test_panel_title_is_upper_case_and_holds_content(app):
    content = QLabel("x")
    panel = Panel("Capture frames", content)
    assert panel.title_label.text() == "CAPTURE FRAMES"
    assert content.parent() is panel


def test_collapsible_is_closed_by_default_and_toggles(app):
    content = QLabel("x")
    section = CollapsibleSection("Merge", content)
    section.show()
    assert not section.is_expanded() and content.isHidden()
    section.header.click()
    assert section.is_expanded() and not content.isHidden()
    section.set_expanded(False)
    assert content.isHidden() and not section.header.isChecked()


def test_strip_group_titles(app):
    holder = QLabel()
    group = QGroupBox("Volume", holder)
    strip_group_titles(holder)
    assert group.title() == ""
