# Author: Banh Vinh (@apacheservices68)
"""Keyframe model: interpolation, holding, editing keyframes, visibility and saved data."""
import json

import pytest

from app.services import keyframe_service as kf

QUAD = [0, 0, 100, 0, 100, 50, 0, 50]


def text_layer(*points):
    """A text layer with keyframes given as (time, x, y)."""
    layer = kf.new_text_layer(points[0][0], points[0][1], points[0][2])
    for time, x, y in points[1:]:
        kf.set_keyframe(layer, time, {"x": x, "y": y})
    return layer


# ---- values ----
def test_linear_between_two_keyframes():
    layer = text_layer((0, 0, 0), (10, 100, 200))
    assert kf.values_at(layer, 5)["x"] == pytest.approx(50)
    assert kf.values_at(layer, 2.5)["y"] == pytest.approx(50)
    assert kf.values_at(layer, 10)["x"] == 100


def test_values_are_held_before_the_first_and_after_the_last_keyframe():
    layer = text_layer((2, 10, 10), (4, 30, 30))
    assert kf.values_at(layer, 0)["x"] == 10 and kf.values_at(layer, 99)["x"] == 30


def test_one_keyframe_means_the_layer_stays_put():
    layer = text_layer((3, 7, 8))
    assert kf.values_at(layer, 0) == kf.values_at(layer, 50) and not kf.is_animated(layer)


def test_three_keyframes_use_the_right_pair():
    layer = text_layer((0, 0, 0), (10, 100, 0), (20, 100, 100))
    assert kf.values_at(layer, 15)["y"] == pytest.approx(50) and kf.values_at(layer, 15)["x"] == 100
    assert kf.is_animated(layer)


def test_picture_corners_and_opacity_are_interpolated():
    layer = kf.new_image_layer(0, "a.png", QUAD)
    kf.set_keyframe(layer, 10, {"q0": 50, "q1": 50, "opacity": 0.0})
    middle = kf.values_at(layer, 5)
    assert middle["q0"] == 25 and middle["q2"] == 100 and middle["opacity"] == pytest.approx(0.5)


# ---- editing ----
def test_set_keyframe_adds_in_time_order_and_updates_in_place():
    layer = text_layer((0, 0, 0), (10, 10, 10))
    kf.set_keyframe(layer, 5, {"x": 99})
    assert [key.time for key in layer.keyframes] == [0, 5, 10]
    assert layer.keyframes[1].values["x"] == 99
    assert layer.keyframes[1].values["y"] == pytest.approx(5)  # the rest comes from the current curve
    kf.set_keyframe(layer, 5.01, {"x": 1})  # close enough to count as the same keyframe
    assert len(layer.keyframes) == 3 and layer.keyframes[1].values["x"] == 1


def test_set_keyframe_clamps_opacity_and_font_size():
    layer = text_layer((0, 0, 0))
    key = kf.set_keyframe(layer, 1, {"opacity": 4, "font_size": -3})
    assert key.values["opacity"] == 1.0 and key.values["font_size"] == kf.MIN_FONT_SIZE


def test_remove_keyframe_keeps_the_layer_and_its_last_keyframe():
    layer = text_layer((0, 0, 0), (10, 10, 10))
    assert kf.remove_keyframe(layer, 10) and len(layer.keyframes) == 1
    assert not kf.remove_keyframe(layer, 0)  # never the last one
    assert not kf.remove_keyframe(layer, 5)  # nothing there


def test_keyframe_at_and_neighbours():
    layer = text_layer((1, 0, 0), (5, 0, 0), (9, 0, 0))
    assert kf.keyframe_at(layer, 5.01).time == 5 and kf.keyframe_at(layer, 6) is None
    assert kf.neighbour_times(layer, 5) == (1, 9)
    assert kf.neighbour_times(layer, 0) == (None, 1) and kf.neighbour_times(layer, 20) == (9, None)


# ---- visibility and signature ----
def test_visibility_window():
    layer = text_layer((2, 0, 0))
    layer.end = 6
    assert not kf.visible_at(layer, 1.9) and kf.visible_at(layer, 2) and kf.visible_at(layer, 5.9)
    assert not kf.visible_at(layer, 6)
    layer.end = None
    assert kf.visible_at(layer, 1000)


def test_signature_is_equal_for_equal_pictures_and_differs_when_something_moves():
    still = text_layer((0, 5, 5))
    moving = text_layer((0, 0, 0), (10, 100, 0))
    assert kf.signature([still], 1) == kf.signature([still], 9)
    assert kf.signature([moving], 1) != kf.signature([moving], 2)
    assert kf.signature([moving], 5) == kf.signature([moving], 5)
    late = text_layer((8, 0, 0))
    assert kf.signature([late], 1) == () and kf.signature([late], 9) != ()


# ---- saved data ----
def test_round_trip_through_json():
    a = text_layer((0, 0, 0), (10, 100, 50))
    a.static["text"] = "Xin chào"
    a.end = 12.5
    b = kf.new_image_layer(3, "/x/logo.png", QUAD, 0.5)
    back = kf.from_data(json.loads(json.dumps(kf.to_data([a, b]))))
    assert [layer.id for layer in back] == [a.id, b.id]
    assert back[0].static["text"] == "Xin chào" and back[0].end == 12.5 and back[1].end is None
    assert kf.values_at(back[0], 5) == kf.values_at(a, 5) and back[1].start == 3
    assert back[1].static["path"] == "/x/logo.png"


@pytest.mark.parametrize("bad", [
    None, "x", 5, {"a": 1}, [None], ["junk"], [{"kind": "video", "static": {}, "keyframes": []}],
    [{"kind": "text", "static": "no", "keyframes": []}],
    [{"kind": "text", "static": {}, "keyframes": []}],
    [{"kind": "text", "static": {}, "keyframes": [{"time": 1, "values": {"x": 1}}]}],  # fields missing
    [{"kind": "text", "static": {}, "keyframes": [{"time": "n", "values": {}}]}],
])
def test_damaged_saved_layers_are_skipped(bad):
    assert kf.from_data(bad) == []


def test_one_bad_keyframe_does_not_lose_the_layer():
    good = kf.to_data([text_layer((0, 1, 2), (5, 3, 4))])
    good[0]["keyframes"].insert(1, {"time": float("nan"), "values": {}})
    good[0]["keyframes"].append({"time": -4, "values": good[0]["keyframes"][0]["values"]})
    layers = kf.from_data(good)
    assert len(layers) == 1 and [key.time for key in layers[0].keyframes] == [0, 5]


def test_saved_end_before_start_is_ignored_and_ids_are_made_when_missing():
    data = kf.to_data([text_layer((4, 0, 0))])
    data[0]["end"] = 1
    del data[0]["id"]
    layer = kf.from_data(data)[0]
    assert layer.end is None and layer.id


# ---- cut at the playhead ----
def test_cut_in_the_middle_ends_the_layer_there_and_keeps_what_came_before():
    layer = text_layer((0, 0, 0), (10, 100, 0))
    assert kf.cut_at(layer, 6) == "cut" and layer.end == 6
    assert kf.visible_at(layer, 5.99) and not kf.visible_at(layer, 6) and len(layer.keyframes) == 2


def test_cut_at_the_start_or_past_the_end_asks_to_remove_the_layer():
    layer = text_layer((3, 0, 0))
    assert kf.cut_at(layer, 3.02) == "remove" and kf.cut_at(layer, 1) == "remove" and layer.end is None
    kf.cut_at(layer, 8)
    assert kf.cut_at(layer, 9) == "remove" and layer.end == 8


def test_a_playhead_a_frame_off_still_counts_as_on_the_keyframe():
    layer = text_layer((0, 0, 0), (3.088, 5, 5), (6, 9, 9))
    for playhead in (3.046, 3.088, 3.13):
        assert kf.keyframe_at(layer, playhead).time == 3.088
        before, after = kf.neighbour_times(layer, playhead)
        assert (before, after) == (0, 6)


# ---- interpolation kinds ----
def test_discrete_holds_the_value_until_the_next_keyframe():
    layer = text_layer((0, 0, 0), (10, 100, 200))
    layer.interp = kf.INTERP_DISCRETE
    assert kf.values_at(layer, 9.99)["x"] == 0 and kf.values_at(layer, 10)["x"] == 100


def test_smooth_passes_through_the_keyframes_and_eases_between_them():
    layer = text_layer((0, 0, 0), (10, 100, 0), (20, 100, 0))
    layer.interp = kf.INTERP_SMOOTH
    for t, x in ((0, 0), (10, 100), (20, 100)):
        assert kf.values_at(layer, t)["x"] == pytest.approx(x)
    assert kf.values_at(layer, 5)["x"] != pytest.approx(50)  # not a straight line
    assert 0 < kf.values_at(layer, 5)["x"] < 100
    two = text_layer((0, 0, 0), (10, 100, 0))
    two.interp = kf.INTERP_SMOOTH
    assert kf.values_at(two, 5)["x"] == pytest.approx(50)


def test_smooth_keeps_opacity_and_size_in_range():
    layer = kf.new_text_layer(0, 0, 0)
    layer.interp = kf.INTERP_SMOOTH
    for t, opacity in ((2, 1.0), (4, 0.0), (6, 1.0)):
        kf.set_keyframe(layer, t, {"opacity": opacity, "font_size": 5})
    for i in range(0, 60):
        values = kf.values_at(layer, i / 10)
        assert 0 <= values["opacity"] <= 1 and values["font_size"] >= kf.MIN_FONT_SIZE


def test_interpolation_is_saved_and_a_bad_one_falls_back_to_linear():
    layer = text_layer((0, 0, 0), (5, 1, 1))
    layer.interp = kf.INTERP_SMOOTH
    data = json.loads(json.dumps(kf.to_data([layer])))
    assert kf.from_data(data)[0].interp == kf.INTERP_SMOOTH
    data[0]["interp"] = "wobbly"
    assert kf.from_data(data)[0].interp == kf.INTERP_LINEAR
    del data[0]["interp"]
    assert kf.from_data(data)[0].interp == kf.INTERP_LINEAR


# ---- pixelate ----
def test_pixelate_layer_keeps_its_area_block_size_and_interpolation():
    layer = kf.new_pixelate_layer(2, (10, 20, 300, 100), 70, 100, kf.INTERP_SMOOTH)
    assert layer.kind == kf.KIND_PIXELATE and layer.interp == kf.INTERP_SMOOTH
    assert layer.static == {"block_x": 70, "block_y": 100}
    assert layer.keyframes[0].values == {"x": 10, "y": 20, "w": 300, "h": 100, "angle": 0.0}
    assert "opacity" not in kf.set_keyframe(layer, 5, {"x": 50, "w": 1}).values
    assert kf.values_at(layer, 5)["w"] == kf.MIN_BOX  # never smaller than a handle


def test_pixelate_area_moves_and_resizes_between_keyframes():
    layer = kf.new_pixelate_layer(0, (0, 0, 100, 50))
    kf.set_keyframe(layer, 10, {"x": 200, "w": 300})
    middle = kf.values_at(layer, 5)
    assert middle["x"] == pytest.approx(100) and middle["w"] == pytest.approx(200) and middle["h"] == 50


def test_pixelate_area_turns_between_keyframes_and_old_projects_stay_upright():
    # 12222026
    layer = kf.new_pixelate_layer(0, (0, 0, 100, 50))
    kf.set_keyframe(layer, 10, {"angle": 40})
    assert kf.values_at(layer, 5)["angle"] == pytest.approx(20)
    assert kf.signature([layer], 5) != kf.signature([layer], 6)  # a turn alone redraws the mask
    data = json.loads(json.dumps(kf.to_data([layer])))
    assert kf.from_data(data)[0].keyframes[1].values["angle"] == 40
    for key in data[0]["keyframes"]:
        del key["values"]["angle"]  # saved before areas could turn
    assert [key.values["angle"] for key in kf.from_data(data)[0].keyframes] == [0.0, 0.0]


def test_block_size_is_kept_in_range_and_pixelate_round_trips():
    assert kf.clamp_block(0) == kf.MIN_BLOCK and kf.clamp_block(9999) == kf.MAX_BLOCK
    assert kf.clamp_block("x") == kf.DEFAULT_BLOCK and kf.clamp_block(33.4) == 33
    layer = kf.new_pixelate_layer(1, (5, 6, 70, 80), 12, 14)
    layer.static["name"] = "Pixelate 1"
    back = kf.from_data(json.loads(json.dumps(kf.to_data([layer]))))[0]
    assert back.static == {"name": "Pixelate 1", "block_x": 12, "block_y": 14}
    data = kf.to_data([layer])
    data[0]["static"] = {"block_x": "lots"}
    assert kf.from_data(data)[0].static == {"block_x": kf.DEFAULT_BLOCK, "block_y": kf.DEFAULT_BLOCK}


def test_filter_graph_is_the_old_one_without_pixelate_and_stacks_masks_with_it():
    assert kf.pixelate_filter(640, 360, []) == "[0:v][1:v]overlay=0:0:format=auto:eof_action=pass[v]"
    graph = kf.pixelate_filter(640, 360, [(64, 36), (16, 16)])
    assert "split=3" in graph and "crop=640:360:0:360,format=gray[m0]" in graph
    assert "crop=640:360:0:720,format=gray[m1]" in graph
    assert "scale=10:10:flags=area,scale=640:360:flags=neighbor" in graph and graph.endswith("[v]")
    assert graph.count("alphamerge") == 2


def test_command_asks_for_a_taller_piped_frame_when_there_are_areas(monkeypatch):
    from fractions import Fraction
    monkeypatch.setattr(kf, "FFMPEG_PATH", "ffmpeg")
    plain = kf.build_command("a.mp4", "o.mp4", 640, 360, Fraction(30), False)
    assert "640x360" in plain
    areas = kf.build_command("a.mp4", "o.mp4", 640, 360, Fraction(30), False, [(8, 8)])
    assert "640x720" in areas
