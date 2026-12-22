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


def test_a_section_title_shows_its_ampersand(app):
    """12222026 "Speed up & Slow down" was drawn as "Speed up _Slow down"."""
    assert CollapsibleSection("Speed up & Slow down", QLabel("x")).header.text() == "Speed up && Slow down"


def test_the_source_bar_is_one_row_and_shortens_a_long_name(app):
    from app.ui_v2 import theme
    from app.ui_v2.cut_panels import SourceBarV2
    bar = SourceBarV2(None, compact=True)
    bar.setStyleSheet(theme.stylesheet())
    path = "/some/folder/" + "a long name " * 12 + ".mp4"
    bar.set_video_path(path)
    bar.resize(600, 45)
    bar.show()
    app.processEvents()
    assert bar.sizeHint().height() < 50 and bar.minimumSizeHint().width() < 400
    assert bar.lbl_video_path.text().endswith(".mp4") and "…" in bar.lbl_video_path.shown_text()
    assert bar.lbl_folder.text() == "/some/folder" and bar.lbl_video_path.toolTip() == path
    bar.set_video_path("")
    assert bar.lbl_video_path.text().startswith("No video") and bar.lbl_folder.text() == ""
