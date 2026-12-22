# Author: Banh Vinh (@apacheservices68)
"""12222026 The v2 Keyframes page runs the v1 KeyframeTab logic on the shared player."""
import subprocess

import pytest

import app.ui.main_window as main_window_module
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.ui.components.keyframe.keyframe_tab import KeyframeTab
from app.ui_v2.keyframes_page import KeyframesPageV2
from app.ui_v2.label_button import LabelButton
from app.ui_v2.main_window_v2 import MainWindowV2

PAGE = 6


@pytest.fixture
def window(app):
    window = MainWindowV2()
    window.resize(1300, 800)
    window.show()
    window.tabs.setCurrentIndex(PAGE)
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
    assert main_window_module.KeyframeTab is KeyframeTab
    assert type(window.keyframe_tab) is KeyframesPageV2


def test_the_player_draws_in_the_scene_of_the_layers_on_this_page_only(window):
    view = window.keyframe_tab.player_view
    assert view.player is window.engine.player
    assert window.engine.player.videoOutput() is view.video_item
    window.tabs.setCurrentIndex(0)
    assert window.engine.player.videoOutput() is window.engine.video_widget


def test_buttons_are_words(window):
    right = window.keyframe_tab.right_layout
    assert isinstance(right.layers_block.btn_add_text, LabelButton)
    assert right.layers_block.btn_add_text.text() == "Text"
    assert right.layers_block.btn_delete.text() == "Delete from here"
    assert right.keyframes_block.btn_toggle.text() == "Add key"
    assert right.apply_button.text() == "Apply"
    assert right.props_block.btn_follow.text() == "Follow face"


def test_a_text_layer_and_a_keyframe_work(window, video):
    window.set_active_video(video)
    tab = window.keyframe_tab
    tab.add_text_layer()
    assert len(tab.layers) == 1
    layer = tab.layers[0]
    assert tab.items[layer.id].scene() is tab.scene
    tab.toggle_keyframe()
    assert window.keyframe_tab.right_layout.keyframes_block.btn_toggle.text() in ("Add key", "Remove key")


def test_the_edit_menu_commands_exist(window):
    texts = [a.text().split("\t")[0] for a in window.edit_menu.actions() if not a.isSeparator()]
    assert "Add text layer" in texts


def test_no_sideways_overflow_in_the_right_column(window):
    scroll = window.keyframe_tab.right_layout.options_scroll
    assert scroll.widget().minimumSizeHint().width() <= scroll.viewport().width()


def test_the_pixelate_frame_is_the_v2_one_also_after_undo_and_a_reload(window, video):
    """12222026 Only the preview of v2 draws it; v1 and the export keep the v1 item."""
    from app.services import keyframe_renderer
    from app.ui_v2.pixelate_item_v2 import PixelateItemV2
    window.set_active_video(video)
    tab = window.keyframe_tab
    layer = tab.add_pixelate(8, 8, "linear")
    item = tab.items[layer.id]
    assert type(item) is PixelateItemV2 and item.scene() is tab.scene and item.isSelected()
    tab.add_text_layer()
    tab.undo()
    assert [type(i) for i in tab.items.values()] == [PixelateItemV2]
    tab.set_state(tab.get_state())
    assert [type(i) for i in tab.items.values()] == [PixelateItemV2]
    assert type(keyframe_renderer.make_item(layer)) is keyframe_renderer.PixelateOverlayItem


def test_the_pixelate_frame_is_seen_on_red(app):
    from PyQt6.QtGui import QColor, QImage, QPainter
    from app.ui.overlay.pixelate_overlay_item import FRAME_COLOR, PixelateOverlayItem
    from app.ui_v2.pixelate_item_v2 import PixelateItemV2

    def differing(item):
        image = QImage(200, 120, QImage.Format.Format_RGB32)
        image.fill(QColor(FRAME_COLOR))
        painter = QPainter(image)
        painter.translate(40, 30)
        item.paint(painter, None)
        painter.end()
        return sum(image.pixelColor(100, y) != QColor(FRAME_COLOR) for y in range(120))

    assert differing(PixelateOverlayItem(120, 60)) == 0  # v1: red on red
    assert differing(PixelateItemV2(120, 60)) >= 4


def test_follow_face_is_in_sight_on_a_small_screen(app, window, video):
    """12222026 It was below the fold at 1366x768. A text layer shows its size at that place instead."""
    window.resize(1366, 768)
    window.set_active_video(video)
    tab = window.keyframe_tab
    tab.add_pixelate(8, 8, "linear")
    for _round in range(5):
        app.processEvents()
    right = tab.right_layout
    button = right.props_block.btn_follow
    assert button.isVisible() and button.visibleRegion().boundingRect().height() == button.height()
    assert right.options_scroll.verticalScrollBar().maximum() <= 30  # taller system fonts (Windows) need a few pixels
    tab.add_text_layer()
    assert not button.isVisible() and right.keyframes_block.spins["font_size"].isVisible()
