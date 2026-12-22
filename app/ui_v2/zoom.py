# Author: Banh Vinh (@apacheservices68)
"""
12222026 Fit / 1:1 of the v2 viewer. In 1:1 one pixel of the video is one pixel of the screen, whatever the scale of the
display is; the picture is dragged (or scrolled with the wheel) when it is larger than the viewer.
"""
from PyQt6.QtCore import QEvent, QPoint, QRect, QSizeF, Qt
from PyQt6.QtGui import QTransform
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import QFrame, QGraphicsScene, QGraphicsView, QWidget

from app.ui.components.crop.ruler_widget import H_THICKNESS, V_THICKNESS
from app.ui.components.crop.video_container import VideoContainer

DRAG = QGraphicsView.DragMode.ScrollHandDrag
WHEEL_STEP = 60  # pixels of the screen per notch, on the Crop page


def show_actual_size(view: QGraphicsView):
    """For a view whose scene is measured in video pixels."""
    entering = view.dragMode() != DRAG
    scale = 1.0 / view.devicePixelRatioF()
    view.setTransform(QTransform.fromScale(scale, scale))
    if entering:
        view.setDragMode(DRAG)
        for set_policy in (view.setHorizontalScrollBarPolicy, view.setVerticalScrollBarPolicy):
            set_policy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        view.centerOn(view.sceneRect().center())


def leave_actual_size(view: QGraphicsView):
    if view.dragMode() == DRAG:
        view.setDragMode(QGraphicsView.DragMode.NoDrag)
        for set_policy in (view.setHorizontalScrollBarPolicy, view.setVerticalScrollBarPolicy):
            set_policy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)


class ActualSizeView(QGraphicsView):
    """What the Cut and Audio pages show in 1:1: their video widget is a native window, which cannot be scrolled."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("QGraphicsView { background: black; border: none; }")
        self.setMinimumHeight(240)
        self.video_item = QGraphicsVideoItem()
        self.video_item.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)  # it has the exact size
        self.scene().addItem(self.video_item)
        self.video_item.videoSink().videoSizeChanged.connect(self.refresh)

    def refresh(self):
        size = self.video_item.videoSink().videoSize()
        if not size.isEmpty():
            if self.video_item.size() != QSizeF(size):
                self.video_item.setSize(QSizeF(size))
                self.setSceneRect(self.video_item.boundingRect())
                self.centerOn(self.sceneRect().center())
            show_actual_size(self)


class VideoContainerV2(VideoContainer):
    """The Crop preview with a 1:1 mode: the wheel (Shift: sideways) or the middle button moves the picture."""

    def __init__(self, *args, parent=None):
        self.actual_size = False
        self.pan = QPoint()  # how far the picture is moved to the left and up
        self._grab = None
        super().__init__(*args, parent=parent)
        self.corner = QWidget(self)  # hides the rulers where they would cross
        self.corner.setGeometry(0, 0, V_THICKNESS, H_THICKNESS)
        self.corner.hide()

    def set_actual_size(self, actual: bool):
        if actual != self.actual_size:
            self.actual_size = actual
            size, area = self._picture_size(), self._area()
            self.pan = QPoint(max(0, size[0] - area.width()) // 2, max(0, size[1] - area.height()) // 2)
        self._update_player_layout()

    def _area(self) -> QRect:
        left, top = V_THICKNESS + self.GAP, H_THICKNESS + self.GAP
        return QRect(left, top, max(1, self.width() - left), max(1, self.height() - top))

    def _picture_size(self) -> tuple:
        ratio = self.devicePixelRatioF()
        return (max(1, round(self.overlay_widget.video_width / ratio)),
                max(1, round(self.overlay_widget.video_height / ratio)))

    def video_rect(self) -> QRect:
        if not self.actual_size or self.overlay_widget.video_width <= 1:
            return super().video_rect()
        area, (width, height) = self._area(), self._picture_size()
        self.pan = QPoint(max(0, min(self.pan.x(), width - area.width())),
                          max(0, min(self.pan.y(), height - area.height())))
        x = area.x() + max(0, area.width() - width) // 2 - self.pan.x()
        y = area.y() + max(0, area.height() - height) // 2 - self.pan.y()
        return QRect(x, y, width, height)

    def _update_player_layout(self):
        super()._update_player_layout()
        if not hasattr(self, "corner"):
            return
        self.corner.setVisible(self.actual_size)
        if self.actual_size:  # the rulers stay at the edges and slide with the picture
            self.h_ruler.move(self.h_ruler.x(), max(0, self.h_ruler.y()))
            self.v_ruler.move(max(0, self.v_ruler.x()), self.v_ruler.y())
            for widget in (self.h_ruler, self.v_ruler, self.corner):
                widget.raise_()

    def move_picture(self, dx: int, dy: int):
        self.pan -= QPoint(round(dx), round(dy))
        self._update_player_layout()

    def wheelEvent(self, event):
        if not self.actual_size:
            super().wheelEvent(event)
            return
        delta = event.angleDelta()
        dx, dy = delta.x() / 120 * WHEEL_STEP, delta.y() / 120 * WHEEL_STEP
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier and not dx:
            dx, dy = dy, 0
        self.move_picture(dx, dy)
        event.accept()

    def mousePressEvent(self, event):
        if self.actual_size and event.button() == Qt.MouseButton.MiddleButton:
            self._grab = event.globalPosition()

    def mouseMoveEvent(self, event):
        if self._grab is not None:
            moved = event.globalPosition() - self._grab
            self._grab = event.globalPosition()
            self.move_picture(moved.x(), moved.y())

    def mouseReleaseEvent(self, _event):
        self._grab = None

    def event(self, event):
        if event.type() == QEvent.Type.DevicePixelRatioChange:  # moved to a screen with another scale
            self._update_player_layout()
        return super().event(event)
