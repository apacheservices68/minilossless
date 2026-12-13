# Author: Banh Vinh (@apacheservices68)
"""Periodic cut: validation, kept ranges, command building, a real encode and the form block."""
import json
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.services import periodic_cut_service as svc
from app.services.periodic_cut_worker import PeriodicCutWorker
from tests.helpers import needs_ffmpeg, wait_until


def test_validate():
    assert svc.validate(2, 10) == ""
    assert svc.validate(10, 10) and svc.validate(12, 10)   # keep must be smaller than the cycle
    assert svc.validate(0, 10) and svc.validate(1, 0)


def test_keep_ranges_one_minute():
    ranges = svc.keep_ranges(60, 2, 10)
    assert len(ranges) == 6 and ranges[0] == (0, 2) and ranges[-1] == (50, 52)
    assert svc.output_duration(60, 2, 10) == pytest.approx(12)


def test_last_cycle_is_cut_short():
    assert svc.keep_ranges(61, 2, 10)[-1] == (60, 61)
    assert svc.keep_ranges(10, 2, 5) == [(0, 2), (5, 7)]
    assert svc.keep_ranges(60, 10, 2) == []                # invalid


def test_output_path_has_no_dot_and_never_overwrites(tmp_path):
    video = tmp_path / "a.mp4"
    assert svc.output_path(str(video), 0.75, 10).endswith("a_cut0_75s_every10s.mp4")
    (tmp_path / "a_cut2s_every10s.mp4").write_bytes(b"x")
    assert svc.output_path(str(video), 2, 10).endswith("a_cut2s_every10s_2.mp4")


def test_command_uses_source_bitrate_and_filters_audio():
    cpu = svc.build_command("in.mp4", "out.mp4", 2, 10, svc.PeriodicCutInfo(60, True, 4000), False)
    assert "select='lt(mod(t\\,10)\\,2)',setpts=N/(FRAME_RATE*TB)" in cpu
    assert "aselect='lt(mod(t\\,10)\\,2)',asetpts=N/(SR*TB)" in cpu
    assert cpu[cpu.index("-b:v") + 1] == "4000k" and "-crf" not in cpu and "-hwaccel" not in cpu
    gpu = svc.build_command("in.mp4", "out.mp4", 2, 10, svc.PeriodicCutInfo(60, False, 0), True)
    assert "-hwaccel" in gpu and "-cq" in gpu and "-af" not in gpu   # no bitrate: fall back to cq 26
    assert gpu[gpu.index("-cq") + 1] == "26"
    assert gpu[gpu.index("-bf") + 1] == "0"          # B-frames made the first DTS about -50 s


def test_command_rejects_invalid_values():
    with pytest.raises(ValueError):
        svc.build_command("in.mp4", "out.mp4", 10, 5, svc.PeriodicCutInfo(60, True, 0), False)


@needs_ffmpeg
def test_real_encode(app, tmp_path):
    source = tmp_path / "src.mp4"
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=128x72:rate=10:duration=12",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=12", "-pix_fmt", "yuv420p",
                    "-c:v", "libx264", "-b:v", "300k", "-c:a", "aac", "-shortest", str(source)],
                   capture_output=True, check=True)
    worker = PeriodicCutWorker(str(source), 1, 5)
    result = []
    worker.finished_signal.connect(lambda ok, msg: result.append((ok, msg)))
    worker.start()
    wait_until(lambda: result, timeout=60)
    worker.wait()
    assert result[0][0], result
    out = json.loads(subprocess.run([get_ffprobe_path(), "-v", "error", "-show_entries", "format=duration",
                                     "-of", "json", result[0][1]], capture_output=True, text=True).stdout)
    assert float(out["format"]["duration"]) == pytest.approx(3.0, abs=0.4)   # 1 s of each 5 s, three times


def test_block_validates_and_drives_the_overlay(app):
    from app.ui.components.utils.right_periodic_cut_block_widget import RightPeriodicCutBlockWidget
    block = RightPeriodicCutBlockWidget()
    assert (block.keep(), block.period()) == (1.0, 5.0) and block.error() == ""
    block.set_duration(60)
    assert len(block.ranges()) == 12
    block.spin_keep.setValue(6)
    assert block.error() and not block.apply_button.isEnabled() and block.ranges() == []
    block.spin_keep.setValue(2)
    block.spin_period.setValue(10)
    assert block.apply_button.isEnabled() and len(block.ranges()) == 6
    block.set_idle(False)
    assert not block.apply_button.isEnabled()


def test_overlay_paints_dimmed_parts(app):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QSlider
    from app.ui.components.utils.timeline_segment_overlay import TimelineSegmentOverlay
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.resize(600, 30)
    overlay = TimelineSegmentOverlay(slider)
    overlay.set_data(60000, svc.keep_ranges(60, 2, 10))
    slider.show()
    assert overlay.isVisible()
    image = slider.grab().toImage()
    plain = QSlider(Qt.Orientation.Horizontal)
    plain.resize(600, 30)
    plain.show()
    assert image != plain.grab().toImage()          # something was drawn on top
    overlay.set_data(60000, [])
    assert not overlay.isVisible()
