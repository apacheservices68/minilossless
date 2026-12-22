# Author: Banh Vinh (@apacheservices68)
"""
12212026 Commands of the Edit menu, one list per page (same order as the v1 tabs).

Each command calls the method v1 already has; nothing here does any work itself. `hint` is shown at the right of
the menu entry. It is only text: the real keys are shortcuts of the window (MainWindowV2.enable_player_keys).
"""
from dataclasses import dataclass, replace
from typing import Callable, Optional

from app.core.i18n import _


@dataclass(frozen=True)
class Command:
    text: str
    run: Callable
    hint: str = ""
    separator_before: bool = False


def page_commands(window) -> list:
    """Return one list of Command per page, for the tabs of `window` (a MainWindow)."""
    cut, audio = window.basic_tab, window.audio_tab
    segments = cut.segments_widget
    manager = audio.segment_manager
    keyframes = window.keyframe_tab
    # 12222026 Undo and Redo come first on every page
    undo = [[Command(_("Undo"), page.undo, "Ctrl+Z"), Command(_("Redo"), page.redo, "Ctrl+Shift+Z")]
            for page in (*window.page_undo, keyframes)]
    pages = [
        # Cut
        [Command(_("Add segment"), cut.add_segment_action),
         Command(_("Update segment"), cut.update_segment_action),
         Command(_("Delete segment"), cut.delete_segment_action),
         Command(_("Set start"), cut.set_start_to_current, "I", True),
         Command(_("Set end"), cut.set_end_to_current, "O")],
        # Watermark & AI
        [Command(_("Add text overlay"), window.advance_tab.add_new_text_overlay),
         Command(_("Add image watermark"), window.advance_tab.add_new_image_overlay),
         Command(_("Delete selected overlay"), window.advance_tab.delete_selected_text)],
        # Audio
        [Command(_("Add segment"), manager.add_segment),
         Command(_("Update segment"), manager.update_selected_segment),
         Command(_("Delete segment"), manager.delete_selected_segment),
         Command(_("Set start"), audio.set_segment_start, "I", True),
         Command(_("Set end"), audio.set_segment_end, "O")],
        # Crop
        [Command(_("Reset crop"), window.crop_tab.reset_crop_to_default)],
        # Resize & Rotate: the same buttons as the page (a locked button does nothing)
        [Command(_("Preview rotate"), window.resize_tab.right_layout.rotate_block.preview_button.click),
         Command(_("Apply rotate"), window.resize_tab.right_layout.rotate_block.apply_button.click),
         Command(_("Apply resize"), window.resize_tab.right_layout.resize_block.apply_button.click, "", True),
         Command(_("Apply speed change"), window.resize_tab.right_layout.speed_block.apply_button.click),
         Command(_("Cut multiple segments"), window.resize_tab.right_layout.cut_block.apply_button.click),
         Command(_("Stabilize the video"), window.resize_tab.right_layout.stabilize_block.apply_button.click),
         Command(_("Apply colours and fades"), window.resize_tab.right_layout.color_block.apply_button.click)],
        # Subtitle
        [Command(_("Add a line at the playhead"), window.subtitle_tab.on_add_line)],
        # Keyframes
        [Command(_("Add text layer"), keyframes.add_text_layer),
         Command(_("Add picture layer"), keyframes.add_image_layer),
         Command(_("Add pixelate area"), keyframes.add_pixelate_layer),
         Command(_("Follow a face with the pixelate area"), keyframes.follow_face),
         Command(_("Add / delete keyframe"), keyframes.toggle_keyframe, "", True),
         Command(_("Previous keyframe"), lambda: keyframes.go_to_neighbour(0)),
         Command(_("Next keyframe"), lambda: keyframes.go_to_neighbour(1)),
         Command(_("Delete layer from the playhead"), keyframes.delete_layer, "", True),
         Command(_("Remove the whole layer"), keyframes.remove_layer)],
    ]
    # The first command of the page itself gets a line above it
    return [first + [replace(commands[0], separator_before=True)] + commands[1:] for first, commands in zip(undo, pages)]
