# Author: Banh Vinh (@apacheservices68)
from bisect import bisect_left, bisect_right

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QSizePolicy, QWidget

from app.core.constants import SEGMENT_TIMELINE
from app.core.i18n import _
from app.services.ffmpeg_service import format_seconds_to_time, parse_time_to_seconds


class SegmentTimelineWidget(QWidget):
    """LosslessCut-style timeline: each segment is a numbered colored block.

    Click or drag to seek. Clicking an unselected block selects it and jumps to its start;
    clicking again inside the selected block seeks to that point. Drag block edges to adjust
    Start/End. Mouse wheel zooms, Shift + wheel scrolls.
    """
    segment_clicked = pyqtSignal(int)
    segment_resized = pyqtSignal(int, float, float)  # index, start, end (seconds)
    seek_requested = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.duration_ms = 0
        self.position_ms = 0
        self.zoom = 1.0
        self.view_start_ms = 0.0
        self.segments = []
        self.keyframes = []
        self.selected_index = -1
        # Marks being set (seconds or None), not yet a segment
        self.pending_start = None
        self.pending_end = None
        # Holding a block edge: (index, "start"/"end", x at press, original block)
        self._drag = None
        self._dragged = False
        self._block_press_x = None  # mouse held on a block, not dragged yet
        self.setMouseTracking(True)
        self.setToolTip(_(SEGMENT_TIMELINE.TOOLTIP))
        self.setFixedHeight(SEGMENT_TIMELINE.HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # Clicking the timeline takes focus from tables/inputs, so Up/Down adjust the volume again
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def bind_player(self, player):
        player.durationChanged.connect(self.set_duration)
        player.positionChanged.connect(self.set_position)
        self.seek_requested.connect(player.setPosition)

        def sync(*_args):
            self.set_duration(player.duration())
            self.set_position(player.position())

        # Video closed: the player returns to 0 without emitting durationChanged
        player.sourceChanged.connect(sync)

    def set_duration(self, duration_ms):
        if duration_ms != self.duration_ms:
            self.zoom, self.view_start_ms = 1.0, 0.0
        self.duration_ms = duration_ms
        self.update()

    def set_position(self, position_ms):
        self.position_ms = position_ms
        # When playback leaves the visible range, page the view along (1ms tolerance for rounding)
        if not self.view_start_ms - 1 <= position_ms <= self.view_start_ms + self.view_span_ms() + 1:
            self._set_view_start(position_ms - self.view_span_ms() * SEGMENT_TIMELINE.PAN_STEP)
        self.update()

    def set_segments(self, segments):
        """segments: list of dicts {'start': seconds, 'end': seconds}."""
        self.segments = [(s["start"], s["end"]) for s in segments]
        self._drag = None
        self.selected_index = -1
        self.update()

    def set_selected(self, index):
        self.selected_index = index
        self.update()

    def bind_mark_fields(self, start_edit, end_edit):
        """Show on the timeline the marks typed in the Start/End fields, before the segment is added."""
        def update(*_args):
            marks = []
            for edit in (start_edit, end_edit):
                text = edit.text().strip()
                valid = any(ch.isdigit() for ch in text)
                marks.append(parse_time_to_seconds(text) if valid else None)
            self.set_pending(*marks)

        start_edit.textChanged.connect(update)
        end_edit.textChanged.connect(update)

    def set_keyframes(self, keyframes):
        """keyframes: list of seconds, sorted ascending."""
        self.keyframes = list(keyframes)
        self.update()

    def visible_keyframes(self):
        """Keyframes within the visible range; empty if so dense that the marks would merge."""
        if self.duration_ms <= 0:
            return []
        first = bisect_left(self.keyframes, self.view_start_ms / 1000.0)
        last = bisect_right(self.keyframes, (self.view_start_ms + self.view_span_ms()) / 1000.0)
        if (last - first) * SEGMENT_TIMELINE.KEYFRAME_MIN_SPACING_PX > self.width():
            return []
        return self.keyframes[first:last]

    def set_pending(self, start, end):
        self.pending_start = start
        self.pending_end = end
        self.update()

    def pending_marks(self):
        """(start, end) to draw; None means no mark.

        An end not greater than start is a stale value, so it is dropped. A range identical to an
        existing segment is not drawn again.
        """
        start, end = self.pending_start, self.pending_end
        if start == 0 and end == 0:
            # Default value of both fields when nothing is marked (Audio tab)
            return None, None
        if start is not None and end is not None:
            if end <= start:
                return start, None
            if any(abs(start - s) < 0.001 and abs(end - e) < 0.001 for s, e in self.segments):
                return None, None
        return start, end

    def view_span_ms(self):
        """Length of the video range currently shown on the timeline."""
        return self.duration_ms / self.zoom

    def _set_view_start(self, start_ms):
        self.view_start_ms = max(0.0, min(start_ms, self.duration_ms - self.view_span_ms()))
        self.update()

    def zoom_at(self, factor, x):
        """Zoom by another `factor`, keeping the time under coordinate x fixed."""
        if self.duration_ms <= 0:
            return
        anchor_ms = self.x_to_ms(x)
        max_zoom = max(1.0, self.duration_ms / SEGMENT_TIMELINE.MIN_VIEW_MS)
        self.zoom = max(1.0, min(self.zoom * factor, max_zoom))
        self._set_view_start(anchor_ms - self._ratio(x) * self.view_span_ms())

    def pan_by(self, steps):
        self._set_view_start(self.view_start_ms + steps * SEGMENT_TIMELINE.PAN_STEP * self.view_span_ms())

    def wheelEvent(self, event):
        delta = event.angleDelta()
        sideways = abs(delta.x()) > abs(delta.y())
        notches = (delta.x() if sideways else delta.y()) / 120.0
        if sideways or event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.pan_by(-notches)
        else:
            self.zoom_at(SEGMENT_TIMELINE.ZOOM_STEP ** notches, event.position().x())
        event.accept()

    def _ratio(self, x):
        return max(0.0, min(x / max(1, self.width()), 1.0))

    def ms_to_x(self, ms):
        """Coordinate of time ms; outside [0, width] if outside the visible range."""
        if self.duration_ms <= 0:
            return 0.0
        ms = max(0.0, min(ms, self.duration_ms))
        return (ms - self.view_start_ms) / self.view_span_ms() * self.width()

    def x_to_ms(self, x):
        return int(round(self.view_start_ms + self._ratio(x) * self.view_span_ms()))

    def segment_rect(self, index):
        start, end = self.segments[index]
        left = self.ms_to_x(start * 1000)
        # Very short segments must still be visible
        return QRectF(left, 0, max(2.0, self.ms_to_x(end * 1000) - left), self.height())

    def segment_at(self, x):
        """Index of the segment at coordinate x (later blocks are on top), -1 if it is a gap."""
        if self.duration_ms <= 0:
            return -1
        for index in reversed(range(len(self.segments))):
            rect = self.segment_rect(index)
            if rect.left() <= x <= rect.right():
                return index
        return -1

    def edge_at(self, x):
        """(index, "start"/"end") of the block edge near x, None if there is none.

        The selected segment takes priority when two edges are close together.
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
        """Move the held edge to x; return the new edge position (ms)."""
        index, edge, _x, _segment = self._drag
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
        self._block_press_x = None
        edge = self.edge_at(x)
        if edge:
            self._drag = (*edge, x, self.segments[edge[0]])
            self._dragged = False
            return
        index = self.segment_at(x)
        if index >= 0 and index != self.selected_index:
            self._block_press_x = x
        self._click(x)

    def mouseMoveEvent(self, event):
        x = event.position().x()
        if self._drag:
            if self._dragged or abs(x - self._drag[2]) >= SEGMENT_TIMELINE.DRAG_THRESHOLD_PX:
                self._dragged = True
                self.seek_requested.emit(self.drag_edge_to(x))
        elif event.buttons() & Qt.MouseButton.LeftButton:
            # A few pixels of hand jitter while clicking a block still stays at the block start
            if self._block_press_x is not None:
                if abs(x - self._block_press_x) < SEGMENT_TIMELINE.DRAG_THRESHOLD_PX:
                    return
                self._block_press_x = None
            if self.duration_ms > 0:
                self.seek_requested.emit(self.x_to_ms(x))
        elif self.edge_at(x):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.unsetCursor()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self._drag:
            return
        index, _edge, press_x, original = self._drag
        self._drag = None
        if not self._dragged:
            self._click(press_x)
        elif self.segments[index] != original:
            self.segment_resized.emit(index, *self.segments[index])

    def _click(self, x):
        index = self.segment_at(x)
        target_ms = self.x_to_ms(x)
        if index >= 0:
            # Check before emitting: the tab selects this block inside the signal
            if index != self.selected_index:
                target_ms = int(round(self.segments[index][0] * 1000))
            self.segment_clicked.emit(index)
        self.seek_requested.emit(target_ms)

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
        self._paint_keyframes(painter)

        cursor_x = self.ms_to_x(self.position_ms)
        if 0 <= cursor_x <= self.width():
            cursor_x = int(min(cursor_x, self.width() - 1.0))
            painter.setPen(QPen(QColor(SEGMENT_TIMELINE.CURSOR), 2))
            painter.drawLine(cursor_x, 0, cursor_x, self.height())
        self._paint_time(painter)
        if self.zoom > 1.0:
            self._paint_zoom(painter)

    def _paint_segment(self, painter, index):
        rect = self.segment_rect(index)
        color = QColor(SEGMENT_TIMELINE.COLORS[index % len(SEGMENT_TIMELINE.COLORS)])
        selected = index == self.selected_index
        painter.fillRect(rect, color.lighter(135) if selected else color)
        if selected:
            painter.setPen(QPen(QColor(SEGMENT_TIMELINE.CURSOR), 2))
            painter.drawRect(rect.adjusted(1, 1, -1, -1))
        painter.setPen(QColor(SEGMENT_TIMELINE.TEXT))
        # The number stays visible when the block start is scrolled out of view
        painter.drawText(
            rect.intersected(QRectF(self.rect())).adjusted(3, 1, 0, 0),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, str(index + 1)
        )

    def _paint_pending(self, painter):
        start, end = self.pending_marks()
        color = QColor(SEGMENT_TIMELINE.PENDING)
        # Only a start mark: fill up to the playback position to preview the range to be cut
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

    def _paint_keyframes(self, painter):
        bottom = self.height() - SEGMENT_TIMELINE.OVERVIEW_HEIGHT - 1
        painter.setPen(QPen(QColor(SEGMENT_TIMELINE.KEYFRAME), 1))
        for seconds in self.visible_keyframes():
            x = int(min(self.ms_to_x(seconds * 1000), self.width() - 1.0))
            painter.drawLine(x, bottom - SEGMENT_TIMELINE.KEYFRAME_HEIGHT, x, bottom)

    def _paint_zoom(self, painter):
        painter.setPen(QColor(SEGMENT_TIMELINE.TEXT))
        painter.drawText(
            QRectF(self.rect()).adjusted(0, 1, -4, 0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop, f"{self.zoom:.1f}x"
        )
        height = SEGMENT_TIMELINE.OVERVIEW_HEIGHT
        track = QRectF(0, self.height() - height, self.width(), height)
        painter.fillRect(track, QColor(SEGMENT_TIMELINE.GAP_LINE))
        scale = self.width() / self.duration_ms
        window = QRectF(self.view_start_ms * scale, track.top(),
                        max(3.0, self.view_span_ms() * scale), height)
        painter.fillRect(window, QColor(SEGMENT_TIMELINE.CURSOR))

    def _paint_time(self, painter):
        text = format_seconds_to_time(self.position_ms / 1000.0)
        box = QRectF(painter.fontMetrics().boundingRect(text)).adjusted(-6, -2, 6, 2)
        box.moveCenter(QRectF(self.rect()).center())
        painter.fillRect(box, QColor(0, 0, 0, 170))
        painter.setPen(QColor(SEGMENT_TIMELINE.TEXT))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
