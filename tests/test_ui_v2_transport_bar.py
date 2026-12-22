# Author: Banh Vinh (@apacheservices68)
"""12222026 The window must fit a small laptop screen, in both languages."""
import pytest

from app.core import i18n
from app.ui_v2.main_window_v2 import MainWindowV2

LAPTOP = (1280, 680)  # 1280x720 or 1366x768 with a task bar and a title bar


@pytest.mark.parametrize("language", ["en", "vi"])
def test_the_window_fits_a_small_laptop(app, language):
    i18n.set_language(language)
    window = MainWindowV2()
    window.resize(*LAPTOP)
    window.show()
    app.processEvents()
    try:
        for index in range(window.tabs.count()):
            window.tabs.setCurrentIndex(index)
            app.processEvents()
        assert (window.width(), window.height()) == LAPTOP
    finally:
        window.close()


def test_the_row_folds_when_narrow_and_unfolds_when_wide(app):
    window = MainWindowV2()
    window.show()
    bar = window.basic_tab.player_view.transport
    try:
        for width, folded in ((1280, True), (1900, False), (1280, True)):
            window.resize(width, 800)
            for _round in range(3):
                app.processEvents()
            assert bar.folded is folded
            view = window.basic_tab.player_view
            buttons = (view.btn_prev_seg, view.btn_play_pause, view.btn_next_seg, view.btn_set_start, view.btn_set_end,
                       view.btn_mute, view.btn_help_close)
            for button in buttons:
                assert button.isVisible() and button.width() >= button.minimumSizeHint().width()
    finally:
        window.close()
