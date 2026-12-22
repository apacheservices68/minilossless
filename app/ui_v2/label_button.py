# Author: Banh Vinh (@apacheservices68)
"""
12212026 Text buttons in place of the emoji-only IconButton, for v1 widgets reused in v2.

The v1 widgets build `IconButton("🚀", tooltip)` and later call setText("🚀") / setText("⏳") / setText("35%") on
it. LabelButton has the same constructor and setText, but shows a short word where v1 shows an emoji. While a v1
widget is created inside `label_buttons(module, ...)`, that module's name IconButton points to LabelButton; the v1
files are not changed.
"""
from contextlib import contextmanager

from PyQt6.QtWidgets import QLabel, QPushButton

from app.core.i18n import N_, _

# Emoji used by the v1 buttons -> the word v2 shows (translated when shown)
LABELS = {
    "🚀": N_("Run export"), "🔊": N_("Apply volume"), "📏": N_("Normalise"), "🎞️": N_("Run audio fix"),
    "📂": N_("Browse..."), "➕": N_("Add"), "✏️": N_("Update"), "🗑️": N_("Delete"), "⚡": N_("Export"),
    "🔗": N_("Merge"), "💧": N_("Apply"), "🔇": N_("Find speech"), "⏳": N_("Working..."), "✂️": N_("Crop"), "↩️": N_("Reset"), "📐": N_("Resize"), "🔄": N_("Rotate"), "👁️": N_("Preview"),
    "⏩": N_("Apply speed"), "🎥": N_("Stabilize"), "🎬": N_("Burn subtitles"), "⏱️": N_("Now"), "✔️": N_("Update line"),
    "🧹": N_("Clear all"), "🎯": N_("Reset position"), "🖼️": N_("Add image"),
    "🅣": N_("Text"), "▦": N_("Pixelate"), "◆": N_("Add key"), "◇": N_("Remove key"),
    "🙂": N_("Follow face"), "⏹️": N_("Stop"),
    "⏮️": N_("Prev key"), "⏭️": N_("Next key"),
    "Idle": N_("Run AI export"), "Processing": N_("Working..."), "❓": N_("Help"),
}


# The emoji that v1 uses as the label of a form row -> the word v2 shows
FIELD_WORDS = {"➡️": N_("X"), "⬇️": N_("Y"), "↔️": N_("Width"), "↕️": N_("Height"), "🎚️": N_("Strength"),
               "🔍": N_("Zoom"),
               "🔤": N_("Text"), "🔠": N_("Size"), "🔄": N_("Rotation"), "🎨": N_("Colour"), "🔲": N_("Border"),
               "💧": N_("Opacity"), "🔷": N_("Shape"), "💪": N_("Strength"), "🖼️": N_("Image")}


def wordify_labels(widget, extra=None):
    """Replace the emoji-only row labels inside a v1 widget by words (`extra` overrides the common words)."""
    words = {**FIELD_WORDS, **(extra or {})}
    for label in widget.findChildren(QLabel):
        if label.text() in words:
            label.setText(_(words[label.text()]))


class LabelButton(QPushButton):
    """Same constructor and setText as IconButton, but with words and no fixed size."""

    def __init__(self, text, tooltip="", states=None, parent=None):
        super().__init__(parent)
        self._states = states or {}
        self.setToolTip(tooltip)
        self.setText(text)

    def set_states(self, states: dict):
        """12222026 Replace the logical states (text -> (icon, tooltip)) and show the current one again."""
        current = next((name for name, (icon, _tip) in self._states.items() if self.text() in (name, icon)), None)
        self._states = states
        if current in states:
            self.setText(current)

    def setText(self, text):
        if text in self._states:  # a logical state such as "Play" / "Pause": the tooltip follows the state
            self.setToolTip(self._states[text][1])
        if text in LABELS:
            text = _(LABELS[text])
        super().setText(text)


@contextmanager
def label_buttons(*modules):
    """Inside the block, `IconButton` in each given module is LabelButton."""
    originals = [(module, module.IconButton) for module in modules]
    for module in modules:
        module.IconButton = LabelButton
    try:
        yield
    finally:
        for module, original in originals:
            module.IconButton = original
