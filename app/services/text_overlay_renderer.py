# Author: Banh Vinh (@apacheservices68)
"""Render the text overlay image for export with the same drawing function as the preview (WYSIWYG)."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter


def render_text_overlay_image(text_items, video_item, width: int, height: int) -> QImage:
    """Draw the DraggableTextItems onto a transparent image the size of the video frame.

    Uses the same font, text path, outline and transform as the preview, so positions match to the pixel.
    Must be called on the UI thread (reads the QGraphicsScene items directly).
    """
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    video_rect = video_item.boundingRect()
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    # Video coordinates in the scene -> frame pixels
    painter.scale(width / max(1.0, video_rect.width()), height / max(1.0, video_rect.height()))
    painter.translate(-video_rect.topLeft())

    for item in sorted(text_items, key=lambda i: i.zValue()):
        painter.save()
        transform, _ = item.itemTransform(video_item)
        painter.setTransform(transform, True)
        painter.setOpacity(item.opacity())
        item.paint_text(painter)
        painter.restore()

    painter.end()
    return image
