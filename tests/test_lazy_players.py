# Author: Banh Vinh (@apacheservices68)
"""A tab's player gets the video only when the tab is open; other tabs get it (with a spinner) when they are opened."""
import subprocess
import time

import pytest
from PyQt6.QtCore import QUrl

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.safe_media_player import SafeMediaPlayer
from app.ui.components.lazy_player import spinner_rest_ms
from app.ui.main_window import MainWindow
from tests.helpers import needs_ffmpeg, wait_until


def make_video(path, seconds=3):
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc=size=160x90:rate=10:duration={seconds}",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)], capture_output=True, check=True)
    return str(path)


@pytest.fixture
def window(app, monkeypatch):
    calls = []
    real = SafeMediaPlayer.setSource

    def counting(player, url):
        if not url.isEmpty():
            calls.append(player)
        real(player, url)

    monkeypatch.setattr(SafeMediaPlayer, "setSource", counting)
    window = MainWindow()
    window.source_calls = calls
    yield window
    window.cancel_all_jobs()
    window.close_video()


def players(window):
    lazy = window.lazy_players
    return {tab: lazy.loaded.get(tab) for tab in lazy.tabs}


@needs_ffmpeg
def test_only_the_open_tab_gets_the_video(window, tmp_path):
    window.set_active_video(make_video(tmp_path / "a.mp4"))
    loaded = [tab for tab, path in players(window).items() if path]
    assert loaded == [window.basic_tab]
    assert len(window.source_calls) == 1
    # The path and state still reach every tab, so jobs and the project file are not affected
    assert window.keyframe_tab.current_video_path == window.crop_tab.current_video_path == str(tmp_path / "a.mp4")


@needs_ffmpeg
def test_opening_a_tab_loads_it_once_with_a_spinner(window, tmp_path):
    window.show()
    window.set_active_video(make_video(tmp_path / "a.mp4"))
    tab = window.subtitle_tab
    window.tabs.setCurrentWidget(tab)
    overlay = window.lazy_players.overlays[tab]
    assert overlay.isVisible()  # the spinner is up while the player loads
    started = time.monotonic()
    wait_until(lambda: not overlay.isVisible())
    assert time.monotonic() - started > 0.5  # a clip that loads at once still shows the spinner for about a second
    assert tab.left_layout.video_player_widget.player.duration() > 0
    count = len(window.source_calls)
    window.tabs.setCurrentWidget(window.basic_tab)
    window.tabs.setCurrentWidget(tab)  # back again: nothing is loaded and no spinner
    assert len(window.source_calls) == count and not overlay.isVisible()


@needs_ffmpeg
def test_a_new_video_loads_in_the_open_tab_and_older_tabs_reload_when_opened(window, tmp_path):
    window.show()
    first, second = make_video(tmp_path / "a.mp4"), make_video(tmp_path / "b.mp4", 4)
    window.set_active_video(first)
    window.tabs.setCurrentWidget(window.crop_tab)
    wait_until(lambda: window.crop_tab.video_player_widget.player.duration() > 0)
    window.set_active_video(second)  # the user is on the crop tab
    assert window.lazy_players.loaded.get(window.crop_tab) == second
    assert window.lazy_players.loaded.get(window.basic_tab) is None  # it will take the new video when opened
    window.tabs.setCurrentWidget(window.basic_tab)
    assert window.lazy_players.overlays[window.basic_tab].isVisible()
    wait_until(lambda: window.basic_tab.video_player_widget.player.duration() > 3500)
    assert window.lazy_players.loaded[window.basic_tab] == second


def test_closing_the_video_forgets_what_was_loaded(window, tmp_path):
    window.lazy_players.loaded[window.basic_tab] = "x.mp4"
    window.reset_workspace()
    assert window.lazy_players.loaded == {}


@pytest.mark.parametrize("elapsed,total", [(0, 1000), (300, 1000), (999, 1000), (1000, 1000), (1500, 2000), (2100, 3000)])
def test_the_spinner_stays_up_for_a_whole_number_of_seconds_at_least_one(elapsed, total):
    assert elapsed + spinner_rest_ms(elapsed) == total
