# Author: Banh Vinh (@apacheservices68)
"""12272026 Qt objects in reference cycles are destroyed in the main thread only; in a worker that is a segfault."""
import gc
import os
import re
import subprocess
import sys
from pathlib import Path

from app.core.safe_gc import MainThreadGC

ROOT = Path(__file__).parents[1]

# A worker that makes much garbage while the window makes and drops widgets with running timers
PROGRAM = """
import gc, sys, threading, time
from PyQt6.QtWidgets import QApplication, QLabel, QSlider, QWidget
from PyQt6.QtCore import QTimer
from app.core.safe_gc import MainThreadGC
app = QApplication([])
collector = MainThreadGC(app)
collector.timer.setInterval(20)
dead, stop = [], []

class Cycle:
    def __init__(self): self.me = self
    def __del__(self): dead.append(threading.current_thread() is threading.main_thread())

def work():
    while not stop:
        for _ in range(3000): Cycle()
        time.sleep(0.001)

def widgets():
    window = QWidget()
    window.kids = [QSlider(window), QLabel("x", window)]
    window.timer = QTimer(window)
    window.timer.timeout.connect(lambda: window.update())
    window.timer.start(1)
    window.show()

threading.Thread(target=work, daemon=True).start()
end = time.time() + 4
while time.time() < end:
    widgets()
    app.processEvents()
stop.append(1)
assert len(dead) > 1000 and all(dead), (len(dead), sum(dead))
print("fine")
"""


def test_garbage_of_a_worker_is_collected_in_the_main_thread():
    environment = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(ROOT)}
    result = subprocess.run([sys.executable, "-c", PROGRAM], capture_output=True, text=True, timeout=50, env=environment)
    assert result.returncode == 0 and "fine" in result.stdout, result.stderr[-1500:]


def test_check_collects_what_is_due(app, monkeypatch):
    collector = app.collector
    assert not gc.isenabled() and isinstance(collector, MainThreadGC)
    done = []
    monkeypatch.setattr(gc, "collect", done.append)
    for count in ((0, 0, 0), (701, 0, 0), (701, 11, 0), (0, 0, 11)):
        monkeypatch.setattr(gc, "get_count", lambda count=count: count)
        collector.check()
    assert done == [0, 1, 2]


def test_no_code_collects_by_itself():
    found = [path.name for path in (ROOT / "app").rglob("*.py") if re.search(r"gc\.(collect|enable)\(", path.read_text("utf-8"))]
    assert found == ["safe_gc.py"]
