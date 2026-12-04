"""Dựng ảnh overlay chữ cho export bằng chính hàm vẽ của preview (WYSIWYG)."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPainter


def render_text_overlay_image(text_items, video_item, width: int, height: int) -> QImage:
    """Vẽ các DraggableTextItem lên ảnh trong suốt có kích thước bằng frame video.

    Dùng cùng font, đường chữ, viền và transform với preview nên vị trí khớp từng pixel.
    Phải gọi trên UI thread (đọc trực tiếp các item của QGraphicsScene).
    """
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)

    video_rect = video_item.boundingRect()
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    # Toạ độ video trong scene -> pixel của frame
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
