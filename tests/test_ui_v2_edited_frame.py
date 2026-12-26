# Author: Banh Vinh (@apacheservices68)
"""12262026 The cropped picture on the Watermark and Keyframes pages."""
import pytest
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor

from app.services import face_follow_service as follow
from app.ui_v2.main_window_v2 import MainWindowV2
from tests.helpers import make_keyframe_video, needs_ffmpeg, wait_until

pytestmark = needs_ffmpeg
WATERMARK, CROP, KEYFRAMES = 1, 3, 6


@pytest.fixture
def window(app, tmp_path):
    window = MainWindowV2()
    window.resize(1366, 768)
    window.show()
    window.set_active_video(make_keyframe_video(tmp_path / "clip.mp4"))
    wait_until(lambda: window.engine.player.duration() > 0)
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def seen(window, index):
    """What the page shows, in pixels of the video."""
    window.tabs.setCurrentIndex(index)
    return window.tabs.widget(index).player_view.view.sceneRect().toRect().getRect()


def test_the_pages_show_what_the_crop_page_leaves(app, window):
    wait_until(lambda: window.engine.player.videoSink() is not None)
    window.tabs.setCurrentIndex(KEYFRAMES)
    width, height = window.crop_tab.picture_size()
    wait_until(lambda: seen(window, KEYFRAMES) == (0, 0, width, height))
    assert seen(window, WATERMARK) == (0, 0, width, height)  # the first box of the Crop page is not the user's

    window.tabs.setCurrentIndex(CROP)
    window.crop_tab.show_box(10, 6, 40, 30)
    for index in (WATERMARK, KEYFRAMES):
        assert seen(window, index) == (10, 6, 40, 30)

    # A new text lands inside the box, and stays on its place of the video when the box changes
    window.tabs.setCurrentIndex(WATERMARK)
    page = window.advance_tab
    page.text_editor_widget.txt_overlay_text.setText("A")
    page.add_new_text_overlay()
    item = page.overlay_items[0]
    assert QRectF(10, 6, 40, 30).contains(item.pos())
    place = item.pos()

    window.tabs.setCurrentIndex(KEYFRAMES)
    window.keyframe_tab.add_text_layer()
    text = window.keyframe_tab.layers[-1].keyframes[0].values
    area = window.keyframe_tab.add_pixelate(4, 4, "linear").keyframes[0].values
    assert QRectF(10, 6, 40, 30).contains(text["x"], text["y"])
    assert QRectF(10, 6, 40, 30).contains(QRectF(area["x"], area["y"], area["w"], area["h"]))
    window.crop_tab.show_box(0, 0, 50, 40)
    assert seen(window, WATERMARK) == (0, 0, 50, 40) and item.pos() == place

    window.act_show_crop.setChecked(False)
    assert seen(window, WATERMARK) == (0, 0, width, height)
    window.act_show_crop.setChecked(True)
    window.crop_tab.reset_crop_to_default()
    assert seen(window, WATERMARK) == (0, 0, width, height)

    # Closed with a crop: the next video starts with its whole picture; opened again, the crop is back
    window.crop_tab.show_box(10, 6, 40, 30)
    path = window.selected_video_path
    window.close_video()
    assert window.edited_frame.crop() is None
    window.set_active_video(path)
    assert seen(window, WATERMARK) == (10, 6, 40, 30)


def test_the_rest_of_the_picture_is_hidden(app, window):
    window.crop_tab.show_box(10, 10, 20, 20)
    window.tabs.setCurrentIndex(WATERMARK)
    view = window.advance_tab.player_view.view
    window.advance_tab.player_view.scene.addRect(QRectF(0, 0, 200, 200), brush=QColor("red")).setZValue(5)
    app.processEvents()
    picture = view.grab().toImage()
    ratio = picture.devicePixelRatio()

    def colour(x, y):
        point = view.mapFromScene(x, y)
        return picture.pixelColor(round(point.x() * ratio), round(point.y() * ratio))

    assert colour(20, 20) == QColor("red")
    assert colour(8.5, 20) == QColor(Qt.GlobalColor.black) and colour(31.5, 20) == QColor(Qt.GlobalColor.black)


def test_a_box_that_follows_a_face_moves_on_the_other_pages(app, window, monkeypatch):
    monkeypatch.setattr(follow, "scan_faces", lambda *_args, **_options: (
        (i / 10, [follow.Sample(i / 10, 30 + 2 * i, 36, 10, 10, 0)]) for i in range(30)))
    tab = window.crop_tab
    tab.right_layout.ratio_buttons["1:1"].click()
    tab.right_layout.width_spinbox.setValue(40)
    tab.right_layout.follow_button.click()
    wait_until(lambda: tab.follow.active)
    first = seen(window, WATERMARK)
    window.engine.player.setPosition(2000)
    wait_until(lambda: window.engine.player.position() >= 1900)
    app.processEvents()
    now = seen(window, WATERMARK)
    assert now[0] > first[0] and now[2:] == first[2:] == (40, 40)


def test_the_page_says_that_it_exports_without_the_crop(app, window, monkeypatch):
    from app.ui.advance_watermark_tab import AdvanceWatermarkTab
    monkeypatch.setattr(AdvanceWatermarkTab, "start_ai_processing", lambda _page: None)
    window.advance_tab.start_ai_processing()
    assert "exports only this page" not in window.log_output.toPlainText()
    window.crop_tab.show_box(10, 6, 40, 30)
    window.advance_tab.start_ai_processing()
    assert "exports only this page" in window.log_output.toPlainText()


def test_a_subtitle_stands_where_the_render_burns_it(app, window, tmp_path, monkeypatch):
    """The preview is placed in the crop box; the rendered picture has the text at the same place."""
    import cv2
    from app.services import render_worker
    from app.services.subtitle_service import SubtitleLine, SubtitleStyle
    from app.ui_v2 import render_edits
    from app.services.export_options import ExportOptions
    monkeypatch.setattr(render_worker, "check_cuda_support", lambda: False)
    page = window.subtitle_tab
    window.tabs.setCurrentWidget(page)
    style = SubtitleStyle(size_percent=30, color="#ffffff", outline_width=0, pos_x=0.5, pos_y=0.5)
    page.right_layout.source_block.set_lines([SubtitleLine(0, 3, "III", style=style)])
    whole = page.preview.sceneBoundingRect().center()
    assert (round(whole.x()), round(whole.y())) == (64, 36)

    window.tabs.setCurrentIndex(CROP)
    window.crop_tab.show_box(60, 20, 60, 40)
    window.tabs.setCurrentWidget(page)
    assert seen(window, window.tabs.indexOf(page)) == (60, 20, 60, 40)
    place = page.preview.sceneBoundingRect()
    assert (round(place.center().x()), round(place.center().y())) == (90, 40)

    pictures = []
    for keys in ({"crop"}, {"crop", "subtitle"}):
        plan = render_edits.make_plan(window, keys, str(tmp_path / "out.mp4"), ExportOptions("high"))
        worker = render_worker.RenderWorker(plan)
        worker.run()
        pictures.append(cv2.VideoCapture(plan.output).read()[1].astype(int))
    changed = abs(pictures[0] - pictures[1]).max(axis=2) > 60
    ys, xs = changed.nonzero()
    assert abs(xs.mean() - (place.center().x() - 60)) < 3 and abs(ys.mean() - (place.center().y() - 20)) < 4

    window.act_show_crop.setChecked(False)
    assert round(page.preview.sceneBoundingRect().center().x()) == 64
