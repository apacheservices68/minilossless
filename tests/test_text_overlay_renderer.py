# Author: Banh Vinh (@apacheservices68)
import pytest
from PyQt6.QtCore import QRectF, QSizeF
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import QGraphicsScene

from app.services.text_overlay_renderer import render_text_overlay_image
from app.ui.components.video_player_preview_widget import DraggableTextItem

WIDTH, HEIGHT = 640, 480


def ink_box(image):
    xs, ys = [], []
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 0:
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


@pytest.mark.parametrize("angle,opacity", [(0.0, 1.0), (30.0, 0.5)])
def test_export_overlay_matches_preview(app, angle, opacity):
    scene = QGraphicsScene()
    video_item = QGraphicsVideoItem()
    video_item.setSize(QSizeF(WIDTH, HEIGHT))
    item = DraggableTextItem(text="Text 3 gy", font_size=48, angle=angle, opacity=opacity)
    item.setPos(120, 200)
    scene.addItem(item)  # video_item is left out of the scene: the preview only has text

    preview = QImage(WIDTH, HEIGHT, QImage.Format.Format_ARGB32_Premultiplied)
    preview.fill(0)
    painter = QPainter(preview)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    frame = QRectF(0, 0, WIDTH, HEIGHT)
    scene.render(painter, frame, frame)
    painter.end()

    scene.addItem(video_item)
    exported = render_text_overlay_image([item], video_item, WIDTH, HEIGHT)

    assert ink_box(exported) == ink_box(preview)


def alpha_values(image):
    return {image.pixelColor(x, y).alpha() for y in range(image.height()) for x in range(image.width())}


def test_low_opacity_text_shows_no_outline_through_the_fill(app):
    scene = QGraphicsScene()
    video_item = QGraphicsVideoItem()
    video_item.setSize(QSizeF(WIDTH, HEIGHT))
    scene.addItem(video_item)
    item = DraggableTextItem(text="Hi", font_size=96, opacity=0.5)
    item.setPos(100, 100)
    scene.addItem(item)

    image = render_text_overlay_image([item], video_item, WIDTH, HEIGHT)

    # 12062026 Fill drawn over outline at 50% would reach about 75%; one layer never goes above 50%
    assert max(alpha_values(image)) <= 128 + 2
    assert max(alpha_values(image)) >= 128 - 2


def test_full_opacity_text_is_unchanged(app):
    scene = QGraphicsScene()
    video_item = QGraphicsVideoItem()
    video_item.setSize(QSizeF(WIDTH, HEIGHT))
    scene.addItem(video_item)
    item = DraggableTextItem(text="Hi", font_size=96, opacity=1.0)
    item.setPos(100, 100)
    scene.addItem(item)

    assert max(alpha_values(render_text_overlay_image([item], video_item, WIDTH, HEIGHT))) == 255
