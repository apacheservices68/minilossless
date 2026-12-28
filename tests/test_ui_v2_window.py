# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 frame (menu bar, page bar, status bar) around the unchanged v1 tabs."""
import pytest

from app.ui_v2 import launcher
from app.ui_v2.main_window_v2 import MainWindowV2, page_titles
from tests.helpers import wait_until


@pytest.fixture
def window(app):
    window = MainWindowV2()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def test_page_bar_has_one_button_per_tab(window):
    assert len(window.page_buttons) == window.tabs.count() == len(page_titles())
    assert [b.text() for b in window.page_buttons] == [t.replace("&", "&&") for t in page_titles()]
    assert window.tabs.tabBar().isHidden()


def test_page_button_switches_tab_and_menu_follows(window):
    window.page_buttons[3].click()
    assert window.tabs.currentIndex() == 3
    assert window.page_actions[3].isChecked()
    window.tabs.setCurrentIndex(5)
    assert window.page_buttons[5].isChecked() and window.page_actions[5].isChecked()


def test_menu_titles(window):
    titles = [a.text() for a in window.menuBar().actions()]
    assert titles == ["File", "Edit", "View", "Project", "Tools", "Language", "Help"]


def test_log_reaches_console_and_status_bar(window):
    window.log("Hello\nsecond line")
    assert "Hello" in window.log_output.toPlainText()
    assert window.statusBar().currentMessage() == "Hello"


def test_the_log_is_a_drawer_closed_at_first(app, window):
    """12222026 Its row, the View menu and what is shown always agree; closing it gives the room back."""
    window.resize(1366, 768)
    window.show()
    app.processEvents()
    assert not window.log_output.isVisible() and not window.log_buttons.isVisible()
    assert not window.act_log.isChecked() and window.log_header.isVisible()
    closed = window.log_group.height()
    window.log_header.click()
    app.processEvents()
    assert window.act_log.isChecked() and window.log_output.isVisible() and window.log_copy_button.isVisible()
    wait_until(lambda: window.log_group.height() > closed + 100)
    window.act_log.setChecked(False)
    assert not window.log_header.isChecked()
    wait_until(lambda: not window.log_output.isVisible())
    wait_until(lambda: window.log_group.height() == closed, timeout=5)
    assert window.log_group.height() == closed


def test_the_log_stays_open_on_the_next_page(app, window):
    window.show()
    window.log_header.click()
    window.tabs.setCurrentIndex(4)
    app.processEvents()
    assert window.log_output.isVisible()


def test_classic_signal(app, monkeypatch):
    """12272026 The menu entry is there only while v1 is switched on."""
    monkeypatch.setattr(launcher, "V1_ENABLED", True)
    window, seen = MainWindowV2(), []
    window.switch_to_classic.connect(lambda: seen.append(1))
    window.menuBar().actions()[-1].menu().actions()[-1].trigger()
    assert seen == [1]
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def edit_texts(window):
    return [a.text().split("\t")[0] for a in window.edit_menu.actions() if not a.isSeparator()]


def test_edit_menu_follows_page(window):
    assert edit_texts(window)[:5] == ["Undo", "Redo", "Add segment", "Update segment", "Delete segment"]
    window.tabs.setCurrentIndex(1)
    assert edit_texts(window) == ["Undo", "Redo", "Add text overlay", "Add image watermark", "Delete selected overlay"]
    window.tabs.setCurrentIndex(6)
    assert "Add pixelate area" in edit_texts(window)
    window.tabs.setCurrentIndex(4)
    assert "Apply resize" in edit_texts(window)
    window.tabs.setCurrentIndex(0)
    assert window.edit_menu.menuAction().isVisible()


def test_edit_commands_grey_until_a_video_is_open(window):
    assert all(not a.isEnabled() for a in window.edit_menu.actions() if not a.isSeparator())
    window.selected_video_path = "/tmp/x.mp4"
    window.refresh_edit_menu(0)
    assert all(a.isEnabled() for a in window.edit_menu.actions() if not a.isSeparator())


def test_set_start_command_calls_the_v1_method(window):
    window.selected_video_path = "/tmp/x.mp4"
    window.refresh_edit_menu(0)
    set_start = next(a for a in window.edit_menu.actions() if a.text().startswith("Set start"))
    assert set_start.text().endswith("I")
    set_start.trigger()
    assert window.basic_tab.segments_widget.txt_manual_start.text() == "00:00:00.000"


def test_ampersand_is_not_swallowed_as_a_mnemonic(window):
    assert window.page_buttons[1].text() == "Watermark && AI"
    assert window.page_actions[1].text() == "Watermark && AI"


def test_status_bar_shows_ffmpeg_and_nvenc(window):
    window.show_hardware(True, False)
    assert window.lbl_hardware.text() == "FFmpeg OK | NVENC not available"
    window.show_hardware(False, True)
    assert window.lbl_hardware.text() == "FFmpeg not found | NVENC OK"


def test_the_probe_fills_the_status_bar_in_the_background(window, mocker):
    mocker.patch("app.core.helpers.check_cuda_support", return_value=True)
    window.start_hardware_probe()
    assert "..." in window.lbl_hardware.text()
    wait_until(lambda: "NVENC OK" in window.lbl_hardware.text(), timeout=5)
    assert window.lbl_hardware.text().endswith("NVENC OK")
