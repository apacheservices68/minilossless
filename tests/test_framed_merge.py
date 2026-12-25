# Author: Banh Vinh (@apacheservices68)
"""12232026 Vertical and horizontal videos: stopped in v2, and joined with black bars when the user wants it."""
import subprocess

import cv2
import pytest
from PyQt6.QtWidgets import QDialog, QMessageBox

from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import ffmpeg_service, framed_merge_service
from app.services.framed_merge_service import BLACK, SQUARE, WIDEST, FramedMergeWorker, split_by_direction
from app.ui.components import merge_dialog
from app.ui_v2.merge_list import MergeListDialogV2
from tests.helpers import needs_ffmpeg

pytestmark = needs_ffmpeg


@pytest.fixture(autouse=True)
def usual_bitrate(monkeypatch):
    """A plain white clip has a few kbit/s, far too little for the bars that are added."""
    monkeypatch.setattr(framed_merge_service, "get_source_streams", lambda path: (1_000_000, ["aac"]))


def clip(path, size, rate="30", audio=True, turn=None):
    """A white picture of 2 seconds."""
    raw = str(path.with_name("raw_" + path.name)) if turn else str(path)
    sound = ["-f", "lavfi", "-i", "sine=duration=2:sample_rate=44100"] if audio else []
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"color=white:size={size}:rate={rate}:duration=2", *sound,
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", raw], capture_output=True, check=True)
    if turn:
        subprocess.run([get_ffmpeg_path(), "-y", "-display_rotation", turn, "-i", raw, "-c", "copy", str(path)],
                       capture_output=True, check=True)
    return str(path)


def join(paths, out, **options):
    worker = FramedMergeWorker(paths, str(out), **options)
    done, errors, percents = [], [], []
    worker.finished_signal.connect(done.append)
    worker.error_signal.connect(errors.append)
    worker.progress.connect(percents.append)
    worker.run()
    return done, errors, percents


def brightness(path, second, x, y):
    video = cv2.VideoCapture(str(path))
    video.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
    ok, frame = video.read()
    video.release()
    assert ok
    return int(frame[y, x].mean())


def streams(path):
    return {s["codec_type"]: s for s in ffmpeg_service.get_video_info(str(path))["streams"]}


def test_direction_is_what_the_viewer_sees(tmp_path):
    wide, tall = clip(tmp_path / "w.mp4", "320x180"), clip(tmp_path / "t.mp4", "180x320")
    phone, square = clip(tmp_path / "p.mp4", "320x180", turn="90"), clip(tmp_path / "s.mp4", "200x200")
    assert split_by_direction([wide, tall, phone, square, str(tmp_path / "none.mp4")]) == ([wide], [tall, phone])


@pytest.mark.parametrize("gpu", [False, None])
def test_black_bars(app, tmp_path, monkeypatch, gpu):
    """Another size, frame rate, no sound, turned by a note: all in one frame, in time."""
    if gpu is False:
        monkeypatch.setattr(framed_merge_service, "check_cuda_support", lambda: False)
    paths = [clip(tmp_path / "w.mp4", "640x360", "29.96"), clip(tmp_path / "p.mp4", "640x360", audio=False, turn="90"),
             clip(tmp_path / "t.mp4", "360x640", "25")]
    out = tmp_path / "out.mp4"
    done, errors, percents = join(paths, out)
    assert (done, errors) == ([str(out)], []) and percents
    found = streams(out)
    assert (found["video"]["width"], found["video"]["height"], found["video"]["r_frame_rate"]) == (640, 360, "30/1")
    assert float(found["video"]["duration"]) == pytest.approx(6, abs=0.15)
    assert float(found["audio"]["duration"]) == pytest.approx(6, abs=0.15)
    for second, side_is_white in ((1, True), (3, False), (5, False)):
        assert brightness(out, second, 320, 180) > 230
        assert (brightness(out, second, 20, 180) > 230) == side_is_white
        assert side_is_white or brightness(out, second, 20, 180) < 20


@pytest.mark.parametrize("gpu", [False, None])
def test_blurred_sides(app, tmp_path, monkeypatch, gpu):
    """12252026 A square; the space is a darker copy of the white picture, neither black nor white."""
    if gpu is False:
        monkeypatch.setattr(framed_merge_service, "check_cuda_support", lambda: False)
    paths = [clip(tmp_path / "w.mp4", "640x360"), clip(tmp_path / "p.mp4", "640x360", audio=False, turn="90")]
    out = tmp_path / "out.mp4"
    assert join(paths, out, framing=SQUARE)[:2] == ([str(out)], [])
    found = streams(out)
    assert (found["video"]["width"], found["video"]["height"]) == (640, 640)
    assert float(found["video"]["duration"]) == pytest.approx(4, abs=0.15)
    for second, inside, outside in ((1, (20, 320), (320, 20)), (3, (320, 20), (20, 320))):
        assert brightness(out, second, *inside) > 230
        assert 120 < brightness(out, second, *outside) < 210


def test_the_widest_video_gives_the_frame(app, tmp_path):
    """12252026 Vertical videos of three widths: the widest has no sides, the others get blurred ones."""
    paths = [clip(tmp_path / "a.mp4", "240x640"), clip(tmp_path / "wide.mp4", "480x640"),
             clip(tmp_path / "small.mp4", "160x320")]
    out = tmp_path / "out.mp4"
    assert join(paths, out, framing=WIDEST)[:2] == ([str(out)], [])
    found = streams(out)
    assert (found["video"]["width"], found["video"]["height"]) == (480, 640)
    for second, has_sides in ((1, True), (3, False), (5, True)):
        assert brightness(out, second, 240, 10) > 230 and brightness(out, second, 240, 630) > 230
        for x in (10, 470):
            side = brightness(out, second, x, 320)
            assert 120 < side < 210 if has_sides else side > 230


def test_the_square_is_not_bigger_than_full_hd_is_long():
    big = framed_merge_service.Clip("big", 2160, 3840, 60, 5.0, True)
    small = framed_merge_service.Clip("small", 1280, 720, 30, 5.0, True)
    assert framed_merge_service.frame_size([small, big], SQUARE) == (1920, 1920)
    assert framed_merge_service.frame_size([small], SQUARE) == (1280, 1280)


def test_the_bitrate_follows_the_sources(monkeypatch):
    rates = {"small": 4_000_000, "big": 12_000_000}
    monkeypatch.setattr(framed_merge_service, "get_source_streams", lambda path: (rates.get(path, 0), []))
    small = framed_merge_service.Clip("small", 1920, 1080, 30, 5.0, True)
    big = framed_merge_service.Clip("big", 2160, 3840, 60, 5.0, True)
    unknown = framed_merge_service.Clip("unknown", 1920, 1080, 30, 5.0, True)
    cmd = framed_merge_service.build_command([small, big], "out.mp4", False)
    assert cmd[cmd.index("-b:v") + 1] == "4000000" and "-crf" not in cmd and cmd[cmd.index("-r") + 1] == "60"
    cmd = framed_merge_service.build_command([big, small], "out.mp4", True)
    assert cmd[cmd.index("-b:v") + 1] == "12000000" and "-cq" not in cmd
    assert "-crf" in framed_merge_service.build_command([unknown], "out.mp4", False)


def test_the_first_video_gives_the_frame_and_the_sound_can_be_left_out(app, tmp_path):
    paths = [clip(tmp_path / "p.mp4", "320x180", turn="90"), clip(tmp_path / "w.mp4", "320x180")]
    out = tmp_path / "out.mp4"
    assert join(paths, out, discard_audio=True)[1] == []
    found = streams(out)
    assert (found["video"]["width"], found["video"]["height"]) == (180, 320) and "audio" not in found
    assert brightness(out, 3, 90, 10) < 20 and brightness(out, 3, 90, 160) > 230


def test_an_unreadable_file_is_an_error(app, tmp_path):
    bad = tmp_path / "bad.mp4"
    bad.write_text("no video")
    done, errors, _percents = join([clip(tmp_path / "w.mp4", "320x180"), str(bad)], tmp_path / "out.mp4")
    assert done == [] and "bad.mp4" in errors[0] and not (tmp_path / "out.mp4").exists()


@pytest.fixture
def answers(monkeypatch):
    """Clicks the button with this text in the notice, and keeps what was shown."""
    state = {"click": None, "text": None, "default": None, "plain_confirm": 0}

    def show(box):
        state["text"] = box.text() + "\n" + box.informativeText()
        state["default"] = box.buttonRole(box.defaultButton())
        button = next(b for b in box.buttons() if b.text() == state["click"])
        monkeypatch.setattr(QMessageBox, "clickedButton", lambda _box: button)

    def confirm(_dialog):
        state["plain_confirm"] += 1
        return QDialog.DialogCode.Rejected
    monkeypatch.setattr(QMessageBox, "exec", show)
    monkeypatch.setattr(merge_dialog.MergeConfirmDialog, "exec", confirm)
    return state


def test_the_notice_names_the_files_and_going_back_joins_nothing(app, tmp_path, answers):
    dialog = MergeListDialogV2()
    dialog.add_paths([clip(tmp_path / "wide.mp4", "320x180"), clip(tmp_path / "phone.mp4", "320x180", turn="90")])
    answers["click"] = "Back to the list"
    dialog.open_confirm()
    assert "wide.mp4" in answers["text"] and "phone.mp4" in answers["text"]
    assert answers["default"] == QMessageBox.ButtonRole.RejectRole
    assert dialog.result() != QDialog.DialogCode.Accepted and not dialog.framing and answers["plain_confirm"] == 0

    for text, framing in (("Add black bars and join", BLACK), ("Blur the sides and join", SQUARE)):
        answers["click"] = text
        dialog.open_confirm()
        assert dialog.result() == QDialog.DialogCode.Accepted and dialog.framing == framing
        assert "wide_Merged_" in dialog.output_path and dialog.output_path.endswith(".mp4")


def test_a_frame_chosen_in_the_list_needs_no_notice(app, tmp_path, answers):
    """12252026 Also for videos of one direction, such as 16:9 with 4:3."""
    dialog = MergeListDialogV2()
    dialog.add_paths([clip(tmp_path / "a.mp4", "320x180"), clip(tmp_path / "b.mp4", "320x240")])
    dialog.cb_framing.setCurrentIndex(dialog.cb_framing.findData(SQUARE))
    dialog.open_confirm()
    assert dialog.result() == QDialog.DialogCode.Accepted and dialog.framing == SQUARE and dialog.output_path
    assert answers["text"] is None and answers["plain_confirm"] == 0


def test_videos_of_one_direction_go_the_usual_way(app, tmp_path, answers):
    dialog = MergeListDialogV2()
    dialog.add_paths([clip(tmp_path / "a.mp4", "320x180"), clip(tmp_path / "b.mp4", "320x180")])
    dialog.open_confirm()
    assert answers["text"] is None and answers["plain_confirm"] == 1 and not dialog.framing
