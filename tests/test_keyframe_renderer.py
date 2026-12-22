# Author: Banh Vinh (@apacheservices68)
"""FrameRenderer: layers drawn at a moment, the same on any thread, matching the preview items."""
import threading

import pytest
from PyQt6.QtGui import QColor, QImage

from app.services import keyframe_renderer as renderer
from app.services import keyframe_service as kf

W, H = 320, 180


@pytest.fixture
def logo(tmp_path):
    image = QImage(40, 20, QImage.Format.Format_ARGB32)
    image.fill(QColor("#ff0000"))
    path = tmp_path / "logo.png"
    image.save(str(path))
    return str(path)


def alpha_box(image):
    """Bounding box (left, top, right, bottom) of the non transparent pixels, or None."""
    xs, ys = [], []
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > 0:
                xs.append(x)
                ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def moving_text():
    layer = kf.new_text_layer(0, 10, 10, {"text": "Hi"}, font_size=30)
    kf.set_keyframe(layer, 10, {"x": 200, "y": 100})
    return layer


def test_text_moves_between_keyframes(app):
    layer = moving_text()
    frames = renderer.FrameRenderer([layer], W, H)
    first, last = alpha_box(frames.render(0)), alpha_box(frames.render(10))
    middle = alpha_box(frames.render(5))
    assert first[0] < middle[0] < last[0] and first[1] < middle[1] < last[1]
    assert last[0] >= 190  # near x=200 once it has arrived


def test_picture_follows_its_corners_and_opacity(app, logo):
    layer = kf.new_image_layer(0, logo, [10, 10, 50, 10, 50, 30, 10, 30])
    kf.set_keyframe(layer, 10, {**{f"q{i}": v for i, v in enumerate([110, 10, 150, 10, 150, 30, 110, 30])},
                                "opacity": 0.5})
    frames = renderer.FrameRenderer([layer], W, H)
    start, end = frames.render(0), frames.render(10)
    assert alpha_box(start)[0] == pytest.approx(10, abs=2) and alpha_box(end)[0] == pytest.approx(110, abs=2)
    assert start.pixelColor(20, 20).alpha() == 255 and 120 <= end.pixelColor(120, 20).alpha() <= 135
    assert start.pixelColor(20, 20).red() == 255


def test_layer_outside_its_window_is_not_drawn(app):
    layer = kf.new_text_layer(2, 10, 10, {"text": "Hi"}, font_size=30)
    layer.end = 4
    frames = renderer.FrameRenderer([layer], W, H)
    assert alpha_box(frames.render(1)) is None and alpha_box(frames.render(3)) is not None
    assert alpha_box(frames.render(4)) is None


def test_missing_picture_is_reported_and_skipped(app):
    gone = kf.new_image_layer(0, "/no/such/file.png", [0, 0, 10, 0, 10, 10, 0, 10])
    text = kf.new_text_layer(0, 5, 5, {"text": "ok"}, font_size=20)
    frames = renderer.FrameRenderer([gone, text], W, H)
    assert [layer.id for layer in frames.missing()] == [gone.id]
    assert alpha_box(frames.render(0)) is not None  # the text still draws


def test_later_layers_are_on_top(app, logo):
    bottom = kf.new_image_layer(0, logo, [0, 0, 40, 0, 40, 20, 0, 20])
    top = kf.new_text_layer(0, 0, 0, {"text": "HHHHHH", "color": "#00ff00", "border": 0}, font_size=40)
    image = renderer.FrameRenderer([bottom, top], W, H).render(0)
    reds = sum(image.pixelColor(x, y).red() > 200 and image.pixelColor(x, y).green() < 50
               for x in range(40) for y in range(20))
    greens = sum(image.pixelColor(x, y).green() > 200 for x in range(40) for y in range(20))
    assert reds > 0 and greens > 0


def test_a_worker_thread_draws_exactly_what_the_main_thread_draws(app, logo):
    """The risk behind the export design: the items must be usable outside the UI thread."""
    layers = [kf.new_image_layer(0, logo, [10, 10, 60, 10, 60, 40, 10, 40]), moving_text()]
    main = renderer.to_bgra_bytes(renderer.FrameRenderer(layers, W, H).render(4))
    result, errors = [], []

    def work():
        try:
            result.append(renderer.to_bgra_bytes(renderer.FrameRenderer(layers, W, H).render(4)))
        except BaseException as error:  # a crash would show here
            errors.append(error)

    thread = threading.Thread(target=work)
    thread.start()
    thread.join(30)
    assert not errors and result and result[0] == main


def test_many_frames_in_a_worker_thread_stay_stable(app, logo):
    layers = [kf.new_image_layer(0, logo, [10, 10, 60, 10, 60, 40, 10, 40]), moving_text()]
    kf.set_keyframe(layers[0], 10, {"q0": 100, "q1": 100, "q2": 160, "q3": 100})
    errors, sizes = [], []

    def work():
        try:
            frames = renderer.FrameRenderer(layers, W, H)
            for index in range(60):
                sizes.append(len(renderer.to_bgra_bytes(frames.render(index / 6))))
        except BaseException as error:
            errors.append(error)

    thread = threading.Thread(target=work)
    thread.start()
    thread.join(60)
    assert not errors and sizes == [W * H * 4] * 60


def test_bgra_bytes_are_straight_alpha(app):
    layer = kf.new_text_layer(0, 0, 0, {"text": "I", "color": "#ff0000", "border": 0}, font_size=60)
    layer.keyframes[0].values["opacity"] = 0.5
    image = renderer.FrameRenderer([layer], W, H).render(0)
    data = renderer.to_bgra_bytes(image)
    assert len(data) == W * H * 4
    solid = [(data[i], data[i + 1], data[i + 2], data[i + 3]) for i in range(0, len(data), 4) if data[i + 3] > 100]
    assert solid and all(b < 5 and g < 5 and r > 240 for b, g, r, a in solid)  # not darkened by the alpha


def test_masks_are_white_where_the_area_is_and_black_when_it_is_hidden(app):
    area = kf.new_pixelate_layer(0, (10, 20, 50, 30), 8, 8)
    kf.set_keyframe(area, 10, {"x": 110})
    area.end = 8
    frames = renderer.FrameRenderer([area], W, H)
    assert frames.missing() == [] and len(frames.masks(0)) == W * H * 4

    def white(data, x, y):
        return data[(y * W + x) * 4] == 255

    start = frames.masks(0)
    assert white(start, 10, 20) and white(start, 59, 49) and not white(start, 60, 20) and not white(start, 9, 20)
    middle = frames.masks(5)  # halfway: x = 60
    assert white(middle, 60, 20) and not white(middle, 20, 20)
    assert not any(frames.masks(9)[::4][:2000])  # past its end: all black
    assert frames.render(0).pixelColor(30, 30).alpha() == 0  # nothing drawn on the overlay


def test_the_mask_turns_like_the_frame_on_the_preview(app):
    # 12222026
    import numpy as np
    from PyQt6.QtCore import QPointF
    area = kf.new_pixelate_layer(0, (60, 60, 80, 20), 8, 8)
    kf.set_keyframe(area, 0, {"angle": 30})
    mask = np.frombuffer(renderer.FrameRenderer([area], W, H).masks(0), np.uint8).reshape(H, W, 4)[:, :, 0]
    item = renderer.make_item(area)
    renderer.apply_values(area, item, area.keyframes[0].values)
    for x, y, inside in ((3, 10, True), (77, 10, True), (40, 3, True), (-4, 10, False), (84, 10, False), (40, 25, False)):
        point = item.mapToScene(QPointF(x, y))
        assert (mask[int(point.y()), int(point.x())] == 255) == inside, (x, y)
    assert (mask > 127).sum() == pytest.approx(80 * 20, rel=0.03)
