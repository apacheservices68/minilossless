# Author: Banh Vinh (@apacheservices68)
import os
import json
import pytest
from unittest.mock import MagicMock

from app.core.config_manager import (
    save_project_state,
    load_project_state,
    reset_workspace,
)

class MockMainWindow:
    def __init__(self):
        self.selected_video_path = None
        self.log = MagicMock()
        self.reset_workspace = MagicMock()
        
        # Basic Tab Mock
        self.basic_tab = MagicMock()
        self.basic_tab.segments = [
            {"start": 0.0, "end": 10.0},
            {"start": 15.5, "end": 20.0}
        ]
        self.basic_tab.player = MagicMock()
        self.basic_tab.list_widget = MagicMock()
        self.basic_tab.update_segments_table_without_save = MagicMock()
        
        # Advance Tab Mock
        self.advance_tab = MagicMock()
        self.advance_tab.chk_cuda = MagicMock()
        self.advance_tab.chk_cuda.isChecked.return_value = True
        
        # Face Blur Mocks
        self.advance_tab.chk_face_blur = MagicMock()
        self.advance_tab.chk_face_blur.isChecked.return_value = False
        
        self.advance_tab.cb_face_blur_type = MagicMock()
        self.advance_tab.cb_face_blur_type.currentData.return_value = "Square"
        self.advance_tab.cb_face_blur_type.findData.return_value = 0  # Return an int instead of a MagicMock
        
        self.advance_tab.cb_face_blur_style = MagicMock()
        self.advance_tab.cb_face_blur_style.currentData.return_value = "Gaussian"
        self.advance_tab.cb_face_blur_style.findData.return_value = 0  # Return an int instead of a MagicMock
        
        self.advance_tab.spin_face_blur_strength = MagicMock()
        self.advance_tab.spin_face_blur_strength.value.return_value = 10
        self.advance_tab.spin_face_blur_pct = MagicMock()
        self.advance_tab.spin_face_blur_pct.value.return_value = 15
        
        # Background Blur Mocks
        self.advance_tab.chk_bg_blur = MagicMock()
        self.advance_tab.chk_bg_blur.isChecked.return_value = True
        self.advance_tab.spin_bg_strength = MagicMock()
        self.advance_tab.spin_bg_strength.value.return_value = 85
        
        # Overlays & Scene Mocks
        self.advance_tab.overlay_items = []
        self.advance_tab.scene = MagicMock()
        self.advance_tab.list_overlays = MagicMock()
        self.advance_tab.app_font_family = "Arial"
        self.advance_tab.get_state.return_value = {
            "texts": [{"text": "Logo Text"}],
            "images": [{"path": "/x/logo.png", "quad": [0, 0, 1, 0, 1, 1, 0, 1], "opacity": 1.0, "z": 1}],
            "ai_filters": {"cuda": True, "bg_blur": True, "bg_blur_strength": 85},
        }

        # Audio Tab Mock
        self.audio_tab = MagicMock()
        self.audio_tab.get_state.return_value = {"segments": []}


def test_reset_workspace():
    """
    Test reset_workspace clears video path.
    """
    mw = MockMainWindow()
    reset_workspace(mw)
    
    assert mw.selected_video_path == ""


def test_save_load_project_state(tmp_path):
    """
    Test save_project_state and load_project_state using tmp_path directory.
    """
    mw = MockMainWindow()
    
    # Path inside pytest tmp_path
    video_file = tmp_path / "test_video.mp4"
    video_file.touch()
    video_path = str(video_file)
    
    mw.selected_video_path = video_path
    
    # Save State
    save_project_state(mw)
    
    json_path = str(tmp_path / "test_video.json")
    assert os.path.exists(json_path)
    
    # Verify JSON Content
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    assert data["video_path"] == video_path
    assert data["hardware_acceleration"] is True
    assert data["bg_blur"]["enabled"] is True
    assert data["bg_blur"]["amount"] == 85
    assert len(data["watermarks"]["advance_overlays"]) == 1
    assert data["watermarks"]["advance_overlays"][0]["text"] == "Logo Text"
    assert data["watermarks"]["advance_images"][0]["path"] == "/x/logo.png"

    load_project_state(mw, video_path)

    state = mw.advance_tab.set_state.call_args[0][0]
    assert state["ai_filters"]["cuda"] is True
    assert state["ai_filters"]["bg_blur"] is True
    assert state["ai_filters"]["bg_blur_strength"] == 85
    assert state["texts"] == [{"text": "Logo Text"}]
    assert state["images"][0]["path"] == "/x/logo.png"
    mw.audio_tab.set_state.assert_called_once_with({"segments": []})


def test_images_survive_closing_and_reopening_the_video(app, tmp_path):
    """Save from a real watermark tab, reset the workspace (Ctrl+W), then load the project again."""
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QColor, QImage
    from app.ui.advance_watermark_tab import AdvanceWatermarkTab
    from app.ui.overlay.image_overlay_item import ImageOverlayItem

    picture = QImage(80, 40, QImage.Format.Format_ARGB32)
    picture.fill(QColor("red"))
    picture_path = str(tmp_path / "logo.png")
    picture.save(picture_path)

    mw = MockMainWindow()
    video_file = tmp_path / "clip.mp4"
    video_file.touch()
    mw.selected_video_path = str(video_file)
    tab = AdvanceWatermarkTab()
    mw.advance_tab = tab

    tab.text_editor_widget.txt_overlay_text.setText("Title")
    tab.add_new_text_overlay()
    image = ImageOverlayItem.from_file(picture_path)
    image.set_quad([QPointF(10, 10), QPointF(210, 30), QPointF(190, 120), QPointF(0, 100)])
    image.apply_properties({"opacity": 0.6})
    tab._add_overlay_item(image)
    saved = [(i.kind, [(round(p.x()), round(p.y())) for p in i.quad()] if i.kind == "image" else None)
             for i in tab.overlay_items]

    save_project_state(mw)
    tab.reset_tab()
    assert tab.overlay_items == []
    load_project_state(mw, str(video_file))

    restored = [(i.kind, [(round(p.x()), round(p.y())) for p in i.quad()] if i.kind == "image" else None)
                for i in tab.overlay_items]
    assert restored == saved
    assert tab.overlay_items[1].opacity_val == 0.6
