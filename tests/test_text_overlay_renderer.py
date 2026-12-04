import os

import pytest
from PyQt6.QtCore import QRectF, QSizeF
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import QApplication, QGraphicsScene

from app.services.text_overlay_renderer import render_text_overlay_image
from app.ui.components.video_player_preview_widget import DraggableTextItem

WIDTH, HEIGHT = 640, 480


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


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
    scene.addItem(item)  # video_item để ngoài scene: preview chỉ có chữ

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
