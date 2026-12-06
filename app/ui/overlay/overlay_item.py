# Author: Banh Vinh (@apacheservices68)
"""Base for everything that can be placed on the video preview and burned into the exported video."""
from typing import Callable, Optional

from PyQt6.QtGui import QPainter


class OverlayItem:
    """Mixin for QGraphicsItem subclasses that are part of the exported overlay image.

    Put it before the Qt class in the bases: `class MyItem(OverlayItem, QGraphicsTextItem)`.
    A subclass sets `kind`, and implements the methods that raise NotImplementedError.
    """

    kind = ""
    # 12062026 Whether the text, font size and rotation controls make sense for this item
    has_text_style = False
    _change_listener: Optional[Callable[["OverlayItem"], None]] = None

    def set_change_listener(self, listener: Optional[Callable[["OverlayItem"], None]]) -> None:
        """The listener is called with the item after the user finished moving or reshaping it."""
        self._change_listener = listener

    def notify_changed(self) -> None:
        if self._change_listener is not None:
            self._change_listener(self)

    def list_label(self) -> str:
        """Name shown in the list of overlays."""
        raise NotImplementedError

    def paint_overlay(self, painter: QPainter) -> None:
        """Draw the item as it appears in the exported video (no selection frame or handles)."""
        raise NotImplementedError

    def to_state(self) -> dict:
        """Everything needed to restore the item from a project file."""
        raise NotImplementedError

    def editor_properties(self) -> dict:
        """Values the properties editor shows for this item."""
        raise NotImplementedError

    def apply_properties(self, properties: dict) -> None:
        """Apply values coming from the properties editor."""
        raise NotImplementedError
