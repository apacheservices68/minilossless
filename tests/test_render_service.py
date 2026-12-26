# Author: Banh Vinh (@apacheservices68)
"""12262026 Render: every edit in one FFmpeg run. The blur must not be worse than the export of its own page."""
import os
import subprocess
from fractions import Fraction
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest
from PyQt6.QtGui import QColor, QImage

from app.ai import pipeline
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.services import ffmpeg_service, keyframe_service as kf, render_service as render, render_worker
from app.services.color_service import ColorOptions
from app.services.export_options import H265, ExportOptions
from app.services.face_follow_service import Sample
from app.services.speed_service import SpeedOptions
from app.services.subtitle_service import SubtitleLine, SubtitleOptions, SubtitleStyle
from tests.helpers import needs_ffmpeg

pytestmark = [needs_ffmpeg, pytest.mark.usefixtures("app")]
SIZE, FPS, SECONDS = (320, 180), 10, 3
FACE = (110, 50, 80, 80)
WHOLE = render.Geometry(SIZE)
BLUR = dict(face_blur_enabled=True, face_blur_pct=0.0, face_blur_type="Square", face_blur_image_path=None,
            face_blur_style="Gaussian", face_blur_strength=25, bg_blur_enabled=False, bg_blur_strength=15)


def make_video(path, picture=f"testsrc2=s=320x180:r={FPS}:d={SECONDS}", extra=()):
    """The left tone of a stereo sound is high in second 1, so a wrong cut of the sound is heard."""
    sound = f"aevalsrc='if(between(t,1,2),0.5*sin(2*PI*2000*t),0.1*sin(2*PI*300*t))':s=48000:d={SECONDS}"
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", picture, "-f", "lavfi", "-i", sound,
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-c:a", "aac", *extra, str(path)], check=True)
    return str(path)


@pytest.fixture
def source(tmp_path):
    return make_video(tmp_path / "in.mp4")


@pytest.fixture(params=[False, pytest.param(True, id="gpu")])
def gpu(request, monkeypatch):
    if request.param and not render_worker.check_cuda_support():
        pytest.skip("no NVIDIA encoder")
    monkeypatch.setattr(render_worker, "check_cuda_support", lambda: request.param)


@pytest.fixture
def cpu(monkeypatch):
    monkeypatch.setattr(render_worker, "check_cuda_support", lambda: False)


def run(source, output, geometry=WHOLE, **edits):
    worker = render_worker.RenderWorker(render.RenderPlan(source, str(output), geometry, **edits))
    results = []
    worker.finished_signal.connect(lambda *result: results.append(result))
    worker.run()
    success, message = results[0]
    assert success, message
    return str(output)


def frames(path):
    result, capture = [], cv2.VideoCapture(path)
    while (answer := capture.read())[0]:
        result.append(answer[1])
    return result


def sound(path):
    raw = subprocess.run([get_ffmpeg_path(), "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "48000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def loud(samples, start, end):
    return float(abs(samples[int(start * 48000):int(end * 48000)]).mean())


def codecs(path):
    return {s["codec_type"]: s for s in ffmpeg_service.get_video_info(path)["streams"]}


def watermark(size, rect=(10, 10, 40, 30)):
    image = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    for x in range(rect[0], rect[0] + rect[2]):
        for y in range(rect[1], rect[1] + rect[3]):
            image.setPixelColor(x, y, QColor("red"))
    return image


def is_red(pixel):
    blue, green, red = (int(value) for value in pixel)
    return red > 180 and green < 90 and blue < 90


# ---- geometry ----
@pytest.mark.parametrize("rotation", ["", *render.ROTATIONS])
def test_a_point_goes_where_ffmpeg_puts_it(tmp_path, cpu, rotation):
    dot = "color=black:s=320x180:r=10:d=0.5,drawbox=x=100:y=60:w=8:h=8:c=white:t=fill"
    geometry = render.Geometry(SIZE, (40, 20, 200, 120), (640, 180), rotation)
    output = run(make_video(tmp_path / "dot.mp4", dot), tmp_path / "out.mp4", geometry)
    picture = frames(output)[0].max(axis=2)
    assert picture.shape[::-1] == geometry.output == ((120, 400) if rotation in render.QUARTER_TURNS else (400, 120))
    ys, xs = np.nonzero(picture > 128)
    x, y = geometry.turn(104, 64)
    assert abs(xs.mean() + 0.5 - x * geometry.scale[0]) < 1.5
    assert abs(ys.mean() + 0.5 - y * geometry.scale[1]) < 1.5


def test_the_segments_become_frames_without_overlaps():
    info = render.SourceInfo(Fraction(10), 3.0, 3.0, {}, 0, [])
    assert render.frame_ranges([(2, 9), (0.5, 1), (0.9, 1.2)], info) == [(5, 12), (20, 30)]
    with pytest.raises(ValueError):
        render.frame_ranges([(5, 6)], info)


# ---- the blur ----
def fake_face(monkeypatch):
    for module in (ffmpeg_service, render_worker):
        monkeypatch.setattr(module, "get_face_detector", lambda: object())
    monkeypatch.setattr(pipeline, "detect_faces", lambda _detector, _frame: [FACE])


def psnr(first, second):
    return 10 * np.log10(255 ** 2 / max(1e-9, ((first.astype(float) - second) ** 2).mean()))


@pytest.mark.parametrize("shape, style, tilt", [
    ("Square", "Gaussian", 0), ("Square", "Pixel", 0), ("Square", "Box", 0), ("Square", "Blackout", 0),
    ("Ellipse", "Gaussian", 0), ("Ellipse", "Pixel", 25), ("Ellipse", "Blackout", 0), ("Square", "Gaussian", 25),
    ("Image", "Gaussian", 0)])
def test_the_blur_is_as_good_as_the_one_of_its_page(tmp_path, monkeypatch, gpu, source, shape, style, tilt):
    class Detector:
        last_angles = [tilt]
    for module in (ffmpeg_service, render_worker):
        monkeypatch.setattr(module, "get_face_detector", Detector)
    monkeypatch.setattr(pipeline, "detect_faces", lambda _detector, _frame: [FACE])
    monkeypatch.setattr(ffmpeg_service, "get_origin_bitrate", lambda _path: 4_000_000)
    monkeypatch.setattr(render, "get_source_streams", lambda _path: (4_000_000, ["aac"]))
    options = {**BLUR, "face_blur_type": shape, "face_blur_style": style}
    if shape == "Image":
        options["face_blur_image_path"] = str(tmp_path / "face.png")
        cv2.imwrite(options["face_blur_image_path"], np.full((40, 40, 4), (30, 160, 60, 255), np.uint8))
    signals = MagicMock()
    page = str(tmp_path / "page.mp4")
    ffmpeg_service.process_video_ai(input_video_path=source, output_video_path=page, signals=signals,
                                    use_cuda=render_worker.check_cuda_support(), **options)
    assert signals.finished.emit.call_args[0][0]
    rendered = run(source, tmp_path / "render.mp4", filters=options)

    before = frames(source)
    x, y, w, h = FACE
    area = np.s_[y:y + h, x:x + w]
    tool = pipeline.AIPipeline(detector=Detector(), segmenter=None)
    wanted = [tool.process_frame(frame=frame, **options) for frame in before]
    ours, theirs = frames(rendered), frames(page)
    assert len(ours) == len(before) == len(theirs)
    in_ours = np.mean([psnr(a[area], b[area]) for a, b in zip(ours, wanted)])
    in_theirs = np.mean([psnr(a[area], b[area]) for a, b in zip(theirs, wanted)])
    print(f"{shape} {style} {tilt}: render {in_ours:.1f} dB, page {in_theirs:.1f} dB")
    assert in_ours > in_theirs - 1.5, (in_ours, in_theirs)
    # Nothing of the face comes back
    assert np.mean([abs(a[area].astype(float) - b[area]).mean() for a, b in zip(ours, wanted)]) < 6
    outside = np.s_[:, :x - 16]
    assert np.mean([psnr(a[outside], b[outside]) for a, b in zip(ours, before)]) > 35


def test_the_background_blur(tmp_path, monkeypatch, cpu, source):
    """Nearly the whole picture changes; the person in the middle stays as it was."""
    class Segmenter:
        def segment(self, image):
            mask = np.ones((image.height, image.width), np.uint8)
            mask[:, image.width // 3:image.width * 2 // 3] = 0
            result = MagicMock()
            result.category_mask.numpy_view = lambda: mask
            return result
    monkeypatch.setattr(render_worker, "get_selfie_segmenter", Segmenter)
    options = {**BLUR, "face_blur_enabled": False, "bg_blur_enabled": True}
    before = frames(source)
    after = frames(run(source, tmp_path / "out.mp4", filters=options))
    tool = pipeline.AIPipeline(detector=None, segmenter=Segmenter())
    wanted = [tool.process_frame(frame=frame, **options) for frame in before]
    assert abs(before[3].astype(float) - wanted[3]).mean() > 5
    assert np.mean([psnr(a, b) for a, b in zip(after, wanted)]) > 30


# ---- the order and the parts together ----
def everything():
    geometry = render.Geometry(SIZE, (40, 20, 200, 120), (640, 360), "Rotate 90°")
    text = kf.new_text_layer(0, 60, 60, {**kf.TEXT_STATIC_DEFAULTS, "text": "Key"})
    kf.set_keyframe(text, 2, {**text.keyframes[0].values, "x": 100})
    return dict(
        geometry=geometry, watermark=watermark(geometry.output), filters=BLUR,
        layers=[text, kf.new_pixelate_layer(0, (50, 30, 40, 40)), kf.new_pixelate_layer(0, (150, 80, 30, 30), 8, 8)],
        subtitles=SubtitleOptions([SubtitleLine(0, 3, "Xin chào")], SubtitleStyle()),
        mute={"segments": [{"start": 0.2, "end": 0.4}], "replace_beep": True}, volume=-3.0,
        segments=[(0, 1), (2, 3)], speed=SpeedOptions(2.0), color=ColorOptions(brightness=5, fade_out=0.2))


def test_all_edits_at_once(tmp_path, monkeypatch, gpu, source):
    fake_face(monkeypatch)
    output = run(source, tmp_path / "out.mp4", options=ExportOptions("medium", H265, 0), **everything())
    streams = codecs(output)
    assert streams["video"]["codec_name"] == "hevc" and streams["video"]["color_space"] == "bt709"
    assert (streams["video"]["width"], streams["video"]["height"]) == (240, 400)
    pictures = frames(output)
    assert abs(len(pictures) / eval(streams["video"]["r_frame_rate"]) - 1.0) < 0.11
    assert abs(len(sound(output)) / 48000 - 1.0) < 0.08
    assert is_red(pictures[1][25, 30])
    assert os.listdir(tmp_path).count("out.mp4") == 1 and not [n for n in os.listdir(tmp_path) if "rendering" in n]


def test_the_cut_takes_the_same_moment_out_of_picture_and_sound(tmp_path, gpu, source):
    output = run(source, tmp_path / "out.mp4", segments=[(0.5, 1.5), (2.5, 3)], options=ExportOptions("high"))
    before, after = frames(source), frames(output)
    assert len(after) == 15
    for index, first in ((0, 5), (9, 14), (10, 25), (14, 29)):
        distances = [abs(after[index].astype(float) - frame).mean() for frame in before]
        assert int(np.argmin(distances)) == first
    samples = sound(output)
    assert abs(len(samples) / 48000 - 1.5) < 0.05
    assert loud(samples, 0.05, 0.45) < 0.1 < 0.25 < loud(samples, 0.55, 0.95) and loud(samples, 1.05, 1.45) < 0.1


def test_keyframed_layers_are_drawn_at_their_time_and_place(tmp_path, cpu, source):
    area = kf.new_pixelate_layer(0, (40, 40, 80, 80), 40, 40)
    area.start, area.end = 1.0, 2.0
    output = run(source, tmp_path / "out.mp4", layers=[area])
    before, after = frames(source), frames(output)
    inside, beside = np.s_[50:110, 50:110], np.s_[50:110, 200:300]
    for index in (5, 15, 25):
        changed = abs(before[index].astype(float) - after[index])
        assert (changed[inside].mean() > 15) == (index == 15)
        assert changed[beside].mean() < 5


def test_a_watermark_stays_upright_at_the_final_size(tmp_path, cpu):
    source = make_video(tmp_path / "in.mp4", "color=gray:s=320x180:r=10:d=1")
    geometry = render.Geometry(SIZE, None, None, "Rotate 90°")
    picture = frames(run(source, tmp_path / "out.mp4", geometry, watermark=watermark(geometry.output)))[3]
    assert picture.shape[:2] == (320, 180)
    assert is_red(picture[25, 45]) and not is_red(picture[45, 25])


def test_a_crop_that_follows_a_face_takes_the_texts_along(tmp_path, cpu, source):
    class Camera:
        size = (100, 100)

        def moves(self, _fps):
            return [(0.0, 0, 0), (0.95, 40, 20)]
    geometry = render.Geometry(SIZE, (0, 0, 100, 100))
    pictures = frames(run(source, tmp_path / "out.mp4", geometry, camera=Camera(), watermark=watermark(SIZE, (50, 40, 20, 20))))
    assert is_red(pictures[5][50, 60]) and is_red(pictures[15][30, 20])


def test_hundreds_of_segments_fit_in_a_windows_command(tmp_path, monkeypatch, cpu):
    clip = make_video(tmp_path / "in.mp4", "testsrc2=s=320x180:r=100:d=9")
    lengths, real = [], render_worker.subprocess.Popen

    class Popen(real):
        def __init__(self, cmd, *args, **kwargs):
            lengths.append(len(subprocess.list2cmdline(cmd)))
            super().__init__(cmd, *args, **kwargs)
    monkeypatch.setattr(render_worker.subprocess, "Popen", Popen)
    segments = [(i * 0.03, i * 0.03 + 0.02) for i in range(300)]
    mute = {"segments": [{"start": start, "end": start + 0.01} for start, _end in segments]}
    output = run(clip, tmp_path / "Đầu ra.mp4", segments=segments, mute=mute, options=ExportOptions("high"))
    assert max(lengths) < 32767
    assert len(frames(output)) == 600


# ---- sound, and what is left alone ----
@pytest.mark.parametrize("segments", [[(0, 1)], [(0, 1), (2, 3)]])
@pytest.mark.parametrize("audio", [True, False])
def test_only_a_cut_does_not_encode(tmp_path, monkeypatch, segments, audio):
    monkeypatch.setattr(render, "build_command", None)
    clip = make_video(tmp_path / "in.mp4", extra=("-g", "10", "-bf", "0"))
    before, after = frames(clip), frames(run(clip, tmp_path / "out.mp4", segments=segments, audio=audio))
    assert abs(len(after) - 10 * len(segments)) <= len(segments)
    assert all((a == b).all() for a, b in zip(after[:10], before))
    assert ("audio" in codecs(str(tmp_path / "out.mp4"))) == audio
    assert sorted(os.listdir(tmp_path)) == ["in.mp4", "out.mp4"]


def test_only_the_sound_changes_when_only_the_sound_is_edited(tmp_path, cpu, source):
    output = run(source, tmp_path / "out.mp4", mute={"segments": [{"start": 1.0, "end": 2.0}]})
    assert all((a == b).all() for a, b in zip(frames(source), frames(output)))  # the picture is copied
    samples = sound(output)
    assert loud(samples, 1.1, 1.9) < 0.001 < loud(samples, 0.1, 0.9)


def test_the_sound_is_copied_when_only_the_picture_changes(tmp_path, cpu, source):
    output = run(source, tmp_path / "out.mp4", render.Geometry(SIZE, (0, 0, 100, 100)))
    assert (sound(output)[:96000] == sound(source)[:96000]).all()


@pytest.mark.parametrize("edits", [{"audio": False}, {"mute": {"mute_all": True, "segments": []}}])
def test_no_sound(tmp_path, cpu, source, edits):
    assert "audio" not in codecs(run(source, tmp_path / "out.mp4", segments=[(0, 1)], **edits))


def test_a_video_without_sound(tmp_path, cpu, source):
    silent = str(tmp_path / "silent.mp4")
    subprocess.run([get_ffmpeg_path(), "-v", "error", "-i", source, "-an", "-c", "copy", silent], check=True)
    output = run(silent, tmp_path / "out.mp4", segments=[(0, 1)], speed=SpeedOptions(0.5), volume=3.0)
    assert list(codecs(output)) == ["video"] and abs(float(codecs(output)["video"]["duration"]) - 2) < 0.11


@pytest.mark.parametrize("extension", [".mkv", ".mov"])
def test_other_files(tmp_path, monkeypatch, gpu, extension):
    fake_face(monkeypatch)
    clip = make_video(tmp_path / f"in{extension}", f"testsrc2=s=320x180:r=30000/1001:d={SECONDS}")
    output = run(clip, tmp_path / f"out{extension}", filters=BLUR, segments=[(1, 2)])
    assert len(frames(output)) == 30 and codecs(output)["video"]["r_frame_rate"] == "30000/1001"


def test_a_phone_video_with_an_uneven_rate_keeps_picture_and_sound_together(tmp_path, monkeypatch, cpu):
    """Every third frame is missing in the middle; the blur still falls on its own frame."""
    fake_face(monkeypatch)
    clip = make_video(tmp_path / "in.mp4", f"testsrc2=s=320x180:r=30:d={SECONDS},select='not(between(t,1,2)*eq(mod(n,3),0))'",
                      ("-fps_mode", "vfr"))
    output = run(clip, tmp_path / "out.mp4", filters=BLUR)
    streams = codecs(output)
    assert abs(float(streams["video"]["duration"]) - SECONDS) < 0.07 and streams["video"]["r_frame_rate"] == "30/1"
    x, y, w, h = FACE
    rest = np.s_[:, :x - 16]
    steady = subprocess.run([get_ffmpeg_path(), "-v", "error", "-i", clip, "-vf", "fps=30:start_time=0", "-f", "rawvideo",
                             "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    steady = np.frombuffer(steady, np.uint8).reshape(-1, 180, 320, 3)
    pictures = frames(output)
    assert abs(len(pictures) - len(steady)) <= 1
    assert all(abs(a[rest].astype(float) - b[rest]).mean() < 5 for a, b in zip(pictures, steady))


# ---- when it goes wrong ----
def test_an_older_file_survives_a_failure_and_a_cancel(tmp_path, monkeypatch, cpu, source):
    output = tmp_path / "out.mp4"
    output.write_bytes(b"older")
    for cancel in (False, True):
        worker = render_worker.RenderWorker(render.RenderPlan(source, str(output), WHOLE, filters=BLUR))
        fake_face(monkeypatch)
        real = render.build_command
        if cancel:
            monkeypatch.setattr(render_worker.render_painter, "blur_cutout", lambda *_args: worker.cancel())
        else:
            monkeypatch.setattr(render, "build_command", lambda *args: [*real(*args)[:-1], "-bad_option", "1", args[3]])
        results = []
        worker.finished_signal.connect(lambda *result: results.append(result))
        worker.run()
        monkeypatch.undo()
        monkeypatch.setattr(render_worker, "check_cuda_support", lambda: False)
        assert results[0][0] is False and len(results) == 1
        assert output.read_bytes() == b"older" and sorted(os.listdir(tmp_path)) == ["in.mp4", "out.mp4"]
