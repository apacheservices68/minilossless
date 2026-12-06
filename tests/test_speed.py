# Author: Banh Vinh (@apacheservices68)
"""Speed up / slow down: command building, real encodes and the control block."""
import json
import subprocess
from fractions import Fraction

import pytest

from app.core.ffmpeg_resolver import get_ffmpeg_path, get_ffprobe_path
from app.services import speed_service as svc
from app.services.speed_worker import SpeedWorker
from tests.helpers import needs_ffmpeg, wait_until


def info(duration=10.0, fps=30, audio=True, audio_duration=None):
    return svc.MediaInfo(duration, Fraction(fps), audio, duration if audio_duration is None else audio_duration)


# ---- pure functions ----
def test_atempo_chain_stays_in_range():
    assert svc.atempo_chain(1.5) == "atempo=1.5"
    assert svc.atempo_chain(10) == "atempo=2,atempo=2,atempo=2,atempo=1.25"
    assert svc.atempo_chain(0.1) == "atempo=0.5,atempo=0.5,atempo=0.5,atempo=0.8"
    for factor in (0.1, 0.3, 0.7, 1.1, 3.3, 10):
        product = 1.0
        for step in svc.atempo_chain(factor).split(","):
            value = float(step.split("=")[1])
            assert 0.5 <= value <= 2.0
            product *= value
        assert product == pytest.approx(factor, rel=1e-4)


def test_auto_fps_is_proportional_and_clamped():
    assert svc.auto_fps(60, 0.5) == 30
    assert svc.auto_fps(30, 2) == 60
    assert svc.auto_fps(60, 4) == 60       # capped
    assert svc.auto_fps(30, 0.1) == 3
    assert svc.auto_fps(5, 0.1) == 1       # floor


def test_output_fps_manual_wins():
    options = svc.SpeedOptions(2.0, fps_mode=svc.FPS_MANUAL, manual_fps=24)
    assert svc.output_fps(info(), options) == 24
    assert svc.output_fps(info(fps=20), svc.SpeedOptions(2.0)) == 40


def test_auto_fps_stays_an_exact_fraction():
    # 23.976 x 0.7 must not become 16.783217: that value gave a broken mp4 (wrong time, no audio)
    fps = svc.auto_fps(Fraction(24000, 1001), 0.7)
    assert fps == Fraction(2400, 143) and fps.denominator <= 1001


def test_track_timescale_is_a_multiple_of_the_numerator_and_not_huge():
    for fps in (Fraction(2400, 143), Fraction(40), Fraction(15), Fraction(60), Fraction(60060, 1001)):
        scale = svc.track_timescale(fps)
        assert scale % fps.numerator == 0 and 10000 <= scale < 200000


def test_speed_label_has_no_dot():
    assert [svc.speed_label(v) for v in (1.5, 1.55, 2, 0.05 + 0.65, 10)] == ["1_5", "1_55", "2_0", "0_7", "10_0"]


def test_output_names_have_no_dot_and_never_overwrite(tmp_path):
    video = str(tmp_path / "clip.mkv")
    assert svc.output_path(video, 1.5).endswith("clip_speed1_5x.mp4")
    assert svc.output_path(video, 0.5).endswith("clip_slow0_5x.mp4")
    (tmp_path / "clip_speed1_5x.mp4").write_text("x")
    assert svc.output_path(video, 1.5).endswith("clip_speed1_5x_2.mp4")


def test_cpu_and_gpu_commands():
    options = svc.SpeedOptions(2.0)
    cpu = svc.build_command("in.mp4", "out.mp4", options, info(), False)
    gpu = svc.build_command("in.mp4", "out.mp4", options, info(), True)
    assert "libx264" in cpu and "-hwaccel" not in cpu
    assert "h264_nvenc" in gpu and gpu[gpu.index("-hwaccel") + 1] == "cuda"
    assert "setpts=PTS/2,fps=60/1" in cpu[cpu.index("-vf") + 1]


def test_gpu_fractional_fps_has_no_b_frames_but_integer_fps_keeps_them():
    fractional = svc.build_command("i", "o", svc.SpeedOptions(0.7), info(fps=Fraction(24000, 1001)), True)
    assert fractional[fractional.index("-bf") + 1] == "0"
    integer = svc.build_command("i", "o", svc.SpeedOptions(2.0), info(fps=30), True)
    assert "-bf" not in integer
    cpu = svc.build_command("i", "o", svc.SpeedOptions(0.7), info(fps=Fraction(24000, 1001)), False)
    assert "-bf" not in cpu


def test_audio_follows_video_by_default():
    cmd = svc.build_command("in.mp4", "o.mp4", svc.SpeedOptions(1.5), info(), False)
    assert cmd[cmd.index("-af") + 1] == "atempo=1.5"


def test_separate_audio_speed_and_loop_when_short():
    # video 10s at x2 -> 5s; audio 10s at x0.5 -> 20s (cut by -t); audio at x4 -> 2.5s (looped)
    longer = svc.build_command("i", "o", svc.SpeedOptions(2.0, audio_speed=0.5), info(), False)
    assert "aloop" not in longer[longer.index("-af") + 1] and longer[longer.index("-t") + 1] == "5.000"
    shorter = svc.build_command("i", "o", svc.SpeedOptions(2.0, audio_speed=4.0), info(), False)
    assert "aloop" in shorter[shorter.index("-af") + 1]


def test_no_audio_means_no_audio_arguments():
    cmd = svc.build_command("i", "o", svc.SpeedOptions(2.0), info(audio=False), False)
    assert "-af" not in cmd and "-map" in cmd and "0:a:0" not in cmd


def test_speed_of_one_is_rejected():
    with pytest.raises(ValueError):
        svc.build_command("i", "o", svc.SpeedOptions(1.0), info(), False)


# ---- real encodes ----
pytestmark_ffmpeg = needs_ffmpeg


def make_clip(path, seconds=4, rate=20, audio=True):
    cmd = [get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", f"testsrc=size=320x180:rate={rate}:duration={seconds}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac"]
    cmd += ["-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "10", str(path)]
    subprocess.run(cmd, capture_output=True, check=True)
    return str(path)


def probe_output(path):
    out = subprocess.run([get_ffprobe_path(), "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format",
                          path], capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio = [s for s in data["streams"] if s["codec_type"] == "audio"]
    num, den = video["avg_frame_rate"].split("/")
    return float(data["format"]["duration"]), float(num) / float(den), bool(audio)


def run_worker(worker):
    done = []
    worker.finished_signal.connect(lambda ok, msg: done.append((ok, msg)))
    worker.start()
    wait_until(lambda: done, timeout=60)
    worker.wait()
    return done[0]


@needs_ffmpeg
def test_speed_up_halves_duration_and_scales_fps(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    ok, output = run_worker(SpeedWorker(clip, svc.SpeedOptions(2.0)))
    assert ok and output.endswith("clip_speed2_0x.mp4")
    duration, fps, has_audio = probe_output(output)
    assert duration == pytest.approx(2.0, abs=0.4) and fps == pytest.approx(40, abs=1) and has_audio


@needs_ffmpeg
def test_slow_down_doubles_duration_and_halves_fps(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    ok, output = run_worker(SpeedWorker(clip, svc.SpeedOptions(0.5)))
    assert ok
    duration, fps, _audio = probe_output(output)
    assert duration == pytest.approx(8.0, abs=0.5) and fps == pytest.approx(10, abs=0.5)


@needs_ffmpeg
def test_unsynced_short_audio_is_looped_to_the_video_length(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4")
    # video x0.5 -> 8s; audio at x1.0 stays 4s and has to be looped
    ok, output = run_worker(SpeedWorker(clip, svc.SpeedOptions(0.5, audio_speed=1.0)))
    assert ok and probe_output(output)[0] == pytest.approx(8.0, abs=0.5)


@needs_ffmpeg
def test_video_without_audio_and_manual_fps(app, tmp_path):
    clip = make_clip(tmp_path / "clip.mp4", audio=False)
    options = svc.SpeedOptions(2.0, fps_mode=svc.FPS_MANUAL, manual_fps=15)
    ok, output = run_worker(SpeedWorker(clip, options))
    assert ok
    duration, fps, has_audio = probe_output(output)
    assert not has_audio and fps == pytest.approx(15, abs=0.5) and duration == pytest.approx(2.0, abs=0.4)


@needs_ffmpeg
def test_gpu_failure_falls_back_to_cpu(app, tmp_path, monkeypatch):
    import app.services.speed_worker as worker_module
    monkeypatch.setattr(worker_module, "check_cuda_support", lambda: True)  # claims a GPU that is not there
    real = svc.build_command
    monkeypatch.setattr(svc, "build_command", lambda *a: _broken_gpu(real, *a))
    clip = make_clip(tmp_path / "clip.mp4")
    messages = []
    worker = SpeedWorker(clip, svc.SpeedOptions(2.0))
    worker.log_signal.connect(messages.append)
    ok, _output = run_worker(worker)
    assert ok and any("CPU" in m for m in messages)


def _broken_gpu(real, video, out, options, media, use_gpu):
    cmd = real(video, out, options, media, False)
    if use_gpu:
        cmd[cmd.index("libx264")] = "no_such_encoder"
    return cmd


@needs_ffmpeg
def test_ntsc_source_gives_sane_timestamps(app, tmp_path):
    # The case that broke: 24000/1001 fps slowed to x0.7 gave a 1/16783217 time base
    clip = tmp_path / "ntsc.mp4"
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24000/1001:duration=3",
                    "-f", "lavfi", "-i", "sine=duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(clip)], capture_output=True, check=True)
    ok, output = run_worker(SpeedWorker(str(clip), svc.SpeedOptions(0.7)))
    assert ok
    data = json.loads(subprocess.run([get_ffprobe_path(), "-v", "quiet", "-print_format", "json", "-show_streams",
                                      "-show_format", output], capture_output=True, text=True).stdout)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    assert int(video["time_base"].split("/")[1]) < 200000
    assert any(s["codec_type"] == "audio" for s in data["streams"])
    assert float(data["format"]["duration"]) == pytest.approx(3.0 / 0.7, abs=0.3)
    check = subprocess.run([get_ffmpeg_path(), "-v", "warning", "-i", output, "-f", "null", "-"],
                           capture_output=True, text=True)
    assert "invalid" not in check.stderr.lower()


@needs_ffmpeg
def test_gpu_output_has_sane_dts_with_fractional_fps(app, tmp_path):
    from app.core.helpers import check_cuda_support
    if not check_cuda_support():
        pytest.skip("no NVENC on this machine")
    clip = tmp_path / "ntsc.mp4"
    subprocess.run([get_ffmpeg_path(), "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24000/1001:duration=3",
                    "-f", "lavfi", "-i", "sine=duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(clip)], capture_output=True, check=True)
    ok, output = run_worker(SpeedWorker(str(clip), svc.SpeedOptions(0.7)))
    assert ok
    first = subprocess.run([get_ffprobe_path(), "-v", "error", "-select_streams", "v", "-show_entries",
                            "packet=dts_time", "-read_intervals", "%+#1", "-of", "csv=p=0", output],
                           capture_output=True, text=True).stdout.split()[0]
    assert float(first) > -1.0  # it was about -25 s before the fix


# ---- control block ----
def test_block_ranges_and_defaults(app):
    from app.ui.components.utils.right_speed_block_widget import RightSpeedBlockWidget
    block = RightSpeedBlockWidget()
    assert (block.video_slider.minimum(), block.video_slider.maximum()) == (22, 200)
    assert block.video_speed() == 1.5 and block.audio_speed() is None
    block.rb_slow.setChecked(True)
    assert (block.video_slider.minimum(), block.video_slider.maximum()) == (2, 20)
    assert block.video_speed() == 0.5
    block.video_slider.setValue(20)
    assert not block.apply_button.isEnabled()  # x1.0 changes nothing


def test_audio_slider_follows_video_until_dragged(app):
    from app.ui.components.utils.right_speed_block_widget import RightSpeedBlockWidget
    block = RightSpeedBlockWidget()
    block.show()
    assert not block.audio_row.isVisible()
    block.chk_audio.setChecked(False)
    assert block.audio_row.isVisible() and block.audio_speed() == 1.5
    block.video_slider.setValue(60)
    assert block.audio_speed() == 3.0            # still following
    block.audio_slider.setValue(40)              # the user drags it
    block.video_slider.setValue(100)
    assert block.audio_speed() == 2.0            # now independent
    block.chk_audio.setChecked(True)
    block.chk_audio.setChecked(False)
    assert block.audio_speed() == 5.0            # follows again after the checkbox is toggled


def test_sliders_move_in_steps_of_0_05(app):
    from app.ui.components.utils.right_speed_block_widget import RightSpeedBlockWidget
    block = RightSpeedBlockWidget()
    block.video_slider.setValue(block.video_slider.value() + 1)
    assert block.video_speed() == 1.55


def test_fps_radios_are_independent_of_mode_radios(app):
    from app.ui.components.utils.right_speed_block_widget import RightSpeedBlockWidget
    block = RightSpeedBlockWidget()
    block.rb_slow.setChecked(True)
    block.rb_fps_manual.setChecked(True)
    assert block.rb_slow.isChecked() and block.spin_fps.isEnabled()
    assert block.options().fps_mode == svc.FPS_MANUAL
