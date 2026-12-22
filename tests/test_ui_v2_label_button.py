# Author: Banh Vinh (@apacheservices68)
"""12212026 LabelButton behaves like IconButton for the v1 code, with words instead of emoji."""
import app.ui.components.audio.volume_widget as volume_module
from app.ui.components.icon_button import IconButton
from app.ui_v2.label_button import LabelButton, label_buttons


def test_constructor_and_set_text(app):
    button = LabelButton("🚀", "Run Export Process")
    assert button.text() == "Run export" and button.toolTip() == "Run Export Process"
    button.setText("⏳")
    assert button.text() == "Working..."
    button.setText("35%")
    assert button.text() == "35%"
    button.setText("🚀")
    assert button.text() == "Run export"


def test_logical_states(app):
    button = LabelButton("Play", states={"Play": ("▶️", "Play (Space)"), "Pause": ("⏸️", "Pause (Space)")})
    assert button.text() == "Play" and button.toolTip() == "Play (Space)"
    button.setText("Pause")
    assert button.text() == "Pause" and button.toolTip() == "Pause (Space)"


def test_no_fixed_size(app):
    assert LabelButton("🚀").minimumWidth() == 0


def test_context_swaps_the_name_and_puts_it_back(app):
    original = volume_module.IconButton
    assert original is IconButton
    with label_buttons(volume_module):
        widget = volume_module.VolumeWidget()
        assert isinstance(widget.btn_run, LabelButton)
        assert widget.btn_run.text() == "Apply volume"
    assert volume_module.IconButton is original
    assert isinstance(volume_module.VolumeWidget().btn_run, IconButton)


def test_context_restores_the_name_after_an_error(app):
    original = volume_module.IconButton
    try:
        with label_buttons(volume_module):
            raise RuntimeError("x")
    except RuntimeError:
        pass
    assert volume_module.IconButton is original
