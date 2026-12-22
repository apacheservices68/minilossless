# Author: Banh Vinh (@apacheservices68)
"""12212026 The v2 Resize & Rotate page runs the v1 ResizeRotateTab logic on the shared player."""
import subprocess

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QWidget

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.utils.resize_rotate_tab import ResizeRotateTab
from app.ui_v2.label_button import LabelButton
from tests.helpers import wait_until
from app.ui_v2.main_window_v2 import MainWindowV2
from app.ui_v2.resize_page import ResizePageV2

PAGE = 4


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1300, 800)
    window.show()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


@pytest.fixture
def video(tmp_path):
    path = str(tmp_path / "a.mp4")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:rate=10:duration=4",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", path], capture_output=True, check=True)
    return path


def test_the_v1_class_is_put_back_and_the_page_is_v2(window):
    assert main_window_module.ResizeRotateTab is ResizeRotateTab
    assert type(window.resize_tab) is ResizePageV2


def test_the_page_uses_the_shared_player(window):
    tab = window.resize_tab
    assert tab.left_layout.video_player_widget.player is window.engine.player
    window.tabs.setCurrentIndex(PAGE)
    assert window.engine.player.videoOutput() is tab.player_view.video_item
    window.tabs.setCurrentIndex(0)
    assert window.engine.player.videoOutput() is window.engine.video_widget


def test_buttons_are_text_buttons(window):
    right = window.resize_tab.right_layout
    assert isinstance(right.resize_block.apply_button, LabelButton)
    assert right.resize_block.apply_button.text() == "Resize"
    assert right.rotate_block.apply_button.text() == "Rotate"
    assert right.cut_block.apply_button.text() == "Cut"
    assert right.stabilize_block.apply_button.text() == "Stabilize"


def test_a_video_sets_the_resize_fields(window, video):
    window.set_active_video(video)
    window.tabs.setCurrentIndex(PAGE)
    block = window.resize_tab.right_layout.resize_block
    assert block.get_values() == (160, 90)


def test_the_preview_rotation_reaches_the_item(window, video):
    window.set_active_video(video)
    window.tabs.setCurrentIndex(PAGE)
    view = window.resize_tab.player_view
    view.video_item.setSize(__import__("PyQt6.QtCore", fromlist=["QSizeF"]).QSizeF(160, 90))
    window.resize_tab.on_preview_rotate("Rotate 90°")
    assert not view.video_item.transform().isIdentity()


def test_no_sideways_overflow_in_the_right_column(window):
    window.tabs.setCurrentIndex(PAGE)
    scroll = window.resize_tab.right_layout.options_scroll
    assert not scroll.horizontalScrollBar().isVisible()
    assert scroll.widget().minimumSizeHint().width() <= scroll.viewport().width()


def test_log_has_copy_and_clear(window):
    window.log_output.append("hello")
    window.log_copy_button.click()
    from PyQt6.QtWidgets import QApplication
    assert "hello" in QApplication.clipboard().text()
    window.log_clear_button.click()
    assert window.log_output.toPlainText() == ""


def test_each_tool_opens_and_closes_on_its_own(window):
    """12222026 Opening one leaves the others as they are; the main button is the one of the tool opened last."""
    window.tabs.setCurrentIndex(PAGE)
    right = window.resize_tab.right_layout
    tools = right.tools
    blocks = (right.rotate_block, right.resize_block, right.speed_block, right.cut_block, right.stabilize_block,
              right.color_block)
    opened = lambda: [section.is_expanded() for section in tools.sections]
    assert opened() == [True, False, False, False, False, False]
    for index, block in enumerate(blocks[1:], 1):
        tools.sections[index].header.click()
        assert opened() == [i <= index for i in range(6)]
        assert [b.apply_button.isVisible() for b in blocks] == [b is block for b in blocks]
    wait_until(lambda: all(section.reveal.animation.state() == section.reveal.animation.State.Stopped
                           for section in tools.sections))
    assert all(b.isVisible() for b in blocks)
    # Closing the current one gives the button to the tool used before it; closing another one changes nothing
    tools.sections[5].header.click()
    assert opened() == [True, True, True, True, True, False] and tools.current_tool() == 4
    tools.sections[0].header.click()
    assert opened() == [False, True, True, True, True, False] and tools.current_tool() == 4
    for index in (1, 2, 3, 4):
        tools.sections[index].header.click()
    assert not any(opened()) and right.action_bar.current_button() is blocks[4].apply_button


def test_work_on_an_open_tool_gives_it_the_main_button(window):
    """12222026 With several open, the button must run the tool whose settings were just changed."""
    window.tabs.setCurrentIndex(PAGE)
    right = window.resize_tab.right_layout
    right.tools.sections[2].header.click()
    assert right.action_bar.current_button() is right.speed_block.apply_button
    field = next(w for w in right.rotate_block.findChildren(QWidget) if w.isEnabled() and w.isVisible())
    QTest.mousePress(field, Qt.MouseButton.LeftButton)
    QTest.mouseRelease(field, Qt.MouseButton.LeftButton)
    assert right.action_bar.current_button() is right.rotate_block.apply_button
    assert [s.header.property("current") for s in right.tools.sections] == [True, False, False, False, False, False]


def test_the_apply_button_keeps_the_state_the_v1_block_gives_it(window):
    block = window.resize_tab.right_layout.speed_block
    block.set_idle(False)
    assert not block.apply_button.isEnabled()
    block.set_idle(True)
    assert block.apply_button.isEnabled()
