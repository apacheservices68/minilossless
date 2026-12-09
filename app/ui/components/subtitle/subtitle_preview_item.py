# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsItem

from app.services import subtitle_service


class SubtitlePreviewItem(QGraphicsItem):
    """
    12062026 The subtitle as it will be burned, drawn on the video scene (scene units = video pixels).
    Drag it to place the text; `on_moved(x, y)` gets the new centre as a fraction of the frame.
    """

    def __init__(self, on_moved):
        super().__init__()
        self._on_moved = on_moved
        self._path = QPainterPath()
        self._rect = QRectF()
        self._fill = QColor("#ffffff")
        self._outline = QColor("#000000")
        self._outline_px = 0.0
        self._bg_rects = []  # 12092026 One box per text row, like the burned video
        self._bg_color = QColor(0, 0, 0, 0)
        self._scene_size = (0.0, 0.0)
        self._center = subtitle_service.DEFAULT_POS
        self._placing = False
        self._ghost = False
        self.setZValue(10)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)

    def boundingRect(self) -> QRectF:
        return self._rect

    def center_fraction(self) -> tuple:
        return self._center

    def set_content(self, text, style, scene_width, scene_height, ghost=False):
        """Rebuild the shape. `ghost` draws a sample text (no line is active) a little transparent."""
        self.prepareGeometryChange()
        self._ghost = ghost
        self._scene_size = (float(scene_width), float(scene_height))
        self._center = (style.pos_x, style.pos_y)
        font_px = subtitle_service.font_size_px(style, int(scene_height))
        font = QFont(style.font_family)
        font.setPixelSize(font_px)
        font.setBold(style.bold)
        metrics = QFontMetricsF(font)
        # 12092026 Break the text to fit the frame, like the burned subtitle
        max_width = scene_width * (1 - 2 * subtitle_service.WRAP_MARGIN_PERCENT / 100.0)
        rows = subtitle_service.wrap_rows(text, metrics.horizontalAdvance, max_width) or [""]
        widest = max(metrics.horizontalAdvance(row) for row in rows)
        path = QPainterPath()
        boxed = subtitle_service.has_background(style)
        bg_pad = subtitle_service.bg_padding_px(style, int(scene_height)) if boxed else 0.0
        self._bg_rects = []
        for index, row in enumerate(rows):
            x = (widest - metrics.horizontalAdvance(row)) / 2
            path.addText(x, index * metrics.height() + metrics.ascent(), font, row)
            if boxed:
                self._bg_rects.append(QRectF(x - bg_pad, index * metrics.height() - bg_pad,
                                             metrics.horizontalAdvance(row) + 2 * bg_pad, metrics.height() + 2 * bg_pad))
        self._path = path
        self._bg_color = QColor(style.bg_color)
        self._bg_color.setAlphaF(min(1.0, max(0.0, style.bg_opacity / 100.0)))
        self._outline_px = max(0.0, style.outline_width) / 100.0 * font_px
        self._fill = QColor(style.color)
        self._outline = QColor(style.outline_color)
        pad = max(self._outline_px, bg_pad)
        self._rect = QRectF(-pad, -pad, widest + 2 * pad, metrics.height() * len(rows) + 2 * pad)
        self._place()
        self.update()

    def _place(self):
        width, height = self._scene_size
        self._placing = True
        self.setPos(self._center[0] * width - self._rect.center().x(),
                    self._center[1] * height - self._rect.center().y())
        self._placing = False

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and not self._placing:
            # 12062026 Keep the centre of the text inside the frame
            width, height = self._scene_size
            centre_x = min(width, max(0.0, value.x() + self._rect.center().x()))
            centre_y = min(height, max(0.0, value.y() + self._rect.center().y()))
            return QPointF(centre_x - self._rect.center().x(), centre_y - self._rect.center().y())
        return super().itemChange(change, value)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        width, height = self._scene_size
        if width <= 0 or height <= 0:
            return
        centre = self.pos() + self._rect.center()
        self._center = (min(1.0, max(0.0, centre.x() / width)), min(1.0, max(0.0, centre.y() / height)))
        self._on_moved(*self._center)

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._ghost:
            painter.setOpacity(0.6)
            painter.setPen(QPen(QColor("#00aaff"), 0, Qt.PenStyle.DashLine))
            painter.drawRect(self._rect)
        for rect in self._bg_rects:
            painter.fillRect(rect, self._bg_color)
        if self._outline_px > 0:
            pen = QPen(self._outline, self._outline_px * 2)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.strokePath(self._path, pen)
        painter.fillPath(self._path, self._fill)
