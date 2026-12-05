# Author: Banh Vinh (@apacheservices68)
import os
import sys

from PyQt6.QtCore import QProcess

# 12052026 Set on Linux/macOS until the event loop has ended and the process can be replaced
_restart_pending = False


def restart_command():
    """Return (program, arguments) that start this app again."""
    if getattr(sys, "frozen", False):
        return sys.executable, sys.argv[1:]
    return sys.executable, [os.path.abspath(sys.argv[0]), *sys.argv[1:]]


def start_new_instance() -> bool:
    """Restart the app. Call it after the main window has closed."""
    global _restart_pending
    if sys.platform != "win32":
        # 12052026 A detached copy would leave the terminal without a prompt once it is closed
        _restart_pending = True
        return True
    program, arguments = restart_command()
    result = QProcess.startDetached(program, arguments)
    return result[0] if isinstance(result, tuple) else result


def run_pending_restart():
    """Replace this process with a new run of the app, if a restart was requested."""
    global _restart_pending
    if not _restart_pending:
        return
    _restart_pending = False
    program, arguments = restart_command()
    if getattr(sys, "frozen", False):
        # 12052026 Tells a PyInstaller build to start fresh instead of as its own child process
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    # 12052026 execv discards buffered output, so write it out first
    for stream in (sys.stdout, sys.stderr):
        if stream:
            stream.flush()
    try:
        os.execv(program, [program, *arguments])
    except OSError as e:
        print(f"Could not restart the app. Please open it again. ({e})")
