# Author: Banh Vinh (@apacheservices68)
"""12222026 Files dropped on the v2 window, its recent files and the line about a new version."""
from pathlib import Path

import pytest
from PyQt6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PyQt6.QtGui import QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import QApplication

from app.core import recent_files
from app.services import update_service
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import wait_until


@pytest.fixture
def window(app, monkeypatch):
    window = MainWindowV2()
    opened = []
    monkeypatch.setattr(window, "set_active_video", opened.append)
    window.opened = opened
    window.show()
    app.processEvents()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def drop(window, *paths, on=None):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    target, copy = on or window.windowHandle(), Qt.DropAction.CopyAction
    buttons, keys = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    enter = QDragEnterEvent(QPoint(300, 300), copy, mime, buttons, keys)
    enter.ignore()
    QApplication.sendEvent(target, enter)
    if enter.isAccepted():
        QApplication.sendEvent(target, QDropEvent(QPointF(300, 300), copy, mime, buttons, keys))
        QApplication.processEvents()
    return enter.isAccepted()


@pytest.mark.parametrize("page", range(7))
def test_a_video_can_be_dropped_on_every_page(app, window, tmp_path, page):
    video = tmp_path / "Phim có dấu.MP4"
    video.write_bytes(b"x")
    window.tabs.setCurrentIndex(page)
    app.processEvents()
    assert drop(window, tmp_path / "missing.mp4", video)
    assert [Path(p) for p in window.opened] == [video]  # Qt writes C:/... on Windows too


def test_other_files_are_left_alone(window, tmp_path):
    other = tmp_path / "notes.txt"
    other.write_text("x")
    drop(window, other)  # a widget under the mouse may take it as text; the window opens nothing
    assert window.opened == []


def test_subtitles_need_a_video_and_go_to_their_table(app, window, tmp_path):
    subtitles = tmp_path / "a.srt"
    subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello\n", encoding="utf-8")
    drop(window, subtitles)
    assert window.subtitle_tab.right_layout.source_block.lines() == [] and window.tabs.currentIndex() == 0
    window.selected_video_path = str(tmp_path / "v.mp4")
    assert drop(window, subtitles)
    assert window.tabs.currentWidget() is window.subtitle_tab
    assert [line.text for line in window.subtitle_tab.right_layout.source_block.lines()] == ["Hello"]
    window.selected_video_path = ""


def test_recent_files_menu(window, tmp_path):
    assert not window.recent_menu.isEnabled()
    first, gone = tmp_path / "a & b.mp4", tmp_path / "gone.mp4"
    first.write_bytes(b"x")
    recent_files.add(str(gone))
    recent_files.add(str(first))
    window.fill_recent_menu()
    actions = window.recent_menu.actions()
    assert [a.text() for a in actions[:2]] == ["1. a && b.mp4", "2. gone.mp4"]
    actions[0].trigger()
    assert window.opened == [str(first)]
    window.recent_menu.actions()[1].trigger()  # says so and forgets it
    assert window.opened == [str(first)] and recent_files.load() == [str(first)]
    assert str(gone) in window.log_output.toPlainText()
    window.recent_menu.actions()[-1].trigger()
    assert recent_files.load() == [] and not window.recent_menu.isEnabled()


def test_the_new_version_is_one_line_that_can_be_switched_off(window, monkeypatch):
    monkeypatch.setattr(update_service, "fetch_latest", lambda: "v99.1.0")
    assert not window.lbl_update.isVisible() and window.act_updates.isChecked()
    window.start_update_check()
    wait_until(lambda: window.lbl_update.isVisible())
    assert "99.1.0" in window.lbl_update.text() and update_service.RELEASES_PAGE in window.lbl_update.text()
    window.act_updates.setChecked(False)
    assert not window.lbl_update.isVisible() and not update_service.is_enabled()
