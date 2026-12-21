# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 frame (menu bar, page bar, status bar) around the unchanged v1 tabs."""
import pytest

from app.ui_v2.main_window_v2 import MainWindowV2, page_titles


@pytest.fixture
def window(app):
    window = MainWindowV2()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def test_page_bar_has_one_button_per_tab(window):
    assert len(window.page_buttons) == window.tabs.count() == len(page_titles())
    assert [b.text() for b in window.page_buttons] == page_titles()
    assert window.tabs.tabBar().isHidden()


def test_page_button_switches_tab_and_menu_follows(window):
    window.page_buttons[3].click()
    assert window.tabs.currentIndex() == 3
    assert window.page_actions[3].isChecked()
    window.tabs.setCurrentIndex(5)
    assert window.page_buttons[5].isChecked() and window.page_actions[5].isChecked()


def test_menu_titles(window):
    titles = [a.text() for a in window.menuBar().actions()]
    assert titles == ["File", "View", "Tools", "Language", "Help"]


def test_log_reaches_console_and_status_bar(window):
    window.log("Hello\nsecond line")
    assert "Hello" in window.log_output.toPlainText()
    assert window.statusBar().currentMessage() == "Hello"


def test_log_toggle_hides_console(window):
    window.show()
    window.act_log.setChecked(False)
    assert window.log_group.isHidden()


def test_classic_signal(window):
    seen = []
    window.switch_to_classic.connect(lambda: seen.append(1))
    window.menuBar().actions()[4].menu().actions()[-1].trigger()
    assert seen == [1]
