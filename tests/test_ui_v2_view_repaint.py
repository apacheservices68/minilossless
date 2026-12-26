# Author: Banh Vinh (@apacheservices68)
"""12262026 Dragging a text over a paused video leaves nothing behind on the views of v2."""
import numpy as np
import pytest
from PyQt6.QtCore import QPoint, QSizeF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtMultimedia import QVideoFrame
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QGraphicsScene

from app.ui.overlay.text_overlay_item import TextOverlayItem
from app.ui_v2.edited_frame import FrameView, ResizableFrameView


def on_screen(view):
    """What is really on the screen: view.grab() would paint everything again and hide the trail."""
    picture = view.screen().grabWindow(view.winId()).toImage().convertToFormat(QImage.Format.Format_RGB32)
    pointer = picture.constBits()
    pointer.setsize(picture.sizeInBytes())
    return np.frombuffer(pointer, np.uint8).reshape(picture.height(), picture.width(), 4)[..., :3].astype(int)


@pytest.mark.parametrize("size", [(1280, 720), (640, 360), (426, 240), (320, 180)])
@pytest.mark.parametrize("make", [FrameView, ResizableFrameView])
def test_a_dragged_text_leaves_no_trail(app, make, size):
    scene = QGraphicsScene(0, 0, *size)
    view = make(scene)
    view.setStyleSheet("background: black; border: none;")
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
    video = QGraphicsVideoItem()
    video.setSize(QSizeF(*size))
    scene.addItem(video)
    picture = QImage(*size, QImage.Format.Format_RGB32)
    picture.fill(QColor("white"))
    text = TextOverlayItem("Text", size[1] // 15)
    text.setPos(size[0] / 20, size[1] / 12)
    scene.addItem(text)
    view.resize(1457, 823)  # not a whole number of screen pixels per pixel of the video
    view.show()
    view.fitInView(scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
    video.videoSink().setVideoFrame(QVideoFrame(picture))
    QTest.qWait(100)
    assert on_screen(view)[400, 700].min() > 240  # the picture is there

    port, start = view.viewport(), view.mapFromScene(text.sceneBoundingRect().center())
    QTest.mousePress(port, Qt.MouseButton.LeftButton, pos=start)
    for step in range(1, 40):
        QTest.mouseMove(port, start + QPoint(step * 17, step * 11))
        QTest.qWait(5)
    QTest.mouseRelease(port, Qt.MouseButton.LeftButton, pos=start + QPoint(39 * 17, 39 * 11))
    assert text.pos().x() > size[0] / 3
    QTest.qWait(50)
    dragged = on_screen(view)
    port.update()
    QTest.qWait(50)
    clean = on_screen(view)
    view.close()
    assert (abs(dragged - clean).max(axis=2) > 30).sum() == 0
