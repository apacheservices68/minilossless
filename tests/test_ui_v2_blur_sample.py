# Author: Banh Vinh (@apacheservices68)
"""12262026 The sample of the face blur on the Watermark & AI page."""
import numpy as np
import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtTest import QTest

from app.ui_v2.blur_sample import to_pixels
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg


@pytest.fixture
def window(app, tmp_path):
    window = MainWindowV2()
    window.show()
    window.set_active_video(make_keyframe_video(tmp_path / "clip.mp4"))
    window.tabs.setCurrentIndex(1)
    wait_until(lambda: window.engine.player.duration() > 0 and window.crop_tab.picture_size() == (128, 72))
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def stripes(width=1280, height=720):
    """Black and white columns, 8 pixels each: any blur turns them gray."""
    picture = QImage(width, height, QImage.Format.Format_RGB32)
    picture.fill(QColor("white"))
    painter = QPainter(picture)
    for x in range(0, width, 16):
        painter.fillRect(x, 0, 8, height, QColor("black"))
    painter.end()
    return picture


def test_the_sample_shows_the_chosen_blur(window):
    page = window.advance_tab
    sample, filters = page.blur_sample, page.ai_filters_widget
    assert not sample.item.isVisible()
    filters.chk_face_blur.setChecked(True)
    assert sample.item.isVisible()
    assert page.player_view.scene.sceneRect().contains(sample.item.sceneBoundingRect())

    picture = stripes()
    for style, strength in (("Gaussian", 60), ("Box", 60), ("Pixel", 60), ("Blackout", 15)):
        filters.cb_face_blur_style.setCurrentIndex(filters.cb_face_blur_style.findData(style))
        filters.spin_face_blur_strength.setValue(strength)
        sample.draw(picture, filters.get_state())
        middle = to_pixels(sample.item.image)[20:-20, 20:-20]
        assert middle.max() == 0 if style == "Blackout" else np.std(middle) < 100
        assert np.std(middle) < np.std(to_pixels(picture.convertToFormat(QImage.Format.Format_RGB888)))
    filters.spin_face_blur_pct.setValue(50)
    assert sample.item.blurred().height() == pytest.approx(sample.item.rect.height() / 2)

    filters.chk_face_blur.setChecked(False)
    assert not sample.item.isVisible()


def test_the_sample_is_no_edit(window, tmp_path):
    """It is not exported, not a watermark, and comes back after another video."""
    page = window.advance_tab
    page.ai_filters_widget.chk_face_blur.setChecked(True)
    assert page.overlay_items == []
    page.blur_sample.item.setPos(-5000, -5000)  # dragged away: nothing to blur there, and no crash
    page.blur_sample.draw(stripes(), page.ai_filters_widget.get_state())
    window.close_video()
    assert not page.blur_sample.item.isVisible()
    window.set_active_video(make_keyframe_video(tmp_path / "other.mp4"))
    page.ai_filters_widget.chk_face_blur.setChecked(True)
    assert page.blur_sample.item.isVisible() and page.blur_sample.item.scene() is page.player_view.scene


def test_dragging_the_sample_leaves_the_selected_text_alone(window):
    page = window.advance_tab
    page.text_editor_widget.txt_overlay_text.setText("Text")
    page.add_new_text_overlay()
    text = page.overlay_items[0]
    page.ai_filters_widget.chk_face_blur.setChecked(True)
    sample, view = page.blur_sample.item, page.player_view.view
    text.setPos(0, 0)
    text.setScale(0.2)  # the test video is tiny; keep the text off the sample
    text.setSelected(True)
    place, before = text.pos(), sample.pos()
    port, start = view.viewport(), view.mapFromScene(sample.sceneBoundingRect().center())
    assert view.itemAt(start) is sample
    QTest.mousePress(port, Qt.MouseButton.LeftButton, pos=start)
    for step in range(1, 6):
        QTest.mouseMove(port, start + QPoint(step * 10, step * 6))
    QTest.mouseRelease(port, Qt.MouseButton.LeftButton, pos=start + QPoint(50, 30))
    moved = view.mapFromScene(sample.sceneBoundingRect().center()) - start
    assert abs(moved.x() - 50) <= 2 and abs(moved.y() - 30) <= 2 and sample.pos() != before
    assert text.pos() == place and text.isSelected()
