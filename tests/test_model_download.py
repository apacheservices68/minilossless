# Author: Banh Vinh (@apacheservices68)
"""Speech model download: service against a local HTTP server, the dialog and the Subtitle tab hook."""
import hashlib
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PyQt6.QtCore import QElapsedTimer
from PyQt6.QtWidgets import QMessageBox

from app.services import model_download_service as dl
from app.services import transcribe_service
from app.ui.components.subtitle.model_download_dialog import ModelDownloadDialog
from app.ui.main_window import MainWindow

CONTENT = {"config.json": b"{}", "tokenizer.json": b"tok" * 100, "model.bin": os.urandom(3 * 1024 * 1024 + 7)}


def manifest(content=CONTENT):
    return tuple(dl.ModelFile(name, len(data), hashlib.sha256(data).hexdigest()) for name, data in content.items())


class Handler(BaseHTTPRequestHandler):
    ranges = []

    def do_GET(self):
        data = CONTENT.get(self.path.lstrip("/"))
        if data is None:
            self.send_error(404)
            return
        start = 0
        if "Range" in self.headers:
            start = int(self.headers["Range"].split("=")[1].rstrip("-"))
            Handler.ranges.append(start)
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(data) - start))
        self.end_headers()
        self.wfile.write(data[start:])

    def log_message(self, *args):
        pass


@pytest.fixture
def server(monkeypatch):
    Handler.ranges = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(dl, "BASE_URL", f"http://127.0.0.1:{httpd.server_port}")
    monkeypatch.setattr(dl, "FILES", manifest())
    yield
    httpd.shutdown()
    httpd.server_close()


def wait_until(app, condition, timeout=20000):
    timer = QElapsedTimer()
    timer.start()
    while not condition():
        assert timer.elapsed() < timeout, "timed out"
        app.processEvents()


def test_download_makes_the_model_ready(server, tmp_path):
    seen = []
    dl.download_model(str(tmp_path), on_progress=lambda done, total: seen.append((done, total)))
    assert transcribe_service.is_model_ready(str(tmp_path))
    assert (tmp_path / "model.bin").read_bytes() == CONTENT["model.bin"]
    assert seen[-1][0] == seen[-1][1] == dl.total_size(manifest())
    assert not list(tmp_path.glob("*.part"))


def test_stopped_download_continues_where_it_was(server, tmp_path):
    (tmp_path / "model.bin.part").write_bytes(CONTENT["model.bin"][:1000])
    dl.download_model(str(tmp_path))
    assert Handler.ranges == [1000]
    assert (tmp_path / "model.bin").read_bytes() == CONTENT["model.bin"]


def test_cancel_keeps_the_part_and_is_not_ready(server, tmp_path):
    with pytest.raises(dl.DownloadCancelled):
        dl.download_model(str(tmp_path), is_cancelled=lambda: (tmp_path / "model.bin.part").exists())
    assert not transcribe_service.is_model_ready(str(tmp_path))


def test_damaged_file_is_removed(server, tmp_path):
    (tmp_path / "model.bin.part").write_bytes(b"x" * len(CONTENT["model.bin"]))
    with pytest.raises(OSError, match="damaged"):
        dl.download_model(str(tmp_path))
    assert not (tmp_path / "model.bin.part").exists() and not (tmp_path / "model.bin").exists()


def test_dialog_downloads_and_accepts(app, server):
    dialog = ModelDownloadDialog()
    dialog.open()
    dialog.start()
    wait_until(app, lambda: not dialog.isVisible())
    assert dialog.result() == ModelDownloadDialog.DialogCode.Accepted and transcribe_service.is_model_ready()


def test_dialog_shows_the_error_and_offers_retry(app):
    dialog = ModelDownloadDialog()  # conftest points the URL at a closed port
    dialog.open()
    dialog.start()
    wait_until(app, lambda: not dialog.is_downloading())
    assert dialog.isVisible() and dialog.btn_retry.isVisible() and "failed" in dialog.lbl_status.text()
    dialog.reject()  # nothing is running: closes without a question
    assert not dialog.isVisible()


@pytest.mark.parametrize("answer, stays_open", [(QMessageBox.StandardButton.No, True),
                                                (QMessageBox.StandardButton.Yes, False)])
def test_closing_during_a_download_asks_first(app, monkeypatch, answer, stays_open):
    release = threading.Event()

    def slow(*_args, is_cancelled, **_kwargs):
        while not release.wait(0.01):
            if is_cancelled():
                raise dl.DownloadCancelled()

    questions = []
    monkeypatch.setattr(dl, "download_model", slow)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: questions.append(args[2]) or answer)
    dialog = ModelDownloadDialog()
    dialog.open()
    dialog.start()
    dialog.close()
    assert "will not be able to use Auto caption" in questions[0]
    assert dialog.isVisible() == stays_open and dialog.is_downloading() == stays_open
    dialog.abort()
    release.set()


def test_choosing_auto_caption_without_a_model_downloads_it(app, server):
    window = MainWindow()
    tab = window.subtitle_tab
    auto = tab.right_layout.source_block.auto_widget
    assert not auto.btn_generate.isEnabled()
    tab.right_layout.source_block.radio_auto.setChecked(True)
    wait_until(app, lambda: transcribe_service.is_model_ready() and tab.download_dialog is None)
    assert auto.btn_generate.isEnabled() and not auto.btn_download.isVisibleTo(auto)
    window.close()
