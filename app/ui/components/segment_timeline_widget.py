from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QSizePolicy, QWidget

from app.core.constants import SEGMENT_TIMELINE
from app.services.ffmpeg_service import format_seconds_to_time


class SegmentTimelineWidget(QWidget):
    """Timeline kiểu LosslessCut: mỗi segment là một khối màu có đánh số.

    Bấm hoặc kéo để seek; bấm vào khối thì chọn segment đó; kéo mép khối để
    chỉnh Start/End.
    """
    segment_clicked = pyqtSignal(int)
    segment_resized = pyqtSignal(int, float, float)  # index, start, end (giây)
    seek_requested = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.duration_ms = 0
        self.position_ms = 0
        self.segments = []
        self.selected_index = -1
        # Mốc đang đánh dấu (giây hoặc None), chưa thành segment
        self.pending_start = None
        self.pending_end = None
        # Đang giữ một mép khối: (index, "start"/"end", x lúc bấm, khối ban đầu)
        self._drag = None
        self._dragged = False
        self.setMouseTracking(True)
        self.setFixedHeight(SEGMENT_TIMELINE.HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # Bấm vào timeline thì lấy focus khỏi bảng/ô nhập, phím Up/Down lại chỉnh âm lượng
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def bind_player(self, player):
        player.durationChanged.connect(self.set_duration)
        player.positionChanged.connect(self.set_position)
        self.seek_requested.connect(player.setPosition)

    def set_duration(self, duration_ms):
        self.duration_ms = duration_ms
        self.update()

    def set_position(self, position_ms):
        self.position_ms = position_ms
        self.update()

    def set_segments(self, segments):
        """segments: list dict {'start': giây, 'end': giây}."""
        self.segments = [(s["start"], s["end"]) for s in segments]
        self._drag = None
        self.selected_index = -1
        self.update()

    def set_selected(self, index):
        self.selected_index = index
        self.update()

    def set_pending(self, start, end):
        self.pending_start = start
        self.pending_end = end
        self.update()

    def pending_marks(self):
        """(start, end) cần vẽ; None là không có mốc.

        End không lớn hơn start là giá trị cũ còn sót lại nên bỏ. Khoảng trùng với
        segment đã có thì không vẽ lại.
        """
        start, end = self.pending_start, self.pending_end
        if start is not None and end is not None:
            if end <= start:
                return start, None
            if any(abs(start - s) < 0.001 and abs(end - e) < 0.001 for s, e in self.segments):
                return None, None
        return start, end

    def ms_to_x(self, ms):
        if self.duration_ms <= 0:
            return 0.0
        return max(0.0, min(ms / self.duration_ms, 1.0)) * self.width()

    def x_to_ms(self, x):
        ratio = max(0.0, min(x / max(1, self.width()), 1.0))
        return int(round(ratio * self.duration_ms))

    def segment_rect(self, index):
        start, end = self.segments[index]
        left = self.ms_to_x(start * 1000)
        # Segment rất ngắn vẫn phải thấy được
        return QRectF(left, 0, max(2.0, self.ms_to_x(end * 1000) - left), self.height())

    def segment_at(self, x):
        """Index của segment tại toạ độ x (khối vẽ sau nằm trên), -1 nếu là khoảng trống."""
        if self.duration_ms <= 0:
            return -1
        for index in reversed(range(len(self.segments))):
            rect = self.segment_rect(index)
            if rect.left() <= x <= rect.right():
                return index
        return -1

    def edge_at(self, x):
        """(index, "start"/"end") của mép khối gần x, None nếu không có.

        Segment đang chọn được ưu tiên khi hai mép sát nhau.
        """
        if self.duration_ms <= 0:
            return None
        found = []
        for index, segment in enumerate(self.segments):
            for edge, seconds in zip(("start", "end"), segment):
                distance = abs(self.ms_to_x(seconds * 1000) - x)
                if distance <= SEGMENT_TIMELINE.EDGE_GRIP_PX:
                    found.append((index != self.selected_index, distance, index, edge))
        if not found:
            return None
        return min(found)[2:]

    def drag_edge_to(self, x):
        """Dời mép đang giữ tới x; trả về vị trí mới của mép (ms)."""
        index, edge, _, _ = self._drag
        start, end = self.segments[index]
        seconds = self.x_to_ms(x) / 1000.0
        min_length = SEGMENT_TIMELINE.MIN_SEGMENT_SEC
        if edge == "start":
            start = seconds = round(max(0.0, min(seconds, end - min_length)), 3)
        else:
            limit = self.duration_ms / 1000.0
            end = seconds = round(min(limit, max(seconds, start + min_length)), 3)
        self.segments[index] = (start, end)
        self.update()
        return int(round(seconds * 1000))

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.duration_ms <= 0:
            return
        x = event.position().x()
        edge = self.edge_at(x)
        if edge:
            self._drag = (*edge, x, self.segments[edge[0]])
            self._dragged = False
            return
        self._click(x)

    def mouseMoveEvent(self, event):
        x = event.position().x()
        if self._drag:
            if self._dragged or abs(x - self._drag[2]) >= SEGMENT_TIMELINE.DRAG_THRESHOLD_PX:
                self._dragged = True
                self.seek_requested.emit(self.drag_edge_to(x))
        elif event.buttons() & Qt.MouseButton.LeftButton:
            if self.duration_ms > 0:
                self.seek_requested.emit(self.x_to_ms(x))
        elif self.edge_at(x):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.unsetCursor()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self._drag:
            return
        index, _, press_x, original = self._drag
        self._drag = None
        if not self._dragged:
            self._click(press_x)
        elif self.segments[index] != original:
            self.segment_resized.emit(index, *self.segments[index])

    def _click(self, x):
        index = self.segment_at(x)
        if index >= 0:
            self.segment_clicked.emit(index)
        self.seek_requested.emit(self.x_to_ms(x))

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(SEGMENT_TIMELINE.BACKGROUND))
        middle = self.height() // 2
        painter.setPen(QPen(QColor(SEGMENT_TIMELINE.GAP_LINE), 1, Qt.PenStyle.DashLine))
        painter.drawLine(0, middle, self.width(), middle)
        if self.duration_ms <= 0:
            return

        for index in range(len(self.segments)):
            self._paint_segment(painter, index)
        self._paint_pending(painter)

        cursor_x = min(self.ms_to_x(self.position_ms), self.width() - 1.0)
        painter.setPen(QPen(QColor(SEGMENT_TIMELINE.CURSOR), 2))
        painter.drawLine(int(cursor_x), 0, int(cursor_x), self.height())
        self._paint_time(painter)

    def _paint_segment(self, painter, index):
        rect = self.segment_rect(index)
        color = QColor(SEGMENT_TIMELINE.COLORS[index % len(SEGMENT_TIMELINE.COLORS)])
        selected = index == self.selected_index
        painter.fillRect(rect, color.lighter(135) if selected else color)
        if selected:
            painter.setPen(QPen(QColor(SEGMENT_TIMELINE.CURSOR), 2))
            painter.drawRect(rect.adjusted(1, 1, -1, -1))
        painter.setPen(QColor(SEGMENT_TIMELINE.TEXT))
        painter.drawText(
            rect.adjusted(3, 1, 0, 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, str(index + 1)
        )

    def _paint_pending(self, painter):
        start, end = self.pending_marks()
        color = QColor(SEGMENT_TIMELINE.PENDING)
        # Chỉ có start: tô đến vị trí đang phát để thấy trước đoạn sẽ cắt
        fill_end = end
        if end is None and start is not None and self.position_ms > start * 1000:
            fill_end = self.position_ms / 1000.0
        if start is not None and fill_end is not None:
            left = self.ms_to_x(start * 1000)
            rect = QRectF(left, 1, self.ms_to_x(fill_end * 1000) - left, self.height() - 2)
            fill = QColor(color)
            fill.setAlpha(SEGMENT_TIMELINE.PENDING_ALPHA)
            painter.fillRect(rect, fill)
            painter.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
            painter.drawRect(rect)
        painter.setPen(QPen(color, 2))
        for mark in (start, end):
            if mark is not None:
                x = int(self.ms_to_x(mark * 1000))
                painter.drawLine(x, 0, x, self.height())

    def _paint_time(self, painter):
        text = format_seconds_to_time(self.position_ms / 1000.0)
        box = QRectF(painter.fontMetrics().boundingRect(text)).adjusted(-6, -2, 6, 2)
        box.moveCenter(QRectF(self.rect()).center())
        painter.fillRect(box, QColor(0, 0, 0, 170))
        painter.setPen(QColor(SEGMENT_TIMELINE.TEXT))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
