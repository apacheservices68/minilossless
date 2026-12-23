# Author: Banh Vinh (@apacheservices68)
"""Compatibility check and background merge."""
import subprocess

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.services import ffmpeg_service, merge_service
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


def turned(source, path, degrees="90"):
    """The way phones store a vertical video: a horizontal picture and a note to turn it."""
    subprocess.run([get_ffmpeg_path(), "-y", "-display_rotation", degrees, "-i", source, "-c", "copy", str(path)],
                   capture_output=True, check=True)
    return str(path)


def test_vertical_and_horizontal_do_not_match(tmp_path):
    a = make_clip(tmp_path / "a.mp4")
    b = turned(a, tmp_path / "b.mp4")
    assert "direction: vertical (first file: horizontal)" in merge_service.check_compatibility([a, b])[1]
    assert merge_service.check_compatibility([b, turned(a, tmp_path / "c.mp4")]) == [[], []]
    # Both vertical, but the second one would come out upside down
    upside_down = turned(a, tmp_path / "d.mp4", "270")
    assert merge_service.check_compatibility([b, upside_down])[1] == ["rotation: 270° (first file: 90°)"]


def test_subtitles_the_container_does_not_take_do_not_stop_the_merge(tmp_path):
    a = make_clip(tmp_path / "a.mp4")
    (tmp_path / "s.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nhi\n")
    b = str(tmp_path / "b.mkv")
    subprocess.run([get_ffmpeg_path(), "-y", "-i", a, "-i", str(tmp_path / "s.srt"), "-map", "0", "-map", "1", "-c", "copy", b],
                   capture_output=True, check=True)
    out = str(tmp_path / "out.mp4")
    ffmpeg_service.merge_videos([a, b], out)
    assert times(out, "v:0")[1] == pytest.approx(2 * times(a, "v:0")[1], abs=0.2)


def times(path, stream):
    """(first, last) time of the packets in seconds."""
    out = subprocess.run([get_ffprobe_path(), "-v", "error", "-select_streams", stream, "-show_entries", "packet=pts_time",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout
    found = sorted(float(line.strip(",")) for line in out.split())
    return found[0], found[-1], len(found)


@pytest.mark.parametrize("ext", ["mp4", "mov"])
@pytest.mark.parametrize("scales,rates", [((15360, 90000), (30, 30)), ((90000, 600), (30, 30)), ((None, None), ("29.96", "29.95"))])
def test_files_that_count_time_differently_are_joined_in_time(tmp_path, ext, scales, rates):
    clips = []
    for number, (scale, rate) in enumerate(zip(scales, rates)):
        clip = str(tmp_path / f"{number}.{ext}")
        subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc=size=320x180:rate={rate}:duration=4",
                        "-f", "lavfi", "-i", "sine=duration=4", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac",
                        *(["-video_track_timescale", str(scale)] if scale else []), clip], capture_output=True, check=True)
        clips.append(clip)
    before = [open(clip, "rb").read() for clip in clips]
    out = str(tmp_path / f"out.{ext}")
    ffmpeg_service.merge_videos(clips, out)
    first, last, count = times(out, "v:0")
    assert first < 0.1 and 7.8 < last < 8.1 and count == 240
    assert abs(times(out, "a:0")[1] - last) < 0.2
    assert [open(clip, "rb").read() for clip in clips] == before
    assert sorted(f.name for f in tmp_path.iterdir()) == sorted([f"0.{ext}", f"1.{ext}", f"out.{ext}"])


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
