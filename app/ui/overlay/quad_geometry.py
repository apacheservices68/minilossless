# Author: Banh Vinh (@apacheservices68)
"""Plain geometry on quadrilaterals, the shape of a picture after a free transform.

A quad is a list of four QPointF in the order top-left, top-right, bottom-right, bottom-left
(clockwise on screen). Every function returns a new list and never changes its input.
"""
import math
from typing import List, Optional, Tuple

from PyQt6.QtCore import QPointF

Quad = List[QPointF]

# 12062026 Edges shorter than this (in scene pixels) make a picture too small to grab again
MIN_EDGE = 8.0


def dot(a: QPointF, b: QPointF) -> float:
    return a.x() * b.x() + a.y() * b.y()


def cross(a: QPointF, b: QPointF) -> float:
    return a.x() * b.y() - a.y() * b.x()


def length(vector: QPointF) -> float:
    return math.hypot(vector.x(), vector.y())


def unit(vector: QPointF) -> QPointF:
    size = length(vector)
    return QPointF(vector.x() / size, vector.y() / size) if size else QPointF(0.0, 0.0)


def midpoint(a: QPointF, b: QPointF) -> QPointF:
    return QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)


def centroid(quad: Quad) -> QPointF:
    return QPointF(sum(p.x() for p in quad) / 4, sum(p.y() for p in quad) / 4)


def axes(quad: Quad) -> Tuple[QPointF, QPointF]:
    """Unit vectors along the top edge and along the left edge."""
    return unit(quad[1] - quad[0]), unit(quad[3] - quad[0])


def rect_quad(x: float, y: float, width: float, height: float) -> Quad:
    return [QPointF(x, y), QPointF(x + width, y), QPointF(x + width, y + height), QPointF(x, y + height)]


def is_valid(quad: Quad) -> bool:
    """True for a convex quad that keeps its orientation and has no tiny edge."""
    for i in range(4):
        edge = quad[(i + 1) % 4] - quad[i]
        following = quad[(i + 2) % 4] - quad[(i + 1) % 4]
        if length(edge) < MIN_EDGE or cross(edge, following) <= 0:
            return False
    return True


def translate(quad: Quad, delta: QPointF) -> Quad:
    return [p + delta for p in quad]


def rotate(quad: Quad, center: QPointF, radians: float) -> Quad:
    cos, sin = math.cos(radians), math.sin(radians)
    result = []
    for p in quad:
        offset = p - center
        result.append(QPointF(center.x() + offset.x() * cos - offset.y() * sin,
                              center.y() + offset.x() * sin + offset.y() * cos))
    return result


def scale_uniform(quad: Quad, anchor: QPointF, factor: float) -> Quad:
    """Scale the whole quad about one fixed point; its shape (skew, perspective) is kept."""
    return [anchor + (p - anchor) * factor for p in quad]


def coordinates_in(vector: QPointF, u: QPointF, v: QPointF) -> Optional[Tuple[float, float]]:
    """(a, b) so that vector = a*u + b*v, or None when u and v point the same way."""
    determinant = cross(u, v)
    if abs(determinant) < 1e-9:
        return None
    return cross(vector, v) / determinant, cross(u, vector) / determinant


def scale_axes(quad: Quad, anchor: QPointF, u: QPointF, v: QPointF, factor_u: float, factor_v: float) -> Quad:
    """Scale by different factors along u and v about one fixed point."""
    result = []
    for p in quad:
        coords = coordinates_in(p - anchor, u, v)
        if coords is None:
            return list(quad)
        result.append(anchor + u * (coords[0] * factor_u) + v * (coords[1] * factor_v))
    return result
