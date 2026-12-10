# Author: Banh Vinh (@apacheservices68)
import ast
import json
import pathlib
import re

import pytest
from babel.messages.extract import extract_from_dir
from babel.messages.mofile import read_mo
from babel.messages.pofile import read_po
from app.ui.components.safe_media_player import SafeMediaPlayer
from PyQt6.QtWidgets import (
    QAbstractButton, QComboBox, QGroupBox, QLabel, QLineEdit, QProgressBar, QSpinBox, QTableWidget, QWidget
)

from app.core import i18n, user_cache
from app.core.i18n import _
from app.ui import main_window as main_window_module
from app.ui.components import language_dialog
from app.ui.tracks_dialog import TracksDialog
from app.ui.main_window import MainWindow

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCALE = ROOT / "assets" / "locales" / "vi" / "LC_MESSAGES"
TRANSLATED = [code for code in i18n.LANGUAGES if code != i18n.DEFAULT_LANGUAGE]


def source_messages():
    found = extract_from_dir(str(ROOT / "app"), keywords={"_": None, "N_": None})
    return {message for _file, _line, message, _comments, _context in found}


def catalog():
    with open(LOCALE / "app.po", "rb") as f:
        return read_po(f, locale="vi")


def placeholders(text):
    return sorted(re.findall(r"\{[^{}]*\}", text))


def test_every_message_is_translated_with_the_same_placeholders():
    po = catalog()
    for message in source_messages():
        entry = po.get(message)
        assert entry is not None and entry.string and not entry.fuzzy, f"not translated: {message!r}"
        assert placeholders(message) == placeholders(entry.string), message


def test_compiled_catalog_is_up_to_date():
    with open(LOCALE / "app.mo", "rb") as f:
        compiled = read_mo(f)
    for entry in catalog():
        if entry.id:
            assert compiled.get(entry.id) is not None, f"run scripts/i18n.sh: {entry.id!r}"
            assert compiled.get(entry.id).string == entry.string, f"run scripts/i18n.sh: {entry.id!r}"


def test_underscore_is_not_reused_where_it_translates():
    """12052026 'path, _ = ...' would hide the translate function inside that scope."""
    for path in (ROOT / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = any(isinstance(node, ast.ImportFrom) and node.module == "app.core.i18n"
                      and any(alias.name == "_" for alias in node.names) for node in ast.walk(tree))
        if not imports:
            continue
        for node in ast.walk(tree):
            rebound = (isinstance(node, ast.Name) and node.id == "_" and isinstance(node.ctx, ast.Store)) \
                or (isinstance(node, ast.arg) and node.arg == "_")
            assert not rebound, f"{path}:{node.lineno}"


def test_unknown_language_falls_back_to_english():
    i18n.set_language("xx")
    assert i18n.current_language() == "en"
    assert _("Open Video") == "Open Video"
    i18n.set_language("vi")
    assert _("Open Video") == "Mở video"


@pytest.mark.parametrize("pick,expected", [("vi", "vi"), (None, "en")])
def test_first_run_asks_once_and_saves(app, monkeypatch, pick, expected):
    shown = []

    def answer(dialog):
        shown.append(dialog)
        if pick:
            dialog.buttons[pick].click()
        else:
            dialog.reject()

    monkeypatch.setattr(language_dialog.LanguageDialog, "exec", answer)
    assert language_dialog.init_language() == expected
    assert language_dialog.init_language() == expected
    assert len(shown) == 1
    assert user_cache.load_language() == expected and i18n.current_language() == expected


def test_damaged_language_file_asks_again(app, monkeypatch):
    user_cache.save_language("vi")
    with open(user_cache.language_path(), "w", encoding="utf-8") as f:
        json.dump(["broken"], f)
    assert user_cache.load_language() is None


@pytest.fixture
def make_window(app, monkeypatch):
    monkeypatch.setattr(SafeMediaPlayer, "setSource", lambda player, url: None)
    windows = []

    def make(code):
        i18n.set_language(code)
        windows.append(MainWindow())
        return windows[-1]

    yield make
    for window in windows:
        window.reset_workspace()


# 12052026 Names, formats and codes that read the same in every language
SAME_IN_ALL = re.compile(r"^(⚡ CUDA|CUDA|JPG|PNG|Codec|Metadata|ID|\[filename\].*|[0-9:. /]+|My Watermark|Mini LosslessCut)$")


def visible_texts(widget):
    texts = []
    for child in widget.findChildren(QWidget):
        texts.append(child.toolTip())
        if isinstance(child, QGroupBox):
            texts.append(child.title())
        elif isinstance(child, QLineEdit):
            texts.append(child.placeholderText())
        elif isinstance(child, (QAbstractButton, QLabel)):
            texts.append(child.text())
        elif isinstance(child, QComboBox):
            texts += [child.itemText(i) for i in range(child.count())]
        elif isinstance(child, QTableWidget):
            texts += [child.horizontalHeaderItem(i).text() for i in range(child.columnCount())]
        elif isinstance(child, QSpinBox):
            texts.append(child.suffix())
        elif isinstance(child, QProgressBar):
            texts.append(child.format())
    return {t for t in texts if re.search(r"[A-Za-zÀ-ỹ]{2}", t) and not SAME_IN_ALL.match(t)}


TABS = ["basic_tab", "advance_tab", "audio_tab", "crop_tab", "resize_tab"]


def test_every_tab_follows_the_language(make_window):
    windows = {code: make_window(code) for code in ["en", *TRANSLATED]}
    for name in TABS:
        english = visible_texts(getattr(windows["en"], name))
        assert english, name
        assert not [t for t in english if re.search(r"[ăâđêôơưạảấầậắằặẹẻếềệịỉọỏốồộớờợụủứừựỳỵ]", t, re.I)], name
        for code in TRANSLATED:
            translated = visible_texts(getattr(windows[code], name))
            assert translated and not english & translated, (name, english & translated)


def test_tracks_dialog_and_internal_values_in_every_language(make_window):
    for code in ("en", "vi"):
        window = make_window(code)
        dialog = TracksDialog([{"index": 0, "codec_type": "video", "codec_name": "h264", "tags": {}}], window)
        assert dialog.windowTitle() == ("Quản lý track" if code == "vi" else "Track Management")
        rotate = window.resize_tab.right_layout.rotate_block
        values = []
        for index in range(rotate.rotate_options_dropdown.count()):
            rotate.rotate_options_dropdown.setCurrentIndex(index)
            values.append(rotate.get_values())
        assert values == ["None", "Rotate 90°", "Rotate 180°", "Rotate 270°", "Horizontal Flip", "Vertical Flip"]
        filters = window.advance_tab.ai_filters_widget
        filters.set_state({"face_blur_type": "Ellipse", "face_blur_style": "Pixel"})
        state = filters.get_state()
        assert (state["face_blur_type"], state["face_blur_style"]) == ("Ellipse", "Pixel")
        export = window.basic_tab.segments_widget.cb_export_mode
        assert [export.itemData(i) for i in range(export.count())] == ["separate", "merge"]
        assert window.basic_tab.cb_position.itemData(0) == "top_left"


@pytest.fixture
def switching(make_window, monkeypatch):
    window = make_window("en")
    calls = {"asked": 0, "restarted": 0, "answer": True, "busy": False}

    def ask(title, text):
        calls["asked"] += 1
        return calls["answer"]

    def start():
        calls["restarted"] += 1
        return True

    monkeypatch.setattr(window, "ask_yes_no", ask)
    monkeypatch.setattr(window, "has_running_jobs", lambda: calls["busy"])
    monkeypatch.setattr(main_window_module.restart, "start_new_instance", start)
    user_cache.save_language("en")
    return window, calls


def test_changing_language(switching):
    # declining the restart changes nothing
    window, calls = switching
    calls["answer"] = False
    window.change_language("vi")
    assert user_cache.load_language() == "en" and calls["restarted"] == 0
    user_cache.save_language("en")
    calls.update(asked=0, restarted=0, answer=True, busy=False)
    # while processing the language is only saved
    window, calls = switching
    calls["busy"] = True
    window.change_language("vi")
    assert user_cache.load_language() == "vi"
    assert calls["asked"] == 0 and calls["restarted"] == 0
    assert i18n.current_language() == "en"
    user_cache.save_language("en")
    calls.update(asked=0, restarted=0, answer=True, busy=False)
    # changing language restarts after confirmation
    window, calls = switching
    window.language_actions["vi"].trigger()
    assert user_cache.load_language() == "vi"
    assert calls["asked"] == 1 and calls["restarted"] == 1


def test_clear_cache_saves_english_and_leaves_the_app_alone(make_window, monkeypatch):
    user_cache.save_language("vi")
    user_cache.save_delete_choice(True, True)
    window = make_window("vi")
    monkeypatch.setattr(window, "ask_yes_no", lambda *args: pytest.fail("must not ask"))

    window.btn_clear_cache.click()

    assert user_cache.load_language() == "en"
    assert user_cache.load_delete_choice() is None
    assert i18n.current_language() == "vi"
    window.check_saved_language()
    assert window.language_actions["en"].isChecked() and not window.language_actions["vi"].isChecked()


def test_restart_command_and_both_platforms(monkeypatch):
    # source run restarts the same script
    from app.core import restart
    program, arguments = restart.restart_command()
    assert program and pathlib.Path(arguments[0]).is_absolute()
    # posix restart replaces the process after the event loop
    from app.core import restart
    calls = []
    monkeypatch.setattr(restart.sys, "platform", "linux")
    monkeypatch.setattr(restart.os, "execv", lambda program, args: calls.append((program, args)))
    monkeypatch.setattr(restart.QProcess, "startDetached", lambda *a: pytest.fail("must not detach"))

    assert restart.start_new_instance()
    assert calls == []
    restart.run_pending_restart()
    program, arguments = restart.restart_command()
    assert calls == [(program, [program, *arguments])]
    # 12052026 A request is used only once
    restart.run_pending_restart()
    assert len(calls) == 1
    # windows restart starts a detached copy
    from app.core import restart
    started = []
    monkeypatch.setattr(restart.sys, "platform", "win32")
    monkeypatch.setattr(restart.QProcess, "startDetached", lambda *a: started.append(a) or (True, 1))
    monkeypatch.setattr(restart.os, "execv", lambda *a: pytest.fail("must not exec"))

    assert restart.start_new_instance()
    restart.run_pending_restart()
    assert len(started) == 1
