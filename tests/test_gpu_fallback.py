# Author: Banh Vinh (@apacheservices68)
"""12272026 Crop, rotate and resize: a GPU that fails in the middle of the work is replaced by the CPU."""
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import crop_service, util_service
from app.services.crop_worker import CropWorker
from app.services.util_worker import UtilWorker
from tests.helpers import needs_ffmpeg

WORKERS = {
    "crop": lambda i, o: CropWorker(i, o, 10, 10, 160, 120, 1),
    "rotate": lambda i, o: UtilWorker(i, o, "rotate", "Rotate 90°", duration_sec=1),
    "resize": lambda i, o: UtilWorker(i, o, "resize", target_size=(160, 120), duration_sec=1),
}


@pytest.fixture
def run(tmp_path, monkeypatch):
    source, output = tmp_path / "in.mp4", tmp_path / "out.mp4"
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x240:r=25:d=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source)], check=True)
    for module in (crop_service, util_service):
        monkeypatch.setattr(module, "check_cuda_support", lambda: True)
        real = module.get_ffmpeg_crop_cmd
        # The command for the GPU, with an encoder that does not exist
        monkeypatch.setattr(module, "get_ffmpeg_crop_cmd", lambda *a, real=real, is_gpu=True, **k: [
            "no_such_encoder" if is_gpu and part == "libx264" else part for part in real(*a, is_gpu=False, **k)])

    def start(name, broken=False):
        if broken:
            source.write_bytes(b"not a video")
        worker, said, answers = WORKERS[name](str(source), str(output)), [], []
        worker.log_signal.connect(said.append)
        worker.finished_signal.connect(lambda *answer: answers.append(answer))
        worker.run()
        return output, said, answers
    return start


@needs_ffmpeg
@pytest.mark.parametrize("name", WORKERS)
def test_the_cpu_takes_over(app, run, name):
    output, said, answers = run(name)
    assert answers == [(True, str(output))] and output.stat().st_size > 1000
    assert sum("trying the CPU" in text for text in said) == 1


@needs_ffmpeg
@pytest.mark.parametrize("name", WORKERS)
def test_a_broken_file_fails_once_with_the_reason(app, run, name):
    output, _said, answers = run(name, broken=True)
    assert len(answers) == 1 and not answers[0][0] and "Invalid data" in answers[0][1] and not output.exists()
