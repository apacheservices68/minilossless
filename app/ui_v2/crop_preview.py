# Author: Banh Vinh (@apacheservices68)
"""12222026 A small live picture of what is left after the crop: a second view on the scene of the player."""
from PyQt6.QtCore import QRect, QRectF, QSize, Qt
from PyQt6.QtGui import QTransform
from PyQt6.QtWidgets import QFrame, QGraphicsView, QLabel, QSizePolicy, QVBoxLayout, QWidget


class CropPreview(QWidget):
    MIN_HEIGHT = 70

    def __init__(self, scene, parent=None):
        super().__init__(parent)
        self.setObjectName("clear")
        self.box = QRect()
        self.view = QGraphicsView(scene)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setStyleSheet("QGraphicsView { background: black; border: none; }")
        self.view.setInteractive(False)
        self.view.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.stage = QWidget()  # the free room; the view takes the part of it with the shape of the box
        self.stage.setObjectName("clear")
        self.stage.setMinimumHeight(self.MIN_HEIGHT)
        self.stage.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.view.setParent(self.stage)
        self.lbl_size = QLabel("")
        self.lbl_size.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.stage, 1)
        layout.addWidget(self.lbl_size)
        self.show_box(QRect())

    def show_box(self, box: QRect):
        self.box = QRect(box)
        empty = box.width() <= 0 or box.height() <= 0
        self.lbl_size.setText("" if empty else f"{box.width()} × {box.height()}")
        self.view.setVisible(not empty)
        self.place()

    def place(self):
        if self.box.width() <= 0 or self.box.height() <= 0:
            return
        size = QSize(self.box.size()).scaled(self.stage.size(), Qt.AspectRatioMode.KeepAspectRatio)
        width, height = max(1, size.width()), max(1, size.height())
        self.view.setGeometry((self.stage.width() - width) // 2, (self.stage.height() - height) // 2, width, height)
        self.view.setSceneRect(QRectF(self.box))
        self.view.setTransform(QTransform.fromScale(width / self.box.width(), height / self.box.height()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.layout().activate()  # the stage has its new size before the picture is placed in it
        self.place()
