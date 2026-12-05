from PyQt6.QtCore import QThread, pyqtSignal
import app.services.ffmpeg_service as ffmpeg_service
import app.services.img_watermark_service as img_watermark_service
from app.core.process_control import Job
from app.core.i18n import _
### Author : @apacheservices68 
### Add on 08142026: Dinh nghia luong nguyen thuy cho watermark hinh anh va watermark van ban / Define a universal thread for image and text watermarking
class UniversalWatermarkWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(
        self, 
        watermark_type: str,  # "text" hoặc "image"
        video_path: str, 
        output_path: str, 
        position: str, 
        text: str = "", 
        image_path: str = "", 
        parent=None
    ):
        super().__init__(parent)
        self.watermark_type = watermark_type
        self.video_path = video_path
        self.output_path = output_path
        self.position = position
        self.text = text
        self.image_path = image_path
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        with self.job.running(self.output_path):
            self._process()

    def _process(self):
        try:
            self.log_signal.emit(_("Starting {watermark_type} watermark process...").format(watermark_type=self.watermark_type))

            if self.watermark_type == "image":
                img_watermark_service.apply_image_watermark(
                    self.video_path, self.output_path, self.image_path, self.position
                )
            else:  # "text"
                ffmpeg_service.watermark_video(
                    self.video_path, self.output_path, self.text, self.position
                )

            self.job.completed = True
            final_message = _("Successfully saved watermarked video to: {output_path}").format(output_path=self.output_path)
            self.log_signal.emit(final_message)
            self.finished_signal.emit(final_message)

        except Exception as e:
            if self.job.cancelled:
                self.log_signal.emit(_("Watermark process cancelled."))
                return
            error_message = _("Failed to apply {watermark_type} watermark: {error}").format(watermark_type=self.watermark_type, error=str(e))
            self.log_signal.emit(error_message)
            self.error_signal.emit(error_message)