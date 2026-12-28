# Author: Banh Vinh (@apacheservices68)
"""12212026 Start-up choice between the classic (v1) and the new (v2) interface."""
import sys

import pytest

from app.ui.main_window import MainWindow
from app.ui_v2 import launcher
from app.ui_v2.main_window_v2 import MainWindowV2


def test_choice_from_args():
    assert launcher.choice_from_args(["main.py"]) == ""
    assert launcher.choice_from_args(["main.py", "--ui", "v2"]) == "v2"
    assert launcher.choice_from_args(["main.py", "--ui=v1"]) == "v1"
    assert launcher.choice_from_args(["main.py", "--ui", "v9"]) == ""
    assert launcher.choice_from_args(["main.py", "--ui"]) == ""


def test_with_choice_replaces_the_old_value_and_keeps_other_arguments():
    assert launcher.with_choice(["main.py"], "v2") == ["main.py", "--ui", "v2"]
    assert launcher.with_choice(["main.py", "--ui", "v2", "x"], "v1") == ["main.py", "--ui", "v1", "x"]
    assert launcher.with_choice(["main.py", "--ui=v1"], "v2") == ["main.py", "--ui", "v2"]


def test_dialog_buttons(app):
    dialog = launcher.UiChoiceDialog()
    assert dialog.choice == "v1"  # closing without a click keeps the classic interface
    dialog.btn_try.click()
    assert dialog.choice == "v2"
    dialog = launcher.UiChoiceDialog()
    dialog.btn_classic.click()
    assert dialog.choice == "v1"


def test_dialog_has_no_remember_option(app):
    from PyQt6.QtWidgets import QCheckBox
    assert not launcher.UiChoiceDialog().findChildren(QCheckBox)


@pytest.mark.parametrize("arguments", [[], ["--ui", "v1"], ["--ui=v1"], ["--ui", "v2"]])
def test_v1_is_switched_off(app, monkeypatch, arguments):
    monkeypatch.setattr(launcher, "ask_choice", lambda: pytest.fail("must not ask"))
    window = launcher.start_window(["main.py", *arguments])
    assert isinstance(window, MainWindowV2)
    entries = [action.text() for menu in window.menuBar().actions() for action in menu.menu().actions()]
    assert entries and not [text for text in entries if "v1" in text]
    window.close_video()


def test_start_window_skips_the_question_with_an_argument(app, monkeypatch):
    monkeypatch.setattr(launcher, "V1_ENABLED", True)
    monkeypatch.setattr(launcher, "ask_choice", lambda: pytest.fail("must not ask"))
    window = launcher.start_window(["main.py", "--ui", "v2"])
    assert isinstance(window, MainWindowV2)
    window.close_video()
    window = launcher.start_window(["main.py", "--ui", "v1"])
    assert type(window) is MainWindow
    window.close_video()


def test_start_window_asks_without_an_argument(app, monkeypatch):
    monkeypatch.setattr(launcher, "V1_ENABLED", True)
    monkeypatch.setattr(launcher, "ask_choice", lambda: "v2")
    window = launcher.start_window(["main.py"])
    assert isinstance(window, MainWindowV2)
    window.close_video()


def test_switch_restarts_with_the_other_interface(app, monkeypatch):
    window = launcher.create_window("v2")
    seen = []
    monkeypatch.setattr(MainWindowV2, "restart_app", lambda self: seen.append(list(sys.argv)))
    monkeypatch.setattr(sys, "argv", ["main.py", "--ui", "v2"])
    window.switch_to_classic.emit()
    assert seen == [["main.py", "--ui", "v1"]]
    window.close_video()
