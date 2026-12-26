# Author: Banh Vinh (@apacheservices68)
"""12262026 What the user edited on every page, and the plan of one render made of it. Reads the window, UI thread only."""
from dataclasses import dataclass

from PyQt6.QtCore import QRectF

from app.core.i18n import _
from app.services import keyframe_service as kf, render_painter, subtitle_service
from app.services.color_service import ColorOptions
from app.services.export_options import ExportOptions
from app.services.render_service import Geometry, RenderPlan
from app.services.volume_service import DB_MIN
from app.ui_v2.edited_frame import whole_or_box

ROTATE, RESIZE, CROP, BLUR, WATERMARK, KEYFRAMES, SUBTITLE, SOUND, SPEED, COLOR = (
    "rotate", "resize", "crop", "blur", "watermark", "keyframes", "subtitle", "sound", "speed", "color")
SPEED_FIELDS = ("speed", "audio_speed", "fps", "speed_audio")


@dataclass
class Edit:
    """One row of the list, in the order in which it is done."""
    key: str
    title: str
    summary: str  # "" when nothing is set
    ticked: bool = True  # by default


def source_size(window) -> tuple:
    size = window.crop_tab.picture_size()
    if size:
        return tuple(size)
    video = subtitle_service.probe(window.selected_video_path)
    return video.width, video.height


def crop_box(window):
    """(x, y, width, height) in pixels, or None. A box that follows a face: where it starts."""
    page = window.crop_tab
    if page.follow.active:
        return (*page.follow.camera.corner_at(0.0), *page.follow.camera.size)
    return whole_or_box(window)


def sound_edits(window) -> tuple:
    """(options of the mute, volume in dB); None and 0.0 when nothing is set."""
    page = window.audio_tab
    mute = page.get_state()
    used = mute.get("mute_all") or mute.get("smart_mute") or mute.get("segments")
    volume = float(page.volume.spin.value())
    return (mute if used else None), volume if volume > DB_MIN else 0.0  # the box cannot be empty: its lowest value is "off"


def speed_was_set(window) -> bool:
    """The speed tool never stands at x1, so an untouched one must not count as an edit."""
    now, before = window.project.page("resize"), window.project.untouched.get("resize")
    if before is None:
        return False
    keys = [(state["up"], state["fps_auto"], *(state["fields"][name] for name in SPEED_FIELDS)) for state in (now, before)]
    return keys[0] != keys[1]


def list_edits(window) -> list:
    right = window.resize_tab.right_layout
    size, wanted = source_size(window), tuple(right.resize_block.get_values())
    rotation, box = right.rotate_block.get_values(), crop_box(window)
    filters = window.advance_tab.ai_filters_widget.get_state()
    blurs = [text for text, used in ((_("faces"), filters["face_blur"]), (_("background"), filters["bg_blur"])) if used]
    items = window.advance_tab.overlay_items
    layers = [layer for layer in window.keyframe_tab.layers if layer.keyframes]
    lines = window.subtitle_tab.right_layout.source_block.lines()
    mute, volume = sound_edits(window)
    sounds = []
    if mute:
        if mute.get("mute_all"):
            sounds.append(_("no sound"))
        elif mute.get("segments"):
            sounds.append(_("{count} muted segments").format(count=len(mute["segments"])))
        else:
            sounds.append(_("Smart Mute"))
    if volume:
        sounds.append(f"{volume:+g} dB")
    speed, color = right.speed_block, right.color_block.options()
    crop = f"{box[2]} x {box[3]}" if box else ""
    if window.crop_tab.follow.active:
        crop += ", " + _("follows a face")
    return [
        Edit(ROTATE, _("Rotate"), _(rotation) if rotation != "None" else ""),
        Edit(RESIZE, _("Resize"), f"{wanted[0]} x {wanted[1]}" if min(wanted) > 1 and wanted != size else ""),
        Edit(CROP, _("Crop"), crop),
        Edit(BLUR, _("AI blur"), ", ".join(blurs)),
        Edit(WATERMARK, _("Watermark"), _("{count} texts and pictures").format(count=len(items)) if items else ""),
        Edit(KEYFRAMES, _("Keyframes"), _("{count} layers").format(count=len(layers)) if layers else ""),
        Edit(SUBTITLE, _("Subtitle"), _("{count} lines").format(count=len(lines)) if lines else ""),
        Edit(SOUND, _("Audio"), ", ".join(sounds)),
        Edit(SPEED, _("Speed"), f"x{speed.video_speed():.2f}" if speed.can_apply() else "", speed_was_set(window)),
        Edit(COLOR, _("Colour & fade"), _("changed") if color != ColorOptions() else ""),
    ]


def make_plan(window, keys: set, output: str, options: ExportOptions, only_segments: bool = False, audio: bool = True,
              metadata: bool = True) -> RenderPlan:
    """A copy of everything, so the user can go on editing. `keys`: the ticked edits. ValueError when one is not usable."""
    right = window.resize_tab.right_layout
    size, box = source_size(window), crop_box(window) if CROP in keys else None
    rotation = right.rotate_block.get_values() if ROTATE in keys else "None"
    wanted = tuple(right.resize_block.get_values()) if RESIZE in keys else size
    geometry = Geometry(size, box, wanted if wanted != size else None, "" if rotation == "None" else rotation)
    follow = window.crop_tab.follow
    plan = RenderPlan(window.selected_video_path, output, geometry, options=options, audio=audio, metadata=metadata,
                      camera=follow.camera if CROP in keys and follow.active else None)
    page = window.advance_tab
    if WATERMARK in keys and page.overlay_items:
        scene = page.video_player_widget.video_item.boundingRect()
        unit = size[0] / max(1.0, scene.width()), size[1] / max(1.0, scene.height())
        items = sorted(page.overlay_items, key=lambda item: item.zValue())
        plan.watermark = render_painter.paint_items(items, plan.overlay_size, None if plan.follows else geometry, unit)
    state = page.ai_filters_widget.get_state()
    if BLUR in keys and (state["face_blur"] or state["bg_blur"]):
        plan.filters = {
            "face_blur_enabled": state["face_blur"], "face_blur_pct": state["face_blur_pct"],
            "face_blur_type": state["face_blur_type"],
            "face_blur_image_path": state["face_blur_image_path"] if state["face_blur_type"] == "Image" else None,
            "face_blur_style": state["face_blur_style"], "face_blur_strength": state["face_blur_strength"],
            "bg_blur_enabled": state["bg_blur"], "bg_blur_strength": state["bg_blur_strength"]}
    if KEYFRAMES in keys:
        plan.layers = [layer for layer in kf.from_data(kf.to_data(window.keyframe_tab.layers)) if layer.keyframes]
    if SUBTITLE in keys:
        lines = window.subtitle_tab.right_layout.source_block.lines()
        subtitle_service.validate_lines(lines)
        plan.subtitles = subtitle_service.SubtitleOptions(
            sorted(lines, key=lambda line: line.start), window.subtitle_tab.right_layout.style_block.style())
    if SOUND in keys:
        plan.mute, plan.volume = sound_edits(window)
    if SPEED in keys:
        plan.speed = right.speed_block.options()
    if COLOR in keys:
        plan.color = right.color_block.options()
    if only_segments:
        plan.segments = [(float(part["start"]), float(part["end"])) for part in window.basic_tab.segments]
    return plan


def left_outside(window, plan: RenderPlan) -> int:
    """How many watermarks lie wholly outside the cropped picture, so they will not be seen."""
    if plan.watermark is None or plan.geometry.crop is None or plan.follows:
        return 0
    page = window.advance_tab
    scene = page.video_player_widget.video_item.boundingRect()
    unit = plan.geometry.source[0] / max(1.0, scene.width()), plan.geometry.source[1] / max(1.0, scene.height())
    x, y, width, height = plan.geometry.box
    box = QRectF(x / unit[0], y / unit[1], width / unit[0], height / unit[1])
    return sum(not box.intersects(item.sceneBoundingRect()) for item in page.overlay_items)
