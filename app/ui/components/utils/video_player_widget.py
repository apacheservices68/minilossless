# Author: Banh Vinh (@apacheservices68)
# Add on 08282026
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QGraphicsView, QGraphicsScene
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from app.ui.components.safe_media_player import SafeMediaPlayer
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtCore import QUrl, Qt, QEvent, QSizeF
from PyQt6.QtGui import QTransform

from app.core.control import KeyboardSeekController
from app.ui.utils import show_first_frame

class VideoPlayerWidget(QWidget):
    """
    A widget for playing video content with working rotation/flip capabilities.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.player = SafeMediaPlayer()  # 12072026 see SafeMediaPlayer: avoids a GIL / Qt mutex freeze
        
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        
        # Use QGraphicsScene & QGraphicsVideoItem to support rotate/flip preview
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.video_item = QGraphicsVideoItem()
        # The item is always set to the exact display size. Aspect ratio keeping must be off because Qt computes
        # it from the unrotated nativeSize, which distorts videos with a display matrix
        self.video_item.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)
        self.scene.addItem(self.video_item)
        
        self.player.setVideoOutput(self.video_item)
        # Update the scene rect to the video size (Add on 08282026)
        # Use the sink's videoSize because it accounts for rotation; the item's nativeSize does not
        self.video_item.videoSink().videoSizeChanged.connect(self._on_video_size_changed)
        self.init_ui()
        self.seek_controller = KeyboardSeekController(self.player, self)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Hide the vertical/horizontal scrollbars of the GraphicsView (Add on 08282026)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        layout.addWidget(self.view)
        self.setLayout(layout)
        # Fit to the actual viewport size: the parent widget's resizeEvent runs
        # before the layout resizes the view, so the video would be fitted to the old size
        self.view.viewport().installEventFilter(self)


    def eventFilter(self, obj, event):
        if obj is self.view.viewport() and event.type() == QEvent.Type.Resize:
            self.fit_video_to_view()
        return super().eventFilter(obj, event)

    def fit_video_to_view(self):
        if self.video_item and not self.video_item.boundingRect().isEmpty():
            self.view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def reset_player(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.apply_rotation_and_flip("None")


    def load_video(self, file_path):
        if file_path:
            self.player.setSource(QUrl.fromLocalFile(file_path))
            show_first_frame(self.player)

    def _on_video_size_changed(self):
        size = self.video_item.videoSink().videoSize()
        if size.isEmpty():
            return
        self.video_item.setSize(QSizeF(size))
        self.scene.setSceneRect(self.video_item.boundingRect())
        self.fit_video_to_view()

    def apply_rotation_and_flip(self, option):
        """
        Applies rotation or flip to the video item smoothly.
        """
        self.video_item.setTransform(QTransform())
        
        rect = self.video_item.boundingRect()
        if rect.isEmpty():
            return

        center_x = rect.width() / 2
        center_y = rect.height() / 2

        transform = QTransform()
        transform.translate(center_x, center_y)

        if option == "Rotate 90°":
            transform.rotate(90)
        elif option == "Rotate 180°":
            transform.rotate(180)
        elif option == "Rotate 270°":
            transform.rotate(270)
        elif option == "Horizontal Flip":
            transform.scale(-1, 1)
        elif option == "Vertical Flip":
            transform.scale(1, -1)

        transform.translate(-center_x, -center_y)
        self.video_item.setTransform(transform)
        
        # Refresh the visible area after rotating/flipping (Add on 08282026)
        self.scene.setSceneRect(self.video_item.mapToScene(rect).boundingRect())
        self.fit_video_to_view()