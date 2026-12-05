# Author: Banh Vinh (@apacheservices68)
from PyQt6.QtCore import QObject, pyqtSignal

class AIProcessorSignals(QObject):
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(bool, str)

# Delegate process_video_ai to ffmpeg_service for perfect backward compatibility
from app.services.ffmpeg_service import process_video_ai
