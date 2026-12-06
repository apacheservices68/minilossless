# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsItem, QGraphicsTextItem

from app.ui.overlay.layer_painting import paint_as_layer
from app.ui.overlay.overlay_item import OverlayItem

DEFAULT_TEXT_COLOR = "#ffffff"
DEFAULT_BORDER_COLOR = "#000000"
# 12062026 Border width as a percentage of the font size, so it keeps its look at any size
DEFAULT_BORDER_PERCENT = 12
MAX_BORDER_PERCENT = 40


class TextOverlayItem(OverlayItem, QGraphicsTextItem):
    """Draggable text with an outline, drawn the same way in the preview and in the export."""

    kind = "text"
    has_text_style = True

    def __init__(self, text="Text", font_size=32, angle=0.0, opacity=1.0, font_family="DejaVu Sans",
                 color=DEFAULT_TEXT_COLOR, border_color=DEFAULT_BORDER_COLOR, border=DEFAULT_BORDER_PERCENT):
        super().__init__(text)
        self.font_size = font_size
        self.angle = angle
        self.opacity_val = opacity
        self.font_family = font_family
        self.color_fill = QColor(color)
        self.color_stroke = QColor(border_color)
        self.border_percent = border

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable |
            QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )

        self.update_style()

    @classmethod
    def from_state(cls, state: dict, font_family: str) -> "TextOverlayItem":
        item = cls(
            text=state.get("text", "Text"),
            font_size=state.get("font_size", 32),
            angle=state.get("angle", 0.0),
            opacity=state.get("opacity", 1.0),
            font_family=font_family,
            color=state.get("color", DEFAULT_TEXT_COLOR),
            border_color=state.get("border_color", DEFAULT_BORDER_COLOR),
            border=state.get("border", DEFAULT_BORDER_PERCENT),
        )
        item.setPos(state.get("pos_x", 50.0), state.get("pos_y", 50.0))
        return item

    def to_state(self) -> dict:
        pos = self.pos()
        return {
            'text': self.toPlainText(),
            'font_size': self.font_size,
            'angle': self.angle,
            'opacity': self.opacity_val,
            'color': self.color_fill.name(),
            'border_color': self.color_stroke.name(),
            'border': self.border_percent,
            'pos_x': float(pos.x()),
            'pos_y': float(pos.y()),
        }

    def list_label(self) -> str:
        return self.toPlainText()

    def editor_properties(self) -> dict:
        return {
            'text': self.toPlainText(),
            'font_size': self.font_size,
            'angle': self.angle,
            'opacity': self.opacity_val,
            'color': self.color_fill.name(),
            'border_color': self.color_stroke.name(),
            'border': self.border_percent,
        }

    def apply_properties(self, properties: dict) -> None:
        self.update_style(**properties)

    def update_style(self, text=None, font_size=None, angle=None, opacity=None,
                     color=None, border_color=None, border=None):
        if text is not None:
            self.setPlainText(text)
        if font_size is not None:
            self.font_size = font_size
        if angle is not None:
            self.angle = angle
        if opacity is not None:
            self.opacity_val = opacity
        if color is not None:
            self.color_fill = QColor(color)
        if border_color is not None:
            self.color_stroke = QColor(border_color)
        if border is not None:
            self.border_percent = border
        # Opacity is applied only once at item level (including newly created / project-loaded items)
        self.setOpacity(self.opacity_val)

        font = QFont(self.font_family, self.font_size, QFont.Weight.Bold)
        self.setFont(font)
        self.setDefaultTextColor(self.color_fill)

        rect = self.boundingRect()
        self.setTransformOriginPoint(rect.width() / 2, rect.height() / 2)
        self.setRotation(self.angle)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self.isSelected():
            pen = QPen(QColor("cyan"), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self.boundingRect())

        self.paint_overlay(painter)

    def paint_overlay(self, painter):
        """Draw only the text (without the selection frame); export reuses this method."""
        path = QPainterPath()
        font = self.font()
        path.addText(0, font.pointSize(), font, self.toPlainText())

        stroke_w = self.border_width()
        # 12062026 Painted as one layer so a low opacity does not show the outline through the fill
        area = path.boundingRect().adjusted(-stroke_w, -stroke_w, stroke_w, stroke_w)
        paint_as_layer(painter, area, lambda target: self._draw_outlined_path(target, path, stroke_w))

    def border_width(self) -> float:
        """Width of the outline in pixels; 0 means no outline."""
        return self.font_size * self.border_percent / 100.0

    def _draw_outlined_path(self, painter, path, stroke_w):
        if stroke_w > 0:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(self.color_stroke, stroke_w, Qt.PenStyle.SolidLine))
            painter.drawPath(path)
        painter.fillPath(path, QBrush(self.color_fill))

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.notify_changed()
