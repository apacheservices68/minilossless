# Author: Banh Vinh (@apacheservices68)
"""12222026 The segment timeline of v2: the v1 widget, taller, with the waveform of the sound behind its marks."""
import numpy as np
from PyQt6.QtCore import QLineF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap

from app.services.waveform_service import PEAKS_PER_SECOND
from app.ui.components.segment_timeline_widget import SegmentTimelineWidget

HEIGHT = 60
WAVE_COLOR = QColor(168, 206, 255, 150)  # see-through: the colour of a segment stays visible under it


def column_peaks(peaks: np.ndarray, start_s: float, span_s: float, columns: int) -> np.ndarray:
    """The loudest peak under each of `columns` pixels that show span_s seconds from start_s; 0 where there is no sound."""
    result = np.zeros(max(0, columns), dtype=np.float32)
    if not len(peaks) or columns <= 0 or span_s <= 0:
        return result
    edges = ((start_s + np.arange(columns) * span_s / columns) * PEAKS_PER_SECOND).astype(int)
    inside = int(np.searchsorted(edges, len(peaks)))
    if inside:
        end = min(len(peaks), int((start_s + span_s) * PEAKS_PER_SECOND) + 1)
        result[:inside] = np.maximum.reduceat(peaks[:max(end, edges[inside - 1] + 1)], edges[:inside])
    return result


class WaveformTimeline(SegmentTimelineWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(HEIGHT)
        self.peaks = np.zeros(0, dtype=np.float32)
        self._picture = None  # drawn once per view: the playhead repaints the widget many times a second
        self._picture_key = None

    def set_waveform(self, peaks):
        self.peaks = np.asarray(peaks, dtype=np.float32)
        self._picture_key = None
        self.update()

    def _waveform_picture(self) -> QPixmap:
        ratio = self.devicePixelRatioF()
        key = (self.width(), self.height(), ratio, self.view_start_ms, self.zoom, self.duration_ms)
        if key != self._picture_key:
            columns = round(self.width() * ratio)
            picture = QPixmap(columns, round(self.height() * ratio))
            picture.fill(Qt.GlobalColor.transparent)
            heights = column_peaks(self.peaks, self.view_start_ms / 1000, self.view_span_ms() / 1000, columns)
            heights = heights / max(0.05, float(self.peaks.max())) * (picture.height() / 2 - 3 * ratio)
            middle = picture.height() / 2
            painter = QPainter(picture)
            painter.setPen(QPen(WAVE_COLOR, 1))
            painter.drawLines([QLineF(x + 0.5, middle - h, x + 0.5, middle + h)
                               for x, h in enumerate(heights.tolist()) if h >= 0.5])
            painter.end()
            picture.setDevicePixelRatio(ratio)
            self._picture, self._picture_key = picture, key
        return self._picture

    def _paint_pending(self, painter):
        """v1 calls this after the segments and before the keyframes and the playhead: the place of the waveform."""
        if len(self.peaks) and self.duration_ms > 0:
            painter.drawPixmap(0, 0, self._waveform_picture())
        super()._paint_pending(painter)
