# Author: Banh Vinh (@apacheservices68)
"""Checks for a picture the user wants to place on a video."""
import os
from typing import Optional

from PyQt6.QtGui import QImageReader

from app.core.i18n import _

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_SIDE = 8192
# 12062026 Animated or vector formats are left out: only one still picture can be burned into the video
ALLOWED_FORMATS = ("png", "jpg", "jpeg", "webp", "bmp")
FILE_DIALOG_FILTER = "*.png *.jpg *.jpeg *.webp *.bmp"


def validate_overlay_image(path: str) -> Optional[str]:
    """Return None when the file can be used, otherwise a message for the user."""
    if not path or not os.path.isfile(path):
        return _("The file does not exist.")

    size = os.path.getsize(path)
    if size > MAX_IMAGE_BYTES:
        return _("The image is {size:.1f} MB. The limit is {limit} MB.").format(
            size=size / (1024 * 1024), limit=MAX_IMAGE_BYTES // (1024 * 1024)
        )

    reader = QImageReader(path)
    image_format = bytes(reader.format()).decode("ascii", "ignore").lower()
    if not reader.canRead() or image_format not in ALLOWED_FORMATS:
        return _("This is not a supported image. Use PNG, JPG, WEBP or BMP.")

    dimensions = reader.size()
    if dimensions.width() <= 0 or dimensions.height() <= 0:
        return _("The image cannot be read.")
    if max(dimensions.width(), dimensions.height()) > MAX_IMAGE_SIDE:
        return _("The image is larger than {side} pixels on one side.").format(side=MAX_IMAGE_SIDE)
    return None
