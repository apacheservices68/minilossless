from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import QRect, Qt, pyqtSignal


class VideoContainer(QWidget):
    """Vùng preview: thước ngang/dọc + video + overlay crop, co giãn theo cửa sổ.

    Video chiếm khung lớn nhất đúng tỷ lệ vừa với vùng trống. Overlay và thước luôn
    trùng khít với khung video, nên toạ độ crop quy đổi được trực tiếp.
    """
    video_resized = pyqtSignal()

    RULER_SIZE = 30
    DEFAULT_ASPECT = 16 / 9.0

    def __init__(self, video_widget, overlay_widget, h_ruler, v_ruler, parent=None):
        super().__init__(parent)
        self.video_widget = video_widget
        self.overlay_widget = overlay_widget
        self.h_ruler = h_ruler
        self.v_ruler = v_ruler
        self.aspect_ratio = self.DEFAULT_ASPECT

        for child in (video_widget, overlay_widget, h_ruler, v_ruler):
            child.setParent(self)

        # Bật cờ nền trong suốt bắt buộc của PyQt6 để vẽ đè lên video
        overlay_widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        overlay_widget.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        overlay_widget.raise_()

        self.setMinimumSize(320, 240)

    def set_aspect_ratio(self, ratio):
        self.aspect_ratio = ratio if ratio > 0 else 1.0
        self._update_player_layout()

    def video_rect(self) -> QRect:
        """Khung video trong container, căn giữa phần còn lại sau khi trừ thước."""
        avail_w = max(1, self.width() - self.RULER_SIZE)
        avail_h = max(1, self.height() - self.RULER_SIZE)

        w = avail_w
        h = round(w / self.aspect_ratio)
        if h > avail_h:
            h = avail_h
            w = round(h * self.aspect_ratio)
        w, h = max(1, w), max(1, h)

        x = self.RULER_SIZE + (avail_w - w) // 2
        y = self.RULER_SIZE + (avail_h - h) // 2
        return QRect(x, y, w, h)

    def _update_player_layout(self):
        rect = self.video_rect()
        self.video_widget.setGeometry(rect)
        self.overlay_widget.setGeometry(rect)
        self.h_ruler.setGeometry(rect.x(), rect.y() - self.RULER_SIZE, rect.width(), self.RULER_SIZE)
        self.v_ruler.setGeometry(rect.x() - self.RULER_SIZE, rect.y(), self.RULER_SIZE, rect.height())
        self.overlay_widget.raise_()  # Ép overlay luôn nằm trên cùng Z-order
        self.overlay_widget.update()
        self.video_resized.emit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_player_layout()

    def reset_ui(self):
        """Đưa tỷ lệ về mặc định và xoá khung crop"""
        self.overlay_widget.set_video_resolution(0, 0)
        self.overlay_widget.set_crop_rect(QRect(0, 0, 0, 0))
        self.set_aspect_ratio(self.DEFAULT_ASPECT)
