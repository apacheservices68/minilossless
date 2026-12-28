# Author: Banh Vinh (@apacheservices68)
import sys
import faulthandler

from app.core.platform_setup import setup_runtime

# Must run before the heavy imports: --windowed builds on Windows have no stdout/stderr
setup_runtime()
# 12062026 Until diagnostics.install() redirects it to the log file, fatal errors go to stderr
faulthandler.enable()

from PyQt6.QtWidgets import QApplication
from app.core.asset_manager import ensure_assets_exist
from app.core.restart import run_pending_restart
from app.core import diagnostics
from app.core.safe_gc import MainThreadGC
from app.core.app_icon import install_app_icon
from app.ui.components.language_dialog import init_language
from app.ui_v2.launcher import start_window

def main():
    if "--smoke-test" in sys.argv:
        from app.smoke_test import run_smoke_test
        report = sys.argv[sys.argv.index("--smoke-test") + 1:]
        sys.exit(run_smoke_test(report[0] if report else None))

    # Ensure assets exist before starting QApplication
    ensure_assets_exist()
    
    app = QApplication(sys.argv)
    install_app_icon(app)
    collector = MainThreadGC(app)  # 12272026 before any worker can start
    # 12062026 Freezes and crashes leave their stacks in diagnostics.log (see app/core/diagnostics.py)
    heartbeat = diagnostics.install(app)
    # 12052026 Must come before the window: widgets read their text when created
    init_language()
    # 12212026 Asks whether to try the new interface (v2), unless --ui v1/v2 was given
    window = start_window()
    window.show()
    exit_code = app.exec()
    collector.timer.stop()  # 12272026 the automatic collector stays off: threads may still be ending
    if heartbeat is not None:
        heartbeat.stop()  # 12062026 Shutting down is not a freeze
    # 12052026 Linux/macOS restart here, once Qt has finished with the old window
    run_pending_restart()
    sys.exit(exit_code)

if __name__ == "__main__":
    main()
