# Author: Banh Vinh (@apacheservices68)
"""
12222026 Undo and redo for the pages that have none of their own in v1 (Keyframes has). A page is described by a plain
state (`read`) and a way to show such a state (`write`). Any signal that may mean a change makes the state be read again
once the event loop is idle and the mouse button is up; if it differs, that is one step. So a drag is one step, and a
change made by code (an automatic caption, the search for speech) can be undone as well.
"""
from contextlib import contextmanager
from copy import deepcopy

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractSlider, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QLineEdit, QRadioButton, QSpinBox,
)

from app.core.i18n import _
from app.services.undo_history import UndoHistory
from app.ui.components.keyframe.keyframe_tab import REDO_KEY

DRAG_POLL_MS = 50


def changed_paths(old, new, path=()) -> set:
    """
    Where two states differ, as a set of paths. The same paths again a moment later are the same thing still being
    changed (typing, a slider moved by the keys): one step. None in the set: something was added or removed.
    """
    if isinstance(old, dict) and isinstance(new, dict) and old.keys() == new.keys():
        return set().union(*(changed_paths(old[key], new[key], (*path, key)) for key in old))
    if isinstance(old, (list, tuple)) and isinstance(new, (list, tuple)):
        if len(old) == len(new):
            return set().union(*(changed_paths(a, b, (*path, i)) for i, (a, b) in enumerate(zip(old, new))))
        if not any(isinstance(part, int) for part in path):
            return {None}  # an item of the page's own list; a list inside an item (word times) is just a value
    return set() if old == new else {path}


class Fields:
    """The values of plain widgets, by name. The order counts: a mode comes before the values it resets."""

    def __init__(self, **widgets):
        self.widgets = widgets

    def signals(self) -> list:
        return [self._access(widget)[2] for widget in self.widgets.values()]

    def read(self) -> dict:
        return {name: self._access(widget)[0]() for name, widget in self.widgets.items()}

    def write(self, values: dict):
        for name, widget in self.widgets.items():
            if self._access(widget)[0]() != values[name]:
                self._access(widget)[1](values[name])

    @staticmethod
    def _access(widget) -> tuple:
        """(getter, setter, change signal)"""
        if isinstance(widget, (QCheckBox, QRadioButton)):
            return widget.isChecked, widget.setChecked, widget.toggled
        if isinstance(widget, QComboBox):
            return widget.currentIndex, widget.setCurrentIndex, widget.currentIndexChanged
        if isinstance(widget, (QSpinBox, QDoubleSpinBox, QAbstractSlider)):
            return widget.value, widget.setValue, widget.valueChanged
        if isinstance(widget, QLineEdit):
            return widget.text, widget.setText, widget.textChanged
        raise TypeError(type(widget).__name__)


class PageUndo(QObject):
    changed = pyqtSignal()  # 12262026 the page is in another state: a step, an undo or a redo

    def __init__(self, page, read, write, signals, log, texts=lambda: ()):
        """`texts`: the line edits whose text is part of the state now; in the others Ctrl+Z undoes the typing."""
        super().__init__(page)
        self.page, self.read, self.write, self.log, self.texts = page, read, write, log, texts
        self._quiet = 0
        self.history = UndoHistory(deepcopy(read()))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_timer)
        for signal in signals:
            signal.connect(self.touch)
        # As on the Keyframes page: a shortcut of a page that is not shown does not fire
        for keys, action in ((QKeySequence(QKeySequence.StandardKey.Undo), self.undo), (QKeySequence(REDO_KEY), self.redo)):
            QShortcut(keys, page).activated.connect(action)
        for kind in (QLineEdit, QAbstractSpinBox):
            for field in page.findChildren(kind):
                field.installEventFilter(self)

    # ----- recording -----
    def touch(self, *_args):
        """Something may have changed."""
        if not self._quiet:
            self._timer.start(0)

    def _on_timer(self):
        if QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            self._timer.start(DRAG_POLL_MS)  # still being dragged
        else:
            self.record()

    def record(self):
        self._timer.stop()
        state = deepcopy(self.read())
        if state == self.history.current:
            return
        paths = changed_paths(self.history.current, state)
        self.history.record(state, None if None in paths else frozenset(paths))
        self.changed.emit()

    @contextmanager
    def quiet(self):
        """Changes made in here are no step of their own."""
        self._quiet += 1
        try:
            yield
        finally:
            self._quiet -= 1

    def reset(self):
        """Another video: what is shown now is the start."""
        self._timer.stop()
        self.history.reset(deepcopy(self.read()))

    # ----- undo, redo -----
    def undo(self):
        self._show(self.history.undo, _("Undid the last change."), _("Nothing to undo."))

    def redo(self):
        self._show(self.history.redo, _("Made the change again."), _("Nothing to redo."))

    def _show(self, step, done, nothing):
        self.record()  # a change that is still waiting for the timer
        state = step()
        if state is None:
            self.log(nothing)
            return
        with self.quiet():
            self.write(deepcopy(state))
        self.changed.emit()
        self.log(done)

    def eventFilter(self, watched, event):
        """A field that is part of the state leaves Ctrl+Z and Ctrl+Shift+Z to the page."""
        if event.type() == QEvent.Type.ShortcutOverride and (
                event.matches(QKeySequence.StandardKey.Undo)
                or QKeySequence(event.keyCombination()) == QKeySequence(REDO_KEY)):
            if isinstance(watched, QAbstractSpinBox) or isinstance(watched.parent(), QAbstractSpinBox) \
                    or watched in self.texts():
                event.ignore()
                return True
        return super().eventFilter(watched, event)


# ----- what the state of each page is -----
def cut_undo(page, log) -> PageUndo:
    segments, image, tracks = page.segments_widget, page.img_watermark_widget, page.track_control_widget
    fields = Fields(mode=segments.cb_export_mode, smart=segments.smart_cut_checkbox, cleanup=segments.chk_cleanup,
                    text=page.txt_watermark, position=page.cb_position, use_image=image.chk_use_image,
                    image=image.txt_image_path, silence=page.spin_min_silence, margin=page.spin_silence_margin)

    def read():
        return {"segments": page.segments, "tracks": {"list": tracks.tracks, "discard": tracks.is_audio_discarded},
                "fields": fields.read()}

    def write(state):
        fields.write(state["fields"])
        tracks.tracks = state["tracks"]["list"]
        tracks.set_audio_discarded(state["tracks"]["discard"])
        page.update_tracks_button()
        if state["segments"] != page.segments:
            page.segments = state["segments"]
            page.update_segments_table()
            # Kept, the range of a removed segment would show on the timeline as a pending mark
            segments.txt_manual_start.clear()
            segments.txt_manual_end.clear()

    return PageUndo(page, read, write, [*fields.signals(), page.edited], log, lambda: (page.txt_watermark,))


def watermark_undo(page, log) -> PageUndo:
    def read():
        state = page.get_state()
        del state["video_path"]  # with it, set_state would load the video again
        return state

    def write(state):
        row = page.overlay_items.index(page.selected_item) if page.selected_item in page.overlay_items else -1
        page.set_state(state)
        if 0 <= row < len(page.overlay_items):
            page.text_editor_widget.set_selected_row(row)
            page.on_list_selection_changed(row)
        else:
            page.clear_text_selection()
        page.trigger_auto_save()

    text = page.text_editor_widget.txt_overlay_text
    return PageUndo(page, read, write, [page.auto_save_needed, page.ai_filters_widget.txt_face_image_path.textChanged], log,
                    lambda: (text,) if page.selected_item is not None and not page.composing_new_text else ())


def audio_undo(page, log) -> PageUndo:
    fields = Fields(gain=page.volume.spin, target=page.volume.cb_target, replace=page.audio_fix.rb_replace,
                    denoise=page.cb_denoise)
    fix = page.audio_fix

    def read():
        return {"page": page.get_state(), "file": fix.audio_path, "fields": fields.read()}

    def write(state):
        fields.write({**state["fields"], "replace": fix.rb_replace.isChecked()})
        # One button of a pair cannot be switched off, only the other one on
        (fix.rb_replace if state["fields"]["replace"] else fix.rb_prevent).setChecked(True)
        fix.set_audio_path(state["file"])
        page.set_state(state["page"])
        page.segment_manager.selected_segment_index = -1
        page.segment_manager.txt_manual_start.clear()
        page.segment_manager.txt_manual_end.clear()

    # The slider sets the number without a signal, so both are listened to
    return PageUndo(page, read, write, [*fields.signals(), page.volume.slider.valueChanged, page.auto_save_needed,
                                        fix.btn_browse.clicked], log)


def crop_undo(page, log) -> PageUndo:
    overlay, right, follow = page.overlay_widget, page.right_layout, page.follow

    def read():
        box = overlay.crop_rect
        ratio = next(name for name, button in right.ratio_buttons.items() if button.isChecked())
        state = {"ratio": ratio, "size": (box.width(), box.height()), "place": (box.x(), box.y()), "face": None}
        if follow.active:  # the camera moves the box while the video plays; that is no change
            state.update(size=follow.camera.size, place=follow.offset, face=follow.path)
        return state

    def write(state):
        page.show_ratio(state["ratio"])
        if state["face"] is None:
            if follow.active:
                follow.stop()
            page.show_box(*state["place"], *state["size"])
        else:
            follow.resume(state["face"], state["size"], state["place"])

    return PageUndo(page, read, write, [page.edited, overlay.drag_finished, follow.changed,
                                        *(button.clicked for button in right.ratio_buttons.values())], log)


def resize_undo(page, log) -> PageUndo:
    right = page.right_layout
    resize, speed = right.resize_block, right.speed_block
    fields = Fields(rotate=right.rotate_block.rotate_options_dropdown, keep_ratio=resize.keep_aspect_ratio_checkbox,
                    speed_audio=speed.chk_audio, speed=speed.video_slider, audio_speed=speed.audio_slider,
                    fps=speed.spin_fps, keep=right.cut_block.spin_keep, period=right.cut_block.spin_period,
                    level=right.stabilize_block.cb_level, zoom=right.stabilize_block.spin_zoom,
                    fade_in=right.color_block.spin_fade_in, fade_out=right.color_block.spin_fade_out,
                    **right.color_block.sliders)

    def read():
        return {"fields": fields.read(), "size": resize.get_values(), "preview": page.previewed_rotation,
                "up": speed.rb_up.isChecked(), "fps_auto": speed.rb_fps_auto.isChecked(),
                "audio_follows": speed._audio_follows_video}

    def write(state):
        (speed.rb_up if state["up"] else speed.rb_slow).setChecked(True)  # sets the range of the speed slider
        (speed.rb_fps_auto if state["fps_auto"] else speed.rb_fps_manual).setChecked(True)
        fields.write(state["fields"])
        speed._audio_follows_video = state["audio_follows"]
        # Set together: with "keep ratio" each of them would change the other
        for box, value in zip((resize.width_spinbox, resize.height_spinbox), state["size"]):
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)
        if state["preview"] != page.previewed_rotation:
            page.on_preview_rotate(state["preview"])

    return PageUndo(page, read, write, [
        *fields.signals(), resize.width_spinbox.valueChanged, resize.height_spinbox.valueChanged, speed.rb_up.toggled,
        speed.rb_fps_auto.toggled, right.rotate_block.preview_rotate_requested], log)


def subtitle_undo(page, log) -> PageUndo:
    source = page.right_layout.source_block

    def write(state):
        row = source.selected_row()
        page.set_state(state)
        if 0 <= row < len(source.lines()):
            source.select_row(row)
        page.request_save()

    return PageUndo(page, page.get_state, write, [page.edited], log, lambda: (page.right_layout.edit_block.txt_text,))


def make_undo(window) -> list:
    """One per page, in the order of the pages. The Keyframes page has its own undo() and redo()."""
    makers = ((cut_undo, window.basic_tab), (watermark_undo, window.advance_tab), (audio_undo, window.audio_tab),
              (crop_undo, window.crop_tab), (resize_undo, window.resize_tab), (subtitle_undo, window.subtitle_tab))
    return [maker(page, window.log) for maker, page in makers]
