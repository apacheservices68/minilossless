#!/usr/bin/env python3
# Author: Banh Vinh (@apacheservices68)
"""
12262026 Makes every screenshot of the user guides, in both languages and both interfaces, with the numbers of the steps
drawn on them. The video is drawn here, so nothing private and nothing of others gets into the pictures.

    python scripts/doc_screenshots.py            all of them
    python scripts/doc_screenshots.py v2 vi      one interface, one language

The pictures go to docs/images/<v1|v2>/<name>_<en|vi>.png. The settings and files of the user are not touched.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import QApplication, QPushButton, QWidget

from app.core import i18n, user_cache
from app.core.ffmpeg_resolver import get_ffmpeg_path
from app.core.i18n import _
from app.services import keyframe_service as kf
from app.services import update_service
from app.services.subtitle_service import SubtitleLine

SIZE = {"v1": (1280, 820), "v2": (1366, 768)}
ACCENT = "#ff5a1f"
VIDEO = (1280, 720)


# ----- the sample video -----
def draw_scene(width: int, height: int) -> QImage:
    """A hill at sunset with a smiling person: enough to show a crop, a blur and a subtitle."""
    image = QImage(width, height, QImage.Format.Format_RGB32)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    sky = QLinearGradient(0, 0, 0, height)
    for place, color in ((0, "#4a7fb5"), (0.55, "#f3b27a"), (1, "#f7d9a8")):
        sky.setColorAt(place, QColor(color))
    p.fillRect(image.rect(), sky)
    p.setBrush(QColor("#fff1c9"))
    p.drawEllipse(QPointF(width * 0.2, height * 0.3), 52, 52)
    for level, color, waves in ((0.62, "#7c8fa6", 3.0), (0.72, "#4f7d5b", 2.2), (0.84, "#2f5d3f", 1.4)):
        hill = QPainterPath(QPointF(0, height))
        for x in range(0, width + 21, 20):
            t = x / width * waves * 3.14159
            hill.lineTo(x, height * level - 45 * abs(((t / 3.14159) % 2) - 1) - 12 * ((x // 160) % 2) * 0.3)
        hill.lineTo(width, height)
        p.setBrush(QColor(color))
        p.drawPath(hill)
    # the person
    x, y = width * 0.5, height * 0.46
    p.setBrush(QColor("#27466b"))
    p.drawRoundedRect(QRectF(x - 150, y + 120, 300, 320), 90, 90)
    p.setBrush(QColor("#e5b08c"))
    p.drawRect(QRectF(x - 32, y + 85, 64, 60))
    p.drawEllipse(QPointF(x, y), 92, 115)
    p.setBrush(QColor("#3a2a22"))
    hair = QPainterPath()
    hair.moveTo(x - 98, y - 5)
    hair.cubicTo(x - 115, y - 165, x + 115, y - 165, x + 98, y - 5)
    hair.cubicTo(x + 75, y - 75, x - 40, y - 60, x - 98, y - 5)
    p.drawPath(hair)
    p.setBrush(QColor("white"))
    for side in (-1, 1):
        p.drawEllipse(QPointF(x + side * 36, y - 2), 15, 10)
    p.setBrush(QColor("#2b2b2b"))
    for side in (-1, 1):
        p.drawEllipse(QPointF(x + side * 36, y - 2), 7, 8)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#9c5a45"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawArc(QRectF(x - 36, y + 22, 72, 44), 200 * 16, 140 * 16)
    p.drawLine(QPointF(x, y + 8), QPointF(x - 5, y + 28))
    p.end()
    return image


def make_videos(folder: str) -> str:
    """Ten seconds, the camera moves slowly; the sound has loud and quiet parts so the waveform shows something."""
    scene = os.path.join(folder, "scene.png")
    draw_scene(1500, 720).save(scene)
    sound = "aevalsrc='0.4*sin(2*PI*220*t)*(0.15+0.85*gt(sin(2*PI*0.35*t),0))*abs(sin(2*PI*1.7*t))':s=48000:d=10"
    names = {"holiday.mp4": "crop=1280:720:x=110+11*(t-5):y=0", "beach.mp4": "crop=1280:720:x=0:y=0",
             "phone.mp4": "crop=404:720:x=548:y=0,scale=720:1280"}
    for name, look in names.items():
        subprocess.run([get_ffmpeg_path(), "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", scene, "-f", "lavfi",
                        "-i", sound, "-t", "10", "-vf", look, "-c:v", "libx264", "-g", "45", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", os.path.join(folder, name)], check=True)
    os.remove(scene)
    return os.path.join(folder, "holiday.mp4")


# ----- taking a picture -----
def settle(seconds: float = 0.3):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.01)


def wait_until(condition, timeout: float = 15):
    end = time.time() + timeout
    while not condition():
        if time.time() > end:
            raise TimeoutError("the window did not get ready")
        settle(0.05)


def place(target, top: QWidget) -> QRect:
    """Of a widget, a (view, scene item) pair, a QRect of the window, or a list of them: one rectangle around all."""
    if isinstance(target, QRect):
        return target
    if isinstance(target, list):
        area = QRect()
        for part in target:
            area = area.united(place(part, top))
        return area
    if isinstance(target, tuple):
        view, item = target
        area = view.mapFromScene(item.sceneBoundingRect()).boundingRect()
        return QRect(view.viewport().mapTo(top, area.topLeft()), area.size())
    if not target.isVisibleTo(top):
        raise ValueError(f"not visible: {type(target).__name__} {target.toolTip()}")
    return QRect(target.mapTo(top, QPoint(0, 0)), target.size())


class Camera:
    def __init__(self, version: str, language: str, folder: str):
        self.language, self.folder = language, folder
        self.out = os.path.join(ROOT, "docs", "images", version)
        os.makedirs(self.out, exist_ok=True)
        self.still = draw_scene(1500, 720).copy(110, 0, *VIDEO)

    def grab(self, top: QWidget) -> QPixmap:
        settle()
        picture = top.grab()
        painter = QPainter(picture)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # A QVideoWidget is drawn by the system, so it stays empty in a picture of the window
        for video in top.findChildren(QVideoWidget):
            if video.isVisibleTo(top):
                area = place(video, top)
                size = self.still.size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
                shown = QRect(QPoint(0, 0), size)
                shown.moveCenter(area.center())
                painter.fillRect(area, Qt.GlobalColor.black)
                painter.drawImage(shown, self.still)
        painter.end()
        return picture

    def save(self, name: str, top: QWidget, marks=(), picture: QPixmap = None, crop: QRect = None):
        """`marks`: what the steps 1, 2, 3 ... of the text point at."""
        picture = picture or self.grab(top)
        areas = [place(target, top) for target in marks]
        painter = QPainter(picture)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for area in areas:
            painter.setPen(QPen(QColor(ACCENT), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(area.adjusted(-3, -3, 3, 3)), 6, 6)
        font = QFont("DejaVu Sans")
        font.setPixelSize(16)
        font.setBold(True)
        painter.setFont(font)
        used = []
        for number, area in enumerate(areas, start=1):
            # Beside a low control, or at the corner of a tall one: the number should not cover the text
            low = area.height() < 40 and area.left() >= 34
            spot = QPoint(area.left() - 18, area.center().y()) if low else QPoint(max(15, area.left() - 8), max(15, area.top() - 6))
            while any((spot - other).manhattanLength() < 26 for other in used):
                spot += QPoint(28, 0)
            used.append(spot)
            painter.setPen(QPen(QColor("white"), 2))
            painter.setBrush(QColor(ACCENT))
            painter.drawEllipse(spot, 13, 13)
            painter.drawText(QRect(spot.x() - 13, spot.y() - 13, 26, 26), Qt.AlignmentFlag.AlignCenter, str(number))
        painter.end()
        if crop is not None:
            picture = picture.copy(crop.intersected(picture.rect()))
        path = os.path.join(self.out, f"{name}_{self.language}.png")
        # 256 colours are enough for a window and make the file a third of the size
        from PIL import Image
        picture.save(path)
        with Image.open(path) as image:
            image.convert("RGB").quantize(256, dither=Image.Dither.NONE).save(path, optimize=True)
        print(os.path.relpath(path, ROOT))


def button(page: QWidget, tip: str) -> QPushButton:
    return next(b for b in page.findChildren(QPushButton) if b.toolTip() == _(tip) and not b.isHidden())


def seek(player, seconds: float):
    player.pause()
    player.setPosition(int(seconds * 1000))
    settle(0.6)


# ----- the pages, shared by both interfaces -----
def open_page(window, index: int):
    window.tabs.setCurrentIndex(index)
    settle(0.8)


def show_tools(page, *widgets):
    """v2 folds its tools: open the ones with these widgets, fold the others, and bring them into view."""
    from PyQt6.QtWidgets import QScrollArea
    from app.ui_v2.widgets import CollapsibleSection
    sections = page.findChildren(CollapsibleSection)
    for section in sections:
        section.set_expanded(any(section.content is w or section.content.isAncestorOf(w) for w in widgets))
    settle(0.6)
    for area in page.findChildren(QScrollArea):
        for widget in widgets[-1:] + widgets[:1]:
            if area.isAncestorOf(widget):
                area.ensureWidgetVisible(widget, 0, 12)
    settle()


def header_of(widget):
    from app.ui_v2.widgets import CollapsibleSection
    while not isinstance(widget, CollapsibleSection):
        widget = widget.parentWidget()
    return widget.header


def mark_segments(page, manager, add, parts):
    for start, end in parts:
        manager.txt_manual_start.setText(start)
        manager.txt_manual_end.setText(end)
        add.click()
        settle(0.1)


def add_texts(page):
    editor = page.text_editor_widget
    editor.txt_overlay_text.setText("Đà Lạt 2026")
    button(page, "Add New Text Overlay").click()
    item = page.overlay_items[-1]
    item.setPos(70, 560)
    item.apply_properties({"font_size": 54})
    editor.spin_font_size.setValue(54)
    settle(0.2)
    return item


def add_subtitles(page):
    lines = {"vi": ["Chào mọi người!", "Hôm nay mình đi Đà Lạt.", "Trời mát và rất đẹp."],
             "en": ["Hello everyone!", "Today I am in Da Lat.", "It is cool and beautiful here."]}[i18n.current_language()]
    source = page.right_layout.source_block
    source.set_lines([SubtitleLine(i * 3.0, i * 3.0 + 2.8, text) for i, text in enumerate(lines)])
    source.select_row(1)
    settle(0.2)


def merge_dialog(camera, window, dialog_class, v2: bool):
    dialog = dialog_class(window.basic_tab)
    names = ("holiday.mp4", "beach.mp4", "phone.mp4") if v2 else ("holiday.mp4", "beach.mp4")
    dialog.add_paths([os.path.join(camera.folder, name) for name in names])
    dialog.resize(640, 380)
    dialog.show()
    settle()
    buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
    marks = [buttons[_("Add files")], dialog.list, [buttons[_("Up")], buttons[_("Down")], buttons[_("Sort A→Z")]]]
    if v2:
        dialog.cb_framing.setCurrentIndex(1)
        marks.append(dialog.cb_framing)
    camera.save("merge", dialog, marks + [dialog.btn_merge])
    dialog.close()


def finish_dialog(camera, window):
    from app.ui.components.delete_original_dialog import DeleteOriginalDialog
    dialog = DeleteOriginalDialog(window.selected_video_path, os.path.join(camera.folder, "holiday_Crop_12_26_26_14_05_09.mp4"), window)
    dialog.show()
    camera.save("finished", dialog)
    dialog.close()


# ----- the classic interface -----
def shoot_v1(camera: Camera, video: str):
    from app.ui.components.language_dialog import LanguageDialog
    from app.ui.components.merge_dialog import MergeListDialog
    from app.ui.main_window import MainWindow
    dialog = LanguageDialog()
    dialog.show()
    camera.save("language", dialog)
    dialog.close()

    window = MainWindow()
    window.resize(*SIZE["v1"])
    window.show()
    window.set_active_video(video)
    page = window.basic_tab
    wait_until(lambda: page.video_player_widget.player.duration() > 0)
    settle(1)

    view, manager = page.video_player_widget, page.segments_widget
    mark_segments(page, manager, manager.btn_add_seg, (("00:00:01", "00:00:04"), ("00:00:06", "00:00:09")))
    seek(view.player, 2)
    page.txt_watermark.setText("Mini LosslessCut")
    camera.save("cut", window, [page.video_source_widget.btn_open, [view.btn_set_start, view.btn_set_end], manager.btn_add_seg,
                                manager.table_segments, manager.cb_export_mode, manager.smart_cut_checkbox, manager.btn_export])
    camera.save("cut-tools", window, [
        [page.track_control_widget.btn_tracks_status, page.track_control_widget.btn_toggle_audio],
        [page.snapshot_widget.btn_snapshot, page.snapshot_widget.txt_snapshot_pattern],
        [page.txt_watermark, page.btn_watermark], page.btn_merge, [page.spin_min_silence, page.spin_silence_margin, page.btn_silence]])
    merge_dialog(camera, window, MergeListDialog, False)
    finish_dialog(camera, window)

    open_page(window, 1)
    page = window.advance_tab
    text = add_texts(page)
    editor, ai = page.text_editor_widget, page.ai_filters_widget
    seek(page.video_player_widget.player, 2)
    camera.save("watermark", window, [editor.txt_overlay_text, button(page, "Add New Text Overlay"), (page.video_player_widget.view, text),
                                      [editor.spin_font_size, editor.slider_opacity], page.export_widget.btn_start_process])
    ai.chk_face_blur.setChecked(True)
    ai.cb_face_blur_style.setCurrentIndex(1)
    camera.save("ai-blur", window, [[ai.chk_face_blur, ai.spin_face_blur_pct],
                                    [ai.cb_face_blur_type, ai.cb_face_blur_style, ai.spin_face_blur_strength], [ai.chk_bg_blur, ai.spin_bg_strength],
                                    page.export_widget.btn_start_process])

    open_page(window, 2)
    page = window.audio_tab
    view, manager, mute = page.left_widget.video_player, page.segment_manager, page.mute_controls
    mark_segments(page, manager, manager.btn_add_seg, (("00:00:02", "00:00:04"),))
    camera.save("audio", window, [[view.btn_set_start, view.btn_set_end], manager.btn_add_seg, manager.table_segments,
                                  [mute.mute_all_checkbox, mute.smart_mute_checkbox], mute.export_button])
    mute.smart_mute_checkbox.setChecked(True)
    settle()
    camera.save("smart-mute", window, [mute.smart_mute_checkbox, [mute.threshold_slider, mute.threshold_spinbox],
                                       [mute.duration_slider, mute.duration_spinbox], [mute.padding_slider, mute.padding_spinbox],
                                       [mute.speech_only_checkbox, mute.whisper_checkbox], mute.beep_checkbox, mute.export_button])
    mute.smart_mute_checkbox.setChecked(False)
    volume, fix = page.volume, page.audio_fix
    volume.spin.setValue(6)
    camera.save("audio-tools", window, [[volume.slider, volume.spin, volume.btn_run], [volume.cb_target, volume.btn_normalize],
                                        [fix.rb_prevent, fix.rb_replace, fix.btn_run]])

    open_page(window, 3)
    page = window.crop_tab
    wait_until(lambda: page.overlay_widget.video_width > 1)
    right = page.right_layout
    for box, value in ((right.width_spinbox, 405), (right.height_spinbox, 720), (right.pos_y_spinbox, 0), (right.pos_x_spinbox, 440)):
        box.setValue(value)
    settle()
    camera.save("crop", window, [page.overlay_widget, [right.pos_x_spinbox, right.height_spinbox], right.reset_button, right.process_button])

    open_page(window, 4)
    right = window.resize_tab.right_layout
    right.rotate_block.rotate_options_dropdown.setCurrentIndex(1)
    camera.save("resize", window, [right.rotate_block, right.resize_block, right.speed_block, right.cut_block, right.stabilize_block])

    open_page(window, 5)
    page = window.subtitle_tab
    add_subtitles(page)
    seek(page.left_layout.video_player_widget.player, 3.5)
    right = page.right_layout
    source, edit = right.source_block, right.edit_block
    camera.save("subtitle", window, [[source.radio_type, source.radio_file, source.radio_auto], source.btn_add, source.table, edit,
                                     (page.left_layout.video_player_widget.view, page.preview), right.style_block, right.apply_button])

    open_page(window, 6)
    left = window.keyframe_tab.left_layout
    shoot_keyframes(camera, window, left.video_player_widget, left.player_controls_widget.slider_timeline)
    window.cancel_all_jobs()
    window.close()


def shoot_keyframes(camera, window, view, timeline):
    page = window.keyframe_tab
    seek(view.player, 1)
    page.add_text_layer()
    layer = page.layers[0]
    layer.static["text"] = "Đà Lạt"
    first = {**layer.keyframes[0].values, "x": 80, "y": 90, "font_size": 60}
    kf.set_keyframe(layer, layer.keyframes[0].time, first)
    layers, keys, props = (getattr(page.right_layout, name) for name in ("layers_block", "keyframes_block", "props_block"))
    page.set_state({"layers": kf.to_data(page.layers)})
    settle()

    def text():
        return view.view, page.items[page.layers[0].id]
    camera.save("keyframes-1", window, [[layers.btn_add_text, layers.btn_add_image, layers.btn_add_pixelate], layers.list, props, text()])
    kf.set_keyframe(page.layers[0], 6.0, {**first, "x": 700, "font_size": 100})
    page.set_state({"layers": kf.to_data(page.layers)})
    seek(view.player, 6)
    camera.save("keyframes-2", window, [timeline, text(), [keys.btn_previous, keys.btn_toggle, keys.btn_next],
                                        keys.cb_interpolation, page.right_layout.apply_button])


# ----- the new interface -----
def with_menu(camera, window, title: str, action):
    """The window with one of its menus open, and where the action stands."""
    bar = window.menuBar()
    entry = next(a for a in bar.actions() if a.text() == title)
    spot = bar.actionGeometry(entry)
    menu = entry.menu()
    picture = camera.grab(window)
    menu.popup(window.mapToGlobal(QPoint(spot.left(), spot.bottom())))
    settle()
    at = bar.mapTo(window, spot.bottomLeft())
    painter = QPainter(picture)
    painter.drawPixmap(at, menu.grab())
    painter.end()
    marks = [QRect(bar.mapTo(window, spot.topLeft()), spot.size()), menu.actionGeometry(action).translated(at)]
    menu.close()
    return picture, marks


def shoot_v2(camera: Camera, video: str):
    from app.ui.tracks_dialog import TracksDialog
    from app.ui_v2.export_settings import ExportDialog
    from app.ui_v2.launcher import UiChoiceDialog
    from app.ui_v2.main_window_v2 import MainWindowV2
    from app.ui_v2.merge_list import MergeListDialogV2
    dialog = UiChoiceDialog()
    dialog.show()
    camera.save("start", dialog)
    dialog.close()

    window = MainWindowV2()
    window.resize(*SIZE["v2"])
    window.show()
    settle()
    window.set_active_video(video)
    page = window.basic_tab
    wait_until(lambda: window.engine.player.duration() > 0)
    settle(1.5)
    view, manager = page.player_view, page.segments_widget
    camera.save("open", window, [page.video_source_widget.btn_open, window.page_buttons, page.player_view, manager, window.log_header])

    mark_segments(page, manager, manager.btn_add_seg, (("00:00:01", "00:00:04"), ("00:00:06", "00:00:09")))
    seek(view.player, 2)
    page.txt_watermark.setText("Mini LosslessCut")
    camera.save("cut", window, [page.segment_timeline, [view.btn_set_start, view.btn_set_end], manager.btn_add_seg, manager.table_segments,
                                manager.cb_export_mode, manager.smart_cut_checkbox, manager.btn_export])
    window.resize(SIZE["v2"][0], 900)
    show_tools(page, page.btn_watermark, page.btn_merge, page.btn_silence)
    camera.save("cut-tools", window, [
        [manager.spin_split, manager.btn_split], [page.track_control_widget.btn_tracks_status, page.track_control_widget.btn_toggle_audio],
        [page.snapshot_widget.btn_snapshot, page.snapshot_widget.txt_snapshot_pattern], [page.txt_watermark, page.btn_watermark],
        page.btn_merge, [page.spin_min_silence, page.spin_silence_margin, page.btn_silence]])
    show_tools(page)
    window.resize(*SIZE["v2"])
    merge_dialog(camera, window, MergeListDialogV2, True)
    finish_dialog(camera, window)
    tracks = TracksDialog(page.track_control_widget.tracks, window)
    tracks.show()
    camera.save("tracks", tracks)
    tracks.close()

    open_page(window, 1)
    page = window.advance_tab
    seek(window.engine.player, 2)
    text = add_texts(page)
    editor, ai = page.text_editor_widget, page.ai_filters_widget
    camera.save("watermark", window, [editor.txt_overlay_text, button(page, "Add New Text Overlay"), (page.player_view.view, text),
                                      [editor.spin_font_size, editor.slider_opacity], page.export_widget.btn_start_process])
    ai.chk_face_blur.setChecked(True)
    ai.cb_face_blur_style.setCurrentIndex(1)
    settle(0.5)
    show_tools(page, ai)
    page.blur_sample.item.setPos(page.blur_sample.item.pos() + QPointF(30, -25))
    settle(0.5)
    camera.save("ai-blur", window, [[ai.chk_face_blur, ai.spin_face_blur_pct],
                                    [ai.cb_face_blur_type, ai.cb_face_blur_style, ai.spin_face_blur_strength], (page.player_view.view, page.blur_sample.item),
                                    [ai.chk_bg_blur, ai.spin_bg_strength], page.export_widget.btn_start_process])
    ai.chk_face_blur.setChecked(False)

    open_page(window, 2)
    page = window.audio_tab
    view, manager, mute = page.player_view, page.segment_manager, page.mute_controls
    mark_segments(page, manager, manager.btn_add_seg, (("00:00:02", "00:00:04"),))
    camera.save("audio", window, [[view.btn_set_start, view.btn_set_end], manager.btn_add_seg, manager.table_segments,
                                  [mute.mute_all_checkbox, mute.smart_mute_checkbox], mute.export_button])
    mute.smart_mute_checkbox.setChecked(True)
    settle()
    camera.save("smart-mute", window, [mute.smart_mute_checkbox, [mute.threshold_slider, mute.threshold_spinbox],
                                       [mute.duration_slider, mute.duration_spinbox], [mute.padding_slider, mute.padding_spinbox],
                                       [mute.speech_only_checkbox, mute.whisper_checkbox], mute.beep_checkbox, mute.export_button])
    mute.smart_mute_checkbox.setChecked(False)
    volume, fix = page.volume, page.audio_fix
    volume.spin.setValue(6)
    show_tools(page, volume, volume.cb_target, fix, page.cb_denoise)
    camera.save("audio-tools", window, [[volume.slider, volume.spin], volume.cb_target, [fix.rb_prevent, fix.rb_replace], page.cb_denoise,
                                        page.tools.action_bar.current_button()])

    open_page(window, 5)
    add_subtitles(window.subtitle_tab)
    open_page(window, 3)
    page = window.crop_tab
    right = page.right_layout
    wait_until(lambda: page.picture_size() == VIDEO)
    page.show_box(440, 0, 405, 720)
    seek(window.engine.player, 3.5)
    camera.save("crop", window, [list(right.ratio_buttons.values()) if isinstance(right.ratio_buttons, dict) else list(right.ratio_buttons),
                                 page.overlay_widget, [right.pos_x_spinbox, right.height_spinbox], [right.bars_button, right.follow_button],
                                 right.process_button])

    open_page(window, 5)
    page = window.subtitle_tab
    seek(window.engine.player, 3.5)
    picture, marks = with_menu(camera, window, _("View"), window.act_show_crop)
    camera.save("crop-elsewhere", window, marks, picture)

    # Subtitles on the whole picture, so the lines have room
    window.act_show_crop.setChecked(False)
    settle(0.5)
    source, edit = page.right_layout.source_block, page.right_layout.edit_block
    camera.save("subtitle", window, [[source.radio_type, source.radio_file, source.radio_auto], source.btn_add, source.table, edit])
    style = page.right_layout.style_block
    show_tools(page, style)
    camera.save("subtitle-style", window, [style, (page.player_view.view, page.preview), page.right_layout.apply_button])
    window.act_show_crop.setChecked(True)

    open_page(window, 4)
    right = window.resize_tab.right_layout
    blocks = (right.rotate_block, right.resize_block, right.speed_block, right.cut_block, right.stabilize_block, right.color_block)
    show_tools(window.resize_tab, right.resize_block)
    camera.save("resize", window, [header_of(block) for block in blocks] + [right.tools.action_bar.current_button()])
    speed = right.speed_block
    show_tools(window.resize_tab, speed)
    camera.save("speed", window, [[speed.rb_up, speed.rb_slow], speed.video_slider, speed.chk_audio,
                                  [speed.rb_fps_auto, speed.spin_fps], speed.apply_button])
    block = right.color_block
    show_tools(window.resize_tab, block)
    block.sliders["brightness"].setValue(8)
    block.sliders["saturation"].setValue(35)
    block.sliders["warmth"].setValue(25)
    settle(2)
    camera.save("colour", window, [list(block.sliders.values()), [block.spin_fade_in, block.spin_fade_out], block.preview, block.apply_button])

    open_page(window, 6)
    window.act_show_crop.setChecked(False)
    shoot_keyframes(camera, window, window.keyframe_tab.player_view, window.keyframe_tab.left_layout.player_controls_widget.slider_timeline)
    window.act_show_crop.setChecked(True)

    dialog = ExportDialog(window.export_settings.options, window)
    dialog.show()
    camera.save("export-settings", dialog)
    dialog.close()

    right.speed_block.rb_up.setChecked(True)
    open_page(window, 5)
    picture, marks = with_menu(camera, window, _("Project"), window.act_render)
    camera.save("render-menu", window, marks, picture, QRect(0, 0, 900, 420))
    window.act_render.trigger()
    render = window.render_window
    settle()
    camera.save("render", render, [[render.txt_output, render.btn_browse], render.lst_format, render.lst_edits,
                                   [render.rb_whole, render.rb_segments], render.lbl_summary, render.btn_render])
    render.chk_more.setChecked(True)
    camera.save("render-more", render, [[render.cb_quality, render.cb_codec, render.cb_height], [render.chk_audio, render.chk_metadata],
                                        [render.chk_play, render.chk_folder], render.txt_command])
    render.render_to_file()
    wait_until(lambda: window.render_queue.jobs[0].is_over, 60)
    assert window.render_queue.jobs[0].state == "done", window.render_queue.jobs[0].message
    render.tabs.setCurrentIndex(1)
    render.tree.setCurrentItem(render.tree.topLevelItem(0))
    camera.save("render-queue", render, [render.tree, render.btn_abort, [render.btn_play, render.btn_folder], render.btn_clean])
    render.close()
    window.cancel_all_jobs()
    window.close()


def run_one(version: str, language: str):
    # The user's language, recent files and answers stay as they are
    home = tempfile.mkdtemp(prefix="lossless-docs-")
    user_cache.cache_dir = lambda: home
    update_service.check = lambda *_args, **_kwargs: ""
    folder = os.path.join(tempfile.gettempdir(), f"docs-{version}-{language}", "Videos")
    os.makedirs(folder, exist_ok=True)
    app = QApplication([])
    i18n.set_language(language)
    video = make_videos(folder)
    try:
        (shoot_v1 if version == "v1" else shoot_v2)(Camera(version, language, folder), video)
    finally:
        app.processEvents()
        shutil.rmtree(home, ignore_errors=True)
        shutil.rmtree(os.path.dirname(folder), ignore_errors=True)


def main():
    if len(sys.argv) == 3:
        run_one(*sys.argv[1:])
        sys.stdout.flush()
        os._exit(0)  # the players' threads are of no use any more
    jobs = [subprocess.Popen([sys.executable, __file__, version, language]) for version in ("v1", "v2") for language in ("en", "vi")]
    sys.exit(max(abs(job.wait()) for job in jobs))


if __name__ == "__main__":
    main()
