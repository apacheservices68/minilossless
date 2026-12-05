# Author: Banh Vinh (@apacheservices68)
import sys
import faulthandler

from app.core.platform_setup import setup_runtime

# Must run before the heavy imports: --windowed builds on Windows have no stdout/stderr
setup_runtime()
faulthandler.enable()

from PyQt6.QtWidgets import QApplication
from app.ui.main_window import MainWindow
from app.core.asset_manager import ensure_assets_exist
from app.core.restart import run_pending_restart
from app.ui.components.language_dialog import init_language

def main():
    if "--smoke-test" in sys.argv:
        from app.smoke_test import run_smoke_test
        report = sys.argv[sys.argv.index("--smoke-test") + 1:]
        sys.exit(run_smoke_test(report[0] if report else None))

    # Ensure assets exist before starting QApplication
    ensure_assets_exist()
    
    app = QApplication(sys.argv)
    # 12052026 Must come before the window: widgets read their text when created
    init_language()
    window = MainWindow()
    window.show()
    exit_code = app.exec()
    # 12052026 Linux/macOS restart here, once Qt has finished with the old window
    run_pending_restart()
    sys.exit(exit_code)

if __name__ == "__main__":
    main()
