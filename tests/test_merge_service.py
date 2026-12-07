# Author: Banh Vinh (@apacheservices68)
"""Compatibility check and background merge."""
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import merge_service
from tests.helpers import needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg


def make_clip(path, size="320x180", rate=10, audio=True):
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc=size={size}:rate={rate}:duration=1"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=duration=1"]
    cmd += ["-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "5"]
    cmd += ["-c:a", "aac", "-shortest"] if audio else []
    subprocess.run(cmd + [str(path)], capture_output=True, check=True)
    return str(path)


def test_compatible_files(tmp_path):
    a, b = make_clip(tmp_path / "a.mp4"), make_clip(tmp_path / "b.mp4")
    assert merge_service.check_compatibility([a, b]) == [[], []]


def test_mismatch_is_reported(tmp_path):
    a, b = make_clip(tmp_path / "a.mp4"), make_clip(tmp_path / "b.mp4", size="640x360")
    results = merge_service.check_compatibility([a, b])
    assert results[0] == [] and any("640x360" in p for p in results[1])


def test_unreadable_file(tmp_path):
    a = make_clip(tmp_path / "a.mp4")
    bad = tmp_path / "bad.mp4"
    bad.write_text("nope")
    assert merge_service.check_compatibility([a, str(bad)])[1]


def test_default_output_path():
    assert merge_service.default_output_path(["/x/a.mp4", "/x/b.mp4"]) == "/x/a_merged.mp4"


def test_worker_merges(app, tmp_path):
    a, b = make_clip(tmp_path / "a.mp4"), make_clip(tmp_path / "b.mp4")
    out = str(tmp_path / "out.mp4")
    worker = merge_service.MergeWorker([a, b], out)
    done = []
    worker.finished_signal.connect(done.append)
    worker.start()
    wait_until(lambda: done, timeout=30)
    worker.wait()
    assert (tmp_path / "out.mp4").stat().st_size > 0


def test_list_dialog_order_and_state(app, tmp_path):
    from app.ui.components.merge_dialog import MergeListDialog
    dialog = MergeListDialog()
    dialog.add_paths(["/x/b.mp4", "/x/a.mp4", "/x/b.mp4"])
    assert dialog.paths() == ["/x/b.mp4", "/x/a.mp4"] and dialog.btn_merge.isEnabled()
    dialog.sort_by_name()
    assert dialog.paths() == ["/x/a.mp4", "/x/b.mp4"]
    dialog.list.item(1).setSelected(True)
    dialog.move(-1)
    assert dialog.paths() == ["/x/b.mp4", "/x/a.mp4"]
    dialog.remove_selected()
    assert not dialog.btn_merge.isEnabled()


def test_merged_inputs_can_be_deleted(app, tmp_path, monkeypatch):
    import os
    from app.ui.components.safe_media_player import SafeMediaPlayer
    from app.services import original_file_service
    from app.ui.components.delete_original_dialog import DeleteOriginalDialog
    from app.ui.main_window import MainWindow
    monkeypatch.setattr(SafeMediaPlayer, "setSource", lambda player, url: None)
    monkeypatch.setattr(original_file_service, "move_to_trash", lambda p: os.remove(p) or True)
    shown = []
    monkeypatch.setattr(DeleteOriginalDialog, "exec",
                        lambda d: (shown.append(d), d.btn_delete.click(), d.result())[2])
    a, b = make_clip(tmp_path / "a.mp4"), make_clip(tmp_path / "b.mp4")
    out = str(tmp_path / "m.mp4")
    merge_service.ffmpeg_service.merge_videos([a, b], out)
    window = MainWindow()
    try:
        window.handle_merged_videos([a, b], out)
        assert len(shown) == 1
        assert not (tmp_path / "a.mp4").exists() and not (tmp_path / "b.mp4").exists()
        assert window.selected_video_path == out
    finally:
        window.reset_workspace()
