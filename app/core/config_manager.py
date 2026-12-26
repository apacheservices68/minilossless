# Author: Banh Vinh (@apacheservices68)
import os
import json
from PyQt6.QtCore import QUrl, QSizeF, Qt
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from PyQt6.QtWidgets import QLineEdit,QApplication
from app.services.ffmpeg_service import format_seconds_to_time, parse_time_to_seconds
from app.core.i18n import _

def reset_workspace(main_window):
    """
    Reset all workspaces (Basic and Advanced tabs) to default empty states.
    """
    main_window.selected_video_path = ""
    
    # 1. Reset BasicCutTab
    main_window.basic_tab.cancel_jobs()
    main_window.basic_tab.video_player_widget.player.setSource(QUrl())
    main_window.basic_tab.selected_video_path = ""
    main_window.basic_tab.video_source_widget.set_video_path("")
    main_window.basic_tab.video_player_widget.slider_timeline.setRange(0, 0)
    main_window.basic_tab.video_player_widget.slider_timeline.setValue(0)
    main_window.basic_tab.video_player_widget.lbl_time.setText("00:00:00.000 / 00:00:00.000")
    main_window.basic_tab.video_player_widget.btn_play_pause.setText("Play")
    main_window.basic_tab.segments = []
    main_window.basic_tab.update_segments_table_without_save()
    main_window.basic_tab.clear_keyframes()
    main_window.basic_tab.track_control_widget.tracks = []
    main_window.basic_tab.update_tracks_button()
    main_window.basic_tab.segments_widget.txt_manual_start.setText("")
    main_window.basic_tab.segments_widget.txt_manual_end.setText("")
    main_window.basic_tab.txt_watermark.setText("")
    main_window.basic_tab.cb_position.setCurrentIndex(0)
    main_window.basic_tab.img_watermark_widget.reset_ui()
    
    # 2. Reset AdvanceWatermarkTab
    main_window.advance_tab.reset_tab()

    # 3. Reset SnapshotTab
    if hasattr(main_window, 'snapshot_tab'):
        main_window.snapshot_tab.reset_tab()

    # 4. Reset MetadataTab
    if hasattr(main_window, 'metadata_tab'):
        main_window.metadata_tab.reset_tab()
    
    QApplication.processEvents()

    # 5. Reset AudioProcessingTab
    if hasattr(main_window, 'audio_tab'):
        main_window.audio_tab.reset_ui()

    # 6. Reset CropTab
    if hasattr(main_window, 'crop_tab'):
        main_window.crop_tab.reset_ui()

    # 7. Reset ResizeRotateTab 
    if hasattr(main_window, 'resize_tab'):
        main_window.resize_tab.reset_ui()

    # 8. Reset SubtitleTab
    if hasattr(main_window, 'subtitle_tab'):
        main_window.subtitle_tab.reset_ui()

    # 9. Reset KeyframeTab
    if hasattr(main_window, 'keyframe_tab'):
        main_window.keyframe_tab.reset_ui()

    QApplication.processEvents()


EDITOR_KEY = "editor"  # 12262026 what only the v2 pages know: crop, rotate, resize, speed and so on


def read_project(video_path: str) -> dict:
    """12262026 The project file of a video; empty when there is none or it cannot be read."""
    try:
        with open(os.path.splitext(video_path)[0] + ".json", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_project_state(main_window):
    """
    Save the current project state of the MainWindow to a JSON file.
    Keeps the original 6-key JSON structure exactly as it is.
    """
    video_path = main_window.selected_video_path
    if not video_path:
        return
    
    json_path = os.path.splitext(video_path)[0] + ".json"
    
    # 1. basic_cut
    cuts = []
    for seg in main_window.basic_tab.segments:
        start_str = format_seconds_to_time(seg["start"], include_ms=True)
        end_str = format_seconds_to_time(seg["end"], include_ms=True)
        cuts.append({"start": start_str, "end": end_str})
    
    basic_cut_data = {
        "enabled": len(cuts) > 0,
        "cuts": cuts
    }
    
    # 2. Safely get the data from advance_tab (do NOT access UI widgets directly)
    adv_state = main_window.advance_tab.get_state()
    ai_filters = adv_state.get("ai_filters", {})
    
    # 3. Assemble the original 6-key structure
    data = {
        "video_path": video_path,
        "hardware_acceleration": ai_filters.get("cuda", False),
        "basic_cut": basic_cut_data,
        "watermarks": {
            "top_text": None,
            "mid_text": None,
            "bot_text": None,
            "advance_overlays": adv_state.get("texts", []),
            # 12062026 Pictures are kept next to the texts; an older file simply has no such key
            "advance_images": adv_state.get("images", [])
        },
        "face_blur": {
            "enabled": ai_filters.get("face_blur", False),
            "shape": ai_filters.get("face_blur_type", "Square"),
            "style": ai_filters.get("face_blur_style", "Gaussian"),
            "strength": ai_filters.get("face_blur_strength", 15),
            "pad_ratio": (ai_filters.get("face_blur_pct", 0) / 100.0)
        },
        "bg_blur": {
            "enabled": ai_filters.get("bg_blur", False),
            "amount": ai_filters.get("bg_blur_strength") if ai_filters.get("bg_blur") else None
        },
        "audio_processing": main_window.audio_tab.get_state()
    }
    # 12062026 Only when there are lines, so a video without subtitles keeps a clean file
    if hasattr(main_window, "subtitle_tab"):
        subtitle_state = main_window.subtitle_tab.get_state()
        if subtitle_state["lines"]:
            data["subtitles"] = subtitle_state
    # 12062026 Same for the keyframed layers: its own key, the old watermark keys are not touched
    if hasattr(main_window, "keyframe_tab"):
        keyframe_state = main_window.keyframe_tab.get_state()
        if keyframe_state["layers"]:
            data["keyframe_watermarks"] = keyframe_state
    # 12262026 v2 tells its part; v1 does not know it and must not lose it
    if hasattr(main_window, "editor_state"):
        editor = main_window.editor_state()
    else:
        editor = read_project(video_path).get(EDITOR_KEY)
    if editor:
        data[EDITOR_KEY] = editor
    
    try:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        main_window.log(_("Project state saved to {name}").format(name=os.path.basename(json_path)))
    except Exception as e:
        main_window.log(_("Failed to save project state: {error}").format(error=e))

def load_project_state(main_window, video_path):
    """
    Safely load the project state from the original 6-key JSON file into the UI.
    """
    if not video_path:
        return
        
    json_path = os.path.splitext(video_path)[0] + ".json"
    
    if not os.path.exists(json_path):
        main_window.log(_("No JSON project file found at {path}. Starting with a clean state.").format(path=json_path))
        return
        
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        main_window.log(_("Failed to read project JSON: {error}").format(error=e))
        return
        
    main_window.log(_("Loading project state from {name}").format(name=os.path.basename(json_path)))
    
    # 1. Restore basic_cut
    basic_cut = data.get("basic_cut")
    if isinstance(basic_cut, dict):
        cuts = basic_cut.get("cuts", [])
        main_window.basic_tab.segments = []
        for cut in cuts:
            if isinstance(cut, dict):
                start_str = cut.get("start", "00:00:00")
                end_str = cut.get("end", "00:00:00")
                start_sec = parse_time_to_seconds(start_str)
                end_sec = parse_time_to_seconds(end_str)
                main_window.basic_tab.segments.append({"start": start_sec, "end": end_sec})
        main_window.basic_tab.update_segments_table_without_save()
        
    # 2. Convert the original 6 keys into an adapter dict to load into advance_tab via set_state
    watermarks = data.get("watermarks", {})
    face_blur = data.get("face_blur", {})
    bg_blur = data.get("bg_blur", {})
    
    adv_adapter_state = {
        "video_path": video_path,
        "texts": watermarks.get("advance_overlays", []) if isinstance(watermarks, dict) else [],
        "images": watermarks.get("advance_images", []) if isinstance(watermarks, dict) else [],
        "ai_filters": {
            "cuda": bool(data.get("hardware_acceleration", False)),
            "face_blur": face_blur.get("enabled", False) if isinstance(face_blur, dict) else False,
            "face_blur_pct": int(face_blur.get("pad_ratio", 0.0) * 100.0) if isinstance(face_blur, dict) else 0,
            "face_blur_type": face_blur.get("shape", "Square") if isinstance(face_blur, dict) else "Square",
            "face_blur_image_path": "",
            "face_blur_style": face_blur.get("style", "Gaussian") if isinstance(face_blur, dict) else "Gaussian",
            "face_blur_strength": face_blur.get("strength", 15) if isinstance(face_blur, dict) else 15,
            "bg_blur": bg_blur.get("enabled", False) if isinstance(bg_blur, dict) else False,
            "bg_blur_strength": bg_blur.get("amount", 101) if (isinstance(bg_blur, dict) and bg_blur.get("amount") is not None) else 101
        }
    }
    
    # 3. Restore the whole advance_tab UI with a single function
    main_window.advance_tab.set_state(adv_adapter_state)

    # 4. Restore AudioProcessingTab
    audio_state = data.get("audio_processing")
    if audio_state and hasattr(main_window, 'audio_tab'):
        main_window.audio_tab.set_state(audio_state)

    # 5. Restore SubtitleTab
    subtitles = data.get("subtitles")
    if isinstance(subtitles, dict) and hasattr(main_window, 'subtitle_tab'):
        main_window.subtitle_tab.set_state(subtitles)

    # 6. Restore KeyframeTab
    keyframes = data.get("keyframe_watermarks")
    if isinstance(keyframes, dict) and hasattr(main_window, 'keyframe_tab'):
        main_window.keyframe_tab.set_state(keyframes)
