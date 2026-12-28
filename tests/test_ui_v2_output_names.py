# Author: Banh Vinh (@apacheservices68)
"""12222026 The v2 pages export to <name>_<tool>_mm_dd_yy_HH_MM_SS, so a second export keeps the first one."""
import os
import re
import subprocess
from datetime import datetime

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services.crop_worker import CropWorker
from app.ui.components.crop import crop_video_tab
from app.ui_v2 import output_names
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import needs_ffmpeg, wait_until


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 22, 14, 5, 9)


def test_name_has_the_tool_and_the_time(tmp_path, monkeypatch):
    monkeypatch.setattr(output_names, "datetime", Clock)
    source = str(tmp_path / "my.film.mov")
    first = output_names.dated_path(source, "Crop")
    assert first == str(tmp_path / "my.film_Crop_12_22_26_14_05_09.mov")
    open(first, "w").close()
    assert output_names.dated_path(source, "Crop").endswith("_14_05_09_2.mov")
    assert output_names.dated_path(source, "Resize", ".mp4").endswith("my.film_Resize_12_22_26_14_05_09.mp4")


def test_the_v1_module_is_restored_after_an_error():
    with pytest.raises(ValueError):
        with output_names.dated_output(crop_video_tab, "CropWorker", "Crop", "a.mp4"):
            raise ValueError
    assert crop_video_tab.CropWorker is CropWorker


@pytest.fixture
def window(app, tmp_path):
    path = str(tmp_path / "clip.mkv")
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10:duration=2",
                    "-f", "lavfi", "-i", "sine=duration=2", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac",
                    "-shortest", path], capture_output=True, check=True)
    window = MainWindowV2()
    window.show()
    window.set_active_video(path)
    wait_until(lambda: window.engine.player.duration() > 0)
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def mute(window):
    window.audio_tab.segment_manager.set_all_segments([{"start": 0.2, "end": 0.8}])
    window.audio_tab.mute_controls.export_button.click()


def rotate(window):
    block = window.resize_tab.right_layout.rotate_block
    block.rotate_options_dropdown.setCurrentIndex(1)
    block.apply_button.click()


def quick_watermark(window):
    window.basic_tab.txt_watermark.setText("hello")
    window.basic_tab.btn_watermark.click()


def join_cuts(smart):
    def start(window):
        tab = window.basic_tab
        tab.segments = [{"start": 0.2, "end": 0.8}, {"start": 1.2, "end": 1.8}]
        tab.update_segments_table_without_save()
        combo = tab.segments_widget.cb_export_mode
        combo.setCurrentIndex(combo.findData("merge"))
        tab.segments_widget.chk_cleanup.setChecked(True)
        tab.segments_widget.smart_cut_checkbox.setChecked(smart)
        tab.export_segments_action()
    return start


JOBS = {
    "Merged": ("basic_tab", join_cuts(False), ".mkv"),
    "SmartCut": ("basic_tab", join_cuts(True), ".mkv"),
    "Crop": ("crop_tab", lambda w: w.crop_tab.right_layout.process_button.click(), ".mkv"),
    "Rotate": ("resize_tab", rotate, ".mkv"),
    "Resize": ("resize_tab", lambda w: w.resize_tab.right_layout.resize_block.apply_button.click(), ".mp4"),
    "SmartMute": ("audio_tab", mute, ".mkv"),
    "Watermark": ("advance_tab", lambda w: w.advance_tab.export_widget.btn_start_process.click(), ".mkv"),
    "Watermark (Cut page)": ("basic_tab", quick_watermark, ".mkv"),
}


@needs_ffmpeg
@pytest.mark.parametrize("tool", list(JOBS))
def test_two_exports_make_two_files(window, tmp_path, tool):
    name, start, ext = JOBS[tool]
    tab, done = getattr(window, name), []
    window.tabs.setCurrentWidget(tab)
    tab.video_processed.disconnect()  # keep the source open instead of moving on to the result
    tab.video_processed.connect(lambda _source, outputs: done.extend(outputs))
    for count in (1, 2):
        start(window)
        wait_until(lambda: len(done) == count, timeout=20)
    assert len(set(done)) == 2
    for path in done:
        assert re.fullmatch(rf"clip_{tool.split()[0]}(_\d\d){{6}}(_2)?{re.escape(ext)}", os.path.basename(path))
        assert os.path.getsize(path) > 0
    assert not [f for f in os.listdir(tmp_path) if re.search("cropped|rotated|resized|smart_mute|watermark_output|_merged|temp_", f)]


def test_v1_keeps_its_name_for_joined_smart_cuts(app, tmp_path):
    from app.services.smartcut_service_v2 import SmartCutWorkerV2

    assert SmartCutWorkerV2("a.mp4", str(tmp_path), [], {}).merged_path is None


@needs_ffmpeg
def test_a_failed_join_says_so_and_keeps_the_video(window, tmp_path, monkeypatch):
    from app.ui_v2 import cut_page

    shown, done = [], []
    monkeypatch.setattr(cut_page.QMessageBox, "critical", lambda *args: shown.append(args[-1]))
    monkeypatch.setattr(cut_page.ffmpeg_service, "merge_videos", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("full disk")))
    window.basic_tab.video_processed.connect(lambda *args: done.append(args))
    join_cuts(False)(window)
    wait_until(lambda: shown)
    assert "full disk" in shown[0] and not done
    assert not [f for f in os.listdir(tmp_path) if re.search("_Merged_|temp_|cut_tmp", f)]
