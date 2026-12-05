# Author: Banh Vinh (@apacheservices68)
import ast
import json
import pathlib
import re

import pytest
from babel.messages.extract import extract_from_dir
from babel.messages.mofile import read_mo
from babel.messages.pofile import read_po
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtWidgets import QAbstractButton, QGroupBox, QLabel, QLineEdit

from app.core import i18n, user_cache
from app.core.i18n import _
from app.ui import main_window as main_window_module
from app.ui.components import language_dialog
from app.ui.components.audio.audio_processing_tab import AudioProcessingTab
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


@pytest.mark.parametrize("pick,expected", [("vi", "vi"), ("en", "en"), (None, "en")])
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
    monkeypatch.setattr(QMediaPlayer, "setSource", lambda player, url: None)
    windows = []

    def make(code):
        i18n.set_language(code)
        windows.append(MainWindow())
        return windows[-1]

    yield make
    for window in windows:
        window.reset_workspace()


def visible_texts(widget):
    texts = []
    for child in widget.findChildren((QAbstractButton, QGroupBox, QLabel, QLineEdit)):
        if isinstance(child, QGroupBox):
            texts.append(child.title())
        elif isinstance(child, QLineEdit):
            texts.append(child.placeholderText())
        else:
            texts.append(child.text())
        texts.append(child.toolTip())
    table = widget.segment_manager.table_segments
    texts += [table.horizontalHeaderItem(i).text() for i in range(table.columnCount())]
    return [text for text in texts if re.search(r"[A-Za-zÀ-ỹ]{2}", text)]


@pytest.mark.parametrize("code", TRANSLATED)
def test_audio_tab_has_no_english_left(make_window, code):
    english = set(visible_texts(make_window("en").audio_tab))
    window = make_window(code)
    translated = set(visible_texts(window.audio_tab))
    assert english and translated
    assert not english & translated, english & translated
    assert window.tabs.tabText(2) == "Xử lý âm thanh"


def test_english_audio_tab_has_no_vietnamese(make_window):
    texts = visible_texts(make_window("en").audio_tab)
    assert not [t for t in texts if re.search(r"[ăâđêôơư]|Nhấn", t)]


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


def test_changing_language_restarts_after_confirmation(switching):
    window, calls = switching
    window.language_actions["vi"].trigger()
    assert user_cache.load_language() == "vi"
    assert calls["asked"] == 1 and calls["restarted"] == 1


def test_declining_the_restart_changes_nothing(switching):
    window, calls = switching
    calls["answer"] = False
    window.change_language("vi")
    assert user_cache.load_language() == "en" and calls["restarted"] == 0


def test_while_processing_the_language_is_only_saved(switching):
    window, calls = switching
    calls["busy"] = True
    window.change_language("vi")
    assert user_cache.load_language() == "vi"
    assert calls["asked"] == 0 and calls["restarted"] == 0
    assert i18n.current_language() == "en"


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


def test_source_run_restarts_the_same_script():
    from app.core import restart
    program, arguments = restart.restart_command()
    assert program and pathlib.Path(arguments[0]).is_absolute()
