# Author: Banh Vinh (@apacheservices68)
"""12262026 The icon of the windows and the taskbar. The files come from scripts/make_icon.py."""
import os
import sys

from app.core.constants import BASE_DIR

APP_ID = "minilossless"  # 12262026 Also the name of the .desktop file on Linux, so Wayland finds the icon
WINDOWS_APP_ID = "apacheservices68.minilossless"


def icon_path() -> str:
    # 12262026 The .ico holds sharp small sizes for the title bar; the other systems take the large picture
    return os.path.join(BASE_DIR, "assets", "icons", "app.ico" if sys.platform == "win32" else "app.png")


def install_app_icon(app) -> None:
    """Give every window of the app its icon."""
    from PyQt6.QtGui import QIcon

    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        return  # 12262026 The Dock shows the .icns of the bundle, which follows Apple's grid
    if sys.platform == "win32":
        try:
            # 12262026 Without its own id the taskbar shows the icon of python.exe
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(WINDOWS_APP_ID)
        except (AttributeError, OSError):
            pass
    elif sys.platform.startswith("linux"):
        app.setDesktopFileName(APP_ID)
    app.setWindowIcon(QIcon(icon_path()))
