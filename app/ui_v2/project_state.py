# Author: Banh Vinh (@apacheservices68)
"""
12262026 The part of the project file that only v2 writes: the pages v1 never saved (crop, rotate, resize, speed, colour,
the options of Cut and Audio). A page is read and shown through its undo, which already knows its whole state. A page
left as it was when the video was opened is not written, so an untouched video keeps a clean file.
"""
import json
from copy import deepcopy

from PyQt6.QtCore import QObject, QTimer

from app.core.config_manager import EDITOR_KEY
from app.core.i18n import _
from app.core.project_file import read_project
from app.services.face_follow_service import Sample
from app.ui_v2.crop_follow import FacePath

VERSION = 1  # raise it when the meaning of a saved value changes
SAVE_DELAY_MS = 500
# Name in the file -> index of the page, and the parts of its state that the older keys of the file do not have.
# The choice of tracks is left out: it belongs to the streams of one file, not to the edit.
PAGES = {"cut": (0, ("fields",)), "audio": (2, ("fields", "file")), "crop": (3, None), "resize": (4, None)}
IN_PIXELS = ("crop", "resize")  # useless for a picture of another size


def to_plain(value):
    """As it comes back from JSON; the face path becomes rows of numbers."""
    if isinstance(value, FacePath):
        return [[[round(float(number), 3) for number in vars(sample).values()] for sample in run] for run in value.runs]
    if isinstance(value, dict):
        return {key: to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(item) for item in value]
    return value


def merged(state: dict, saved: dict) -> dict:
    """`state` with the saved values; a name missing in the file keeps its value, an unknown one is ignored."""
    result = dict(state)
    for key, value in saved.items():
        if key in state:
            both = isinstance(state[key], dict) and isinstance(value, dict)
            result[key] = merged(state[key], value) if both else value
    return result


class EditorState(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.untouched = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SAVE_DELAY_MS)
        self._timer.timeout.connect(window.save_project_state)
        for index, _parts in PAGES.values():
            window.page_undo[index].changed.connect(self._timer.start)

    def page(self, name: str) -> dict:
        index, parts = PAGES[name]
        state = self.window.page_undo[index].read()
        return to_plain({key: value for key, value in state.items() if parts is None or key in parts})

    def start(self):
        """A video was just opened: this is what an untouched page looks like."""
        self.untouched = {name: self.page(name) for name in PAGES}

    def is_edited(self, name: str) -> bool:
        return self.page(name) != self.untouched.get(name)

    def flush(self):
        """Save now what still waits for the timer."""
        for index, _parts in PAGES.values():
            self.window.page_undo[index].record()
        if self._timer.isActive():
            self._timer.stop()
            self.window.save_project_state()

    def read(self) -> dict:
        pages = {name: self.page(name) for name in PAGES}
        pages = {name: state for name, state in pages.items() if state != self.untouched.get(name)}
        if not pages:
            return {}
        return {"version": VERSION, "picture": to_plain(self.window.crop_tab.picture_size()), **pages}

    def restore(self, video_path: str):
        saved = read_project(video_path).get(EDITOR_KEY)
        if not isinstance(saved, dict):
            return
        if saved.get("version") != VERSION:
            self.window.log(_("The project file comes from another version of the app: crop, resize and speed were not restored."))
            return
        same_picture = saved.get("picture") == to_plain(self.window.crop_tab.picture_size())
        for name, (index, _parts) in PAGES.items():
            if not isinstance(saved.get(name), dict) or (name in IN_PIXELS and not same_picture):
                continue
            undo = self.window.page_undo[index]
            before = deepcopy(undo.read())
            try:
                state = merged(before, saved[name])
                if name == "crop" and state["face"] is not None:
                    state["face"] = FacePath([[Sample(*row) for row in run] for run in state["face"]])
                undo.write(state)
            except (AttributeError, IndexError, KeyError, StopIteration, TypeError, ValueError) as e:
                undo.write(before)
                self.window.log(_("Part of the project file could not be read ({name}): {error}").format(name=name, error=e))
