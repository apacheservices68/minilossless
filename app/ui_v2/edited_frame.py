# Author: Banh Vinh (@apacheservices68)
"""
12262026 The other pages show the picture as the Crop page leaves it, without making a file. Only the part of the scene
that is seen changes: the items stay in the pixels of the original video (only a subtitle is placed in the box). So a watermark keeps its place on the picture
when the crop box is changed later, and the export button of a page writes the same file as before.
"""
from PyQt6.QtCore import QObject, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QPainterPath
from PyQt6.QtWidgets import QGraphicsView

from app.core.i18n import _
from app.ui.components.video_player_preview_widget import ResizableGraphicsView


class _HidesOutside:
    """A view shows what lies beside the scene rect when it has room for it: that is painted black."""

    def __init__(self, *args):
        super().__init__(*args)
        # 12262026 The outline and the frame of a text reach a little outside its area, so painting only the area
        # again left a trail on a paused video when the text was dragged. A playing video paints everything anyway
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)

    def drawForeground(self, painter, rect):
        inside = self.sceneRect()
        if inside.contains(rect):
            return
        outside = QPainterPath()
        outside.addRect(rect)
        hole = QPainterPath()
        hole.addRect(inside)
        painter.fillPath(outside.subtracted(hole), Qt.GlobalColor.black)


class FrameView(_HidesOutside, QGraphicsView):
    pass


class ResizableFrameView(_HidesOutside, ResizableGraphicsView):
    pass


def visible_part(video_item, crop) -> QRectF:
    """In the scene. `crop`: the box as parts of the picture (x, y, width, height), or None for the whole picture."""
    whole = video_item.boundingRect()
    if crop is not None:
        x, y, width, height = crop
        whole = QRectF(x * whole.width(), y * whole.height(), width * whole.width(), height * whole.height())
    return video_item.mapToScene(whole).boundingRect()


def whole_or_box(window):
    """The box of the Crop page as it is now (x, y, width, height), in pixels; None: the whole picture."""
    page = window.crop_tab
    size, box = page.picture_size(), page.overlay_widget.crop_rect
    if not window.selected_video_path or not size:
        return None
    # `active` first: comparing the whole path of a face at every move of the box would be slow
    if not page.follow.active and not window.project.is_edited("crop"):
        return None
    if box.isEmpty() or (box.width(), box.height()) == size:
        return None
    return box.x(), box.y(), box.width(), box.height()


class EditedFrame(QObject):
    changed = pyqtSignal()  # another part of the picture is shown

    def __init__(self, window, pages):
        super().__init__(window)
        self.window = window
        self.views = [page.player_view for page in pages]
        self.enabled = True
        # While the box follows a face it moves with the video, on whatever page is open
        window.crop_tab.edited.connect(self.refresh)

    def crop(self):
        """The box as parts of the picture; None while the user has not touched the Crop page."""
        box = whole_or_box(self.window)
        if box is None:
            return None
        width, height = self.window.crop_tab.picture_size()
        return box[0] / width, box[1] / height, box[2] / width, box[3] / height

    def set_enabled(self, enabled: bool):
        self.enabled = enabled
        self.refresh()

    def refresh(self, *_args):
        crop = self.crop() if self.enabled else None
        if any(view.crop != crop for view in self.views):
            for view in self.views:
                view.show_crop(crop)
            self.changed.emit()

    def tell_page_only(self):
        """The export button of a page writes the work of that page: say so when the picture on the screen is cropped."""
        if self.enabled and self.crop() is not None:
            self.window.log(_("This button exports only this page: the crop is not in the file."))
