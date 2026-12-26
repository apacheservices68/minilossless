# Author: Banh Vinh (@apacheservices68)
"""
12262026 A sample of the face blur on the Watermark & AI page: one region the user can drag over a face, with the chosen
shape, style, strength and part. No face is looked for and nothing of it is exported; the export finds the faces itself.
"""
import cv2
import numpy as np
from PyQt6.QtCore import QObject, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsItem

from app.ai import processors
from app.core.i18n import _

INTERVAL_MS = 100  # a sample need not follow every frame of the video
EFFECTS = {"Pixel": processors.apply_pixelate, "Box": processors.apply_box_blur, "Gaussian": processors.apply_gaussian_blur}


class BlurSampleItem(QGraphicsItem):
    def __init__(self):
        super().__init__()
        self.rect, self.part, self.shape_name, self.image = QRectF(0, 0, 100, 100), 1.0, "Square", None
        self.on_moved = None
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setZValue(1)  # over the video, under the texts and pictures
        self.setToolTip(_("Sample of the face blur. Drag it over a face to see how it looks. The export finds the faces by itself."))
        self.hide()

    def boundingRect(self) -> QRectF:
        return self.rect.adjusted(-2, -2, 2, 2)

    # 12262026 Not ItemIsMovable: with it, Qt moves the selected text or picture along with the sample
    def mousePressEvent(self, event):
        event.setAccepted(event.button() == Qt.MouseButton.LeftButton)

    def mouseMoveEvent(self, event):
        self.setPos(self.pos() + event.scenePos() - event.lastScenePos())

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged and self.on_moved is not None:
            self.on_moved()
        return super().itemChange(change, value)

    def blurred(self) -> QRectF:
        """The upper part of the face that is covered."""
        return QRectF(0, 0, self.rect.width(), self.rect.height() * self.part)

    def paint(self, painter, _option, _widget=None):
        area = self.blurred()
        if self.image is not None:
            painter.save()
            if self.shape_name == "Ellipse":
                path = QPainterPath()
                path.addEllipse(area)
                painter.setClipPath(path)
            painter.drawImage(area, self.image)
            painter.restore()
        pen = QPen(QColor("white"), 1, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.drawRect(self.rect)


class BlurSample(QObject):
    def __init__(self, page):
        super().__init__(page)
        self.page, self.view, self.filters = page, page.player_view, page.ai_filters_widget
        self.item = BlurSampleItem()
        self.view.scene.addItem(self.item)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(INTERVAL_MS)
        self._timer.timeout.connect(self.refresh)
        self.view.video_item.videoSink().videoFrameChanged.connect(self.refresh_later)
        self.filters.state_changed.connect(self.refresh)
        self.filters.txt_face_image_path.textChanged.connect(self.refresh_later)
        self.item.on_moved = self.refresh_later

    def refresh_later(self, *_args):
        if self.item.isVisible() and not self._timer.isActive():
            self._timer.start()

    def refresh(self, *_args):
        state = self.filters.get_state()
        shown = bool(state["face_blur"] and self.page.selected_video_path)
        if shown and not self.item.isVisible():
            self.place()
        self.item.setVisible(shown)
        if not shown or not self.page.isVisible():
            return
        self.item.part = (state["face_blur_pct"] or 100) / 100
        self.item.shape_name = state["face_blur_type"]
        frame = self.view.video_item.videoSink().videoFrame()
        self.draw(frame.toImage() if frame.isValid() else QImage(), state)

    def place(self):
        """In the middle of the picture that is shown, a third of its height."""
        if self.item.scene() is None:  # closing a video empties the scene
            self.view.scene.addItem(self.item)
        seen = self.view.view.sceneRect()
        side = min(seen.width(), seen.height()) / 3
        self.item.prepareGeometryChange()
        self.item.rect = QRectF(0, 0, side * 0.8, side)
        self.item.setPos(seen.center() - self.item.rect.center())

    def draw(self, picture: QImage, state: dict):
        """`picture`: the frame on the screen."""
        self.item.image = None
        whole = self.view.video_item.boundingRect()
        if not picture.isNull() and not whole.isEmpty():
            area = self.item.mapRectToItem(self.view.video_item, self.item.blurred())
            x_scale, y_scale = picture.width() / whole.width(), picture.height() / whole.height()
            box = QRectF((area.x() - whole.x()) * x_scale, (area.y() - whole.y()) * y_scale,
                         area.width() * x_scale, area.height() * y_scale).toRect()
            # copy() gives black where the box is beside the picture
            part = picture.copy(box).convertToFormat(QImage.Format.Format_RGB888)
            if part.width() > 1 and part.height() > 1:
                self.item.image = to_image(self.effect(to_pixels(part), state))
        self.item.update()

    @staticmethod
    def effect(pixels: np.ndarray, state: dict) -> np.ndarray:
        """The same functions as the export; OpenCV order (BGR)."""
        if state["face_blur_type"] == "Image":
            return processors.apply_replace_image(pixels, state["face_blur_image_path"])
        if state["face_blur_style"] == "Blackout":
            return processors.apply_solid_color(pixels)
        return EFFECTS[state["face_blur_style"]](pixels, max(1, int(state["face_blur_strength"])))


def to_pixels(image: QImage) -> np.ndarray:
    pointer = image.constBits()
    pointer.setsize(image.sizeInBytes())
    rows = np.frombuffer(pointer, np.uint8).reshape(image.height(), image.bytesPerLine())
    return cv2.cvtColor(rows[:, :image.width() * 3].reshape(image.height(), image.width(), 3), cv2.COLOR_RGB2BGR)


def to_image(pixels: np.ndarray) -> QImage:
    rgb = cv2.cvtColor(pixels, cv2.COLOR_BGR2RGB)
    return QImage(rgb.tobytes(), rgb.shape[1], rgb.shape[0], rgb.shape[1] * 3, QImage.Format.Format_RGB888).copy()
