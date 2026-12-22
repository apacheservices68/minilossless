# Author: Banh Vinh (@apacheservices68)
"""12222026 The arithmetic of the crop box: fixed ratios, alignment, moving and resizing. Boxes are in video pixels."""
from PyQt6.QtCore import QPoint, QRect

MIN_SIDE = 16
RATIOS = {"free": None, "9:16": 9 / 16, "1:1": 1.0, "4:5": 4 / 5, "16:9": 16 / 9}
# Which sides a handle moves: -1 left / top, 1 right / bottom, 0 none
HANDLES = {(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)}


def even(value: float) -> int:
    """Nearest even number: H.264 and H.265 need even sides."""
    return int(round(value / 2)) * 2


def clamp(value, low, high):
    return max(low, min(value, high))


def largest(ratio, width: int, height: int) -> tuple:
    """The largest size of that ratio inside the picture (the whole picture when the ratio is free)."""
    if ratio is None:
        return width, height
    if width / height > ratio:
        return min(width, even(height * ratio)), height
    return width, min(height, even(width / ratio))


def around(center: QPoint, size: tuple, width: int, height: int) -> QRect:
    """A box of that size, as near to `center` as the picture allows."""
    w, h = size
    return QRect(clamp(center.x() - w // 2, 0, width - w), clamp(center.y() - h // 2, 0, height - h), w, h)


def middle(box: QRect) -> QPoint:
    return QPoint(box.x() + box.width() // 2, box.y() + box.height() // 2)


def with_ratio(box: QRect, ratio, width: int, height: int) -> QRect:
    """The largest box of that ratio, around the place the box is at now."""
    return box if ratio is None else around(middle(box), largest(ratio, width, height), width, height)


def align(box: QRect, where: str, width: int, height: int) -> QRect:
    x, y = {"left": (0, box.y()), "right": (width - box.width(), box.y()),
            "top": (box.x(), 0), "bottom": (box.x(), height - box.height()),
            "center": ((width - box.width()) // 2, (height - box.height()) // 2)}[where]
    return QRect(x, y, box.width(), box.height())


def moved(box: QRect, dx: int, dy: int, width: int, height: int) -> QRect:
    return QRect(clamp(box.x() + dx, 0, width - box.width()), clamp(box.y() + dy, 0, height - box.height()),
                 box.width(), box.height())


def with_size(box: QRect, ratio, width: int, height: int, w: int = None, h: int = None) -> QRect:
    """The box after a new width or height was typed: same top-left corner, moved only if it would stick out."""
    w, h = (box.width() if w is None else w), (box.height() if h is None else h)
    if ratio is not None:
        w = h * ratio if w == box.width() and h != box.height() else w
        limit = largest(ratio, width, height)
        w = min(even(w), limit[0])
        h = limit[1] if w == limit[0] else min(even(w / ratio), height)
    w, h = clamp(w, 0, width), clamp(h, 0, height)
    return QRect(clamp(box.x(), 0, width - w), clamp(box.y(), 0, height - h), w, h)


def resized(box: QRect, handle: tuple, point: QPoint, ratio, width: int, height: int) -> QRect:
    """The box with a corner or a side pulled to `point`; the opposite one stays. A fixed ratio is kept."""
    sx, sy = handle
    left, top = box.x(), box.y()
    right, bottom = left + box.width(), top + box.height()
    px, py = clamp(point.x(), 0, width), clamp(point.y(), 0, height)
    # The fixed point and the room from it to the edge of the picture
    ax, ay = (right if sx < 0 else left), (bottom if sy < 0 else top)
    room_w = ax if sx < 0 else width - ax
    room_h = ay if sy < 0 else height - ay
    w = clamp((ax - px) if sx < 0 else (px - ax), min(MIN_SIDE, room_w), room_w) if sx else box.width()
    h = clamp((ay - py) if sy < 0 else (py - ay), min(MIN_SIDE, room_h), room_h) if sy else box.height()
    if ratio is None:
        return QRect(ax - w if sx < 0 else ax, ay - h if sy < 0 else ay, w, h)
    if not sx:
        w = h * ratio
    elif not sy or w / ratio > h:
        h = w / ratio
    else:
        w = h * ratio
    # A side handle grows the other direction around the middle, so there the whole picture is the limit
    limit_w, limit_h = (room_w if sx else width), (room_h if sy else height)
    shrink = min(1.0, limit_w / w, limit_h / h)
    w, h = min(even(w * shrink), limit_w), min(even(h * shrink), limit_h)
    x = (ax - w if sx < 0 else ax) if sx else clamp(left + (box.width() - w) // 2, 0, width - w)
    y = (ay - h if sy < 0 else ay) if sy else clamp(top + (box.height() - h) // 2, 0, height - h)
    return QRect(x, y, w, h)


def drawn(start: QPoint, end: QPoint, ratio, width: int, height: int) -> QRect:
    """A new box pulled from start to end."""
    start = QPoint(clamp(start.x(), 0, width), clamp(start.y(), 0, height))
    handle = (-1 if end.x() < start.x() else 1, -1 if end.y() < start.y() else 1)
    return resized(QRect(start.x(), start.y(), 0, 0), handle, end, ratio, width, height)
