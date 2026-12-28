# Author: Banh Vinh (@apacheservices68)
"""
12272026 Python's cycle collector runs in whatever thread happens to allocate. When that is a worker, it destroys Qt
objects of the window (timers, widgets) outside the main thread and the app dies with a segmentation fault, now or a
little later. Here the automatic collector is off and a timer of the main thread does its work.
"""
import gc

from PyQt6.QtCore import QObject, QTimer

CHECK_MS = 1000


class MainThreadGC(QObject):
    """Create it in the main thread, after QApplication, and keep it for as long as the app runs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.thresholds = gc.get_threshold()
        gc.disable()
        self.timer = QTimer(self)
        self.timer.setInterval(CHECK_MS)
        self.timer.timeout.connect(self.check)
        self.timer.start()

    def check(self):
        """The oldest generation that is due, by the limits Python itself uses; it includes the younger ones."""
        for generation in (2, 1, 0):
            if gc.get_count()[generation] > self.thresholds[generation]:
                gc.collect(generation)
                return

    def stop(self):
        self.timer.stop()
        gc.enable()
