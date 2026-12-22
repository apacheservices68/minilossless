# Author: Banh Vinh (@apacheservices68)
"""12222026 The export settings button and dialog of the v2 window."""
import pytest

from app.services import export_options as eo
from app.services.export_options import ExportOptions
from app.ui_v2.export_settings import ExportButton, ExportDialog
from app.ui_v2.main_window_v2 import MainWindowV2


@pytest.fixture
def window(app):
    window = MainWindowV2()
    yield window
    window.cancel_all_jobs()
    window.close_video()
    window.close()


def test_one_choice_shown_on_the_pages_that_encode(window):
    pages = [window.tabs.widget(i) for i in range(window.tabs.count())]
    buttons = [page.findChildren(ExportButton) for page in pages]
    assert [len(found) for found in buttons] == [0, 1, 0, 1, 1, 1, 1]
    window.export_settings.set_options(eo.PRESETS["chat"])
    assert {found[0].text() for found in buttons if found} == {"Settings: Zalo"}
    assert eo.current() == eo.PRESETS["chat"]


def test_a_new_window_exports_as_the_source(window):
    assert eo.current() == eo.DEFAULT


def test_a_preset_fills_the_fields_and_a_changed_field_is_custom(app):
    dialog = ExportDialog(eo.DEFAULT)
    assert dialog.cb_preset.currentData() == "source" and dialog.options() == eo.DEFAULT
    dialog.cb_preset.setCurrentIndex(dialog.cb_preset.findData("tiktok"))
    dialog.on_preset()
    assert dialog.options() == ExportOptions(eo.HIGH, eo.H264, 1080)
    dialog.cb_codec.setCurrentIndex(1)
    dialog.show_preset()
    assert dialog.cb_preset.currentData() == "" and dialog.options().codec == eo.H265


@pytest.mark.parametrize("accept", [True, False])
def test_the_dialog_changes_the_choice_only_when_accepted(window, monkeypatch, accept):
    def answer(dialog):
        dialog.show_options(eo.PRESETS["youtube"])
        return int(accept)

    monkeypatch.setattr(ExportDialog, "exec", answer)
    window.crop_tab.findChild(ExportButton).click()
    assert eo.current() == (eo.PRESETS["youtube"] if accept else eo.DEFAULT)
