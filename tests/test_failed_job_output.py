# Author: Banh Vinh (@apacheservices68)
"""12272026 A job that fails leaves no broken file under the normal name; a good one keeps its file."""
import pytest

from app.core.process_control import Job
from app.services import ai_process_worker
from tests.helpers import wait_until


def test_a_failed_job_removes_what_it_wrote(tmp_path):
    new, old = tmp_path / "new.mp4", tmp_path / "old.mp4"
    old.write_bytes(b"previous")
    with pytest.raises(RuntimeError):
        with Job().running(str(new), str(old)):
            new.write_bytes(b"half")
            raise RuntimeError
    assert not new.exists() and old.read_bytes() == b"previous"


@pytest.mark.parametrize("success", [True, False])
def test_the_ai_worker_keeps_only_a_good_file(app, tmp_path, monkeypatch, success):
    out, results = tmp_path / "out.mp4", []

    def process(signals, output_video_path, **_kwargs):
        out.write_bytes(b"video")
        signals.finished.emit(success, "")

    monkeypatch.setattr(ai_process_worker, "process_video_ai", process)
    worker = ai_process_worker.AIProcessWorker("in.mp4", str(out), None, False, False, 0, "Square", "", False, 1)
    worker.finished.connect(lambda ok, _message: results.append(ok))
    worker.start()  # a real thread: the mark must not wait for the event loop of the window
    worker.wait()
    assert out.exists() is success
    wait_until(lambda: results)
    assert results == [success]
