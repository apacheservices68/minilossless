import os
import sys

from app.core.ffmpeg_resolver import get_ffmpeg_path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    # Qt offscreen trên Windows không tự thấy font hệ thống
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ["WINDIR"], "Fonts"))

# Test dựng video bằng "ffmpeg" trần: đưa FFmpeg đi kèm (nếu có) vào PATH
get_ffmpeg_path()
