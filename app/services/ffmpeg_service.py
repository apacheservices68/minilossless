# Author: Banh Vinh (@apacheservices68)
import math
import os
import json
import tempfile
import shutil
import subprocess
import cv2
import numpy as np
import ffmpeg
from PIL import Image, ImageDraw, ImageFont
from PyQt6.QtCore import Qt

from app.core.helpers import get_origin_bitrate
from app.core.watermark_constants import WATERMARK_POSITIONS
from app.core.ffmpeg_resolver import get_ffprobe_path, get_ffmpeg_path
from app.core.ffmpeg_config import (
    get_ffmpeg_cut_cmd,
    get_ffmpeg_watermark_cmd,
    get_ffmpeg_pipe_cmd,
    get_ffmpeg_exact_cut_cmd,
    get_ffmpeg_snapshot_cmd,
    get_ffmpeg_export_cmd,
    get_ffmpeg_merge_cmd
)
from app.services.exact_cut_service import exact_cut as exact_cut_video
from app.ai.detectors import get_face_detector, get_selfie_segmenter
from app.ai.pipeline import AIPipeline
from app.core.i18n import _
from app.core import output_check
from app.services import export_options, steady_fps


def _make_temp_png() -> str:
    """Create a separate temporary PNG per task so that parallel app instances do not overwrite each other."""
    fd, path = tempfile.mkstemp(prefix="lossless_wm_", suffix=".png")
    os.close(fd)
    return path


def get_video_info(input_path: str) -> dict:
    """Run ffprobe to get video info."""
    ffprobe_path = get_ffprobe_path()
    if not ffprobe_path:
        raise FileNotFoundError(_("ffprobe executable not found."))
    cmd = [
        ffprobe_path, "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", input_path
    ]
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        return json.loads(result.stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError) as e:
        print(f"Error getting video info: {e}")
        return {}

def parse_time_to_seconds(t_str: str) -> float:
    """Parse HH:MM:SS or HH:MM:SS.mmm or MM:SS or SS format to seconds (float)."""
    t_str = t_str.strip()
    if not t_str:
        return 0.0
    try:
        if ":" in t_str:
            parts = t_str.split(":")
            if len(parts) == 3:
                h, m, s = parts
                return float(h) * 3600 + float(m) * 60 + float(s)
            elif len(parts) == 2:
                m, s = parts
                return float(m) * 60 + float(s)
        return float(t_str)
    except ValueError:
        return 0.0

def format_seconds_to_time(sec: float, include_ms: bool = True) -> str:
    """Format float seconds to HH:MM:SS.mmm or HH:MM:SS."""
    if sec < 0:
        sec = 0.0
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms >= 1000:
        s += 1
        ms -= 1000
    if s >= 60:
        m += 1
        s -= 60
    if m >= 60:
        h += 1
        m -= 60
        
    if include_ms:
        return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
    else:
        return f"{h:02d}:{m:02d}:{s:02d}"

def cut_video(input_path: str, output_path: str, start_time: str, end_time: str, duration: float, is_smart_cut: bool = False, tracks: list = None, audio_codec: str = "copy", progress_callback=None) -> bool:
    if is_smart_cut:
        done = exact_cut_video(input_path, output_path, start_time, duration, tracks, progress_callback=progress_callback)
        # 14122026 A re-encoded cut that came out short or without a stream is reported, not hidden
        output_check.report_output(output_path, duration, input_path, check_audio=not tracks and audio_codec is not None)
        return done

    try:
        if progress_callback:
            progress_callback("cutting", 50)

        cmd = get_ffmpeg_cut_cmd(input_path, output_path, start_time, end_time, tracks, audio_codec)
        # print(f"Running FFmpeg command: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        
        if progress_callback:
            progress_callback("cutting", 100)

        # 14122026 Exit code 0 is not proof: a cut-off input or a lost stream shows only in stderr and the file
        output_check.report_output(output_path, duration, input_path, check_audio=not tracks and audio_codec is not None,
                                   stderr=result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        error_message = _("FFmpeg lossless_cut failed with return code {returncode}.\nOutput:\n{stdout}\nError:\n{stderr}").format(returncode=e.returncode, stdout=e.stdout, stderr=e.stderr)
        print(error_message)
        raise Exception(error_message)
    except FileNotFoundError as e:
        error_message = _("ffmpeg command not found: {error}. Ensure ffmpeg is in your system's PATH.").format(error=e)
        print(error_message)
        raise Exception(error_message)
    except Exception as e:
        error_message = _("An unexpected error occurred during lossless_cut: {error}").format(error=e)
        print(error_message)
        raise Exception(error_message)

def _same_time_scale(video_paths: list[str], folder: str) -> list[str]:
    """
    12232026 The concat demuxer reads the times of every file in the units of the first one, so a file with other units
    plays far too slow or too fast. Such files are copied to `folder` with the finest units; nothing is re-encoded.
    """
    scales = []
    for path in video_paths:
        video = next((s for s in get_video_info(path).get("streams", []) if s.get("codec_type") == "video"
                      and s.get("disposition", {}).get("attached_pic") != 1), {})
        top, _sep, bottom = str(video.get("time_base", "")).partition("/")
        scales.append(int(bottom) if top == "1" and bottom.isdigit() else 0)
    if 0 in scales or len(set(scales)) == 1:
        return video_paths
    ext = os.path.splitext(video_paths[0])[1]
    scale = max(scales) if ext.lower() in (".mp4", ".mov", ".m4v") else 0  # other containers have units of their own
    paths = []
    for number, (path, own) in enumerate(zip(video_paths, scales)):
        if own == (scale or scales[0]):
            paths.append(path)
            continue
        copy = os.path.join(folder, f"{number}{ext}")
        for left_out in ([], ["-map", "-0:s?"]):  # not every container takes every kind of subtitles
            cmd = [get_ffmpeg_path(), "-v", "error", "-y", "-i", path, "-map", "0", "-map", "-0:d?", "-map", "-0:t?", *left_out,
                   "-c", "copy", *(["-video_track_timescale", str(scale)] if scale else []), copy]
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True,
                                    encoding="utf-8", errors="replace")
            if result.returncode == 0:
                break
        result.check_returncode()
        paths.append(copy)
    return paths


def merge_videos(video_paths: list[str], output_path: str, tracks: list = None, discard_audio: bool = False) -> bool:
    """Merge multiple videos of the same format without re-encoding using concat demuxer."""
    if not video_paths:
        raise ValueError(_("No video files provided for merging."))
    
    temp_list = work_dir = None
    try:
        work_dir = tempfile.mkdtemp(prefix=".merge_tmp_", dir=os.path.dirname(output_path) or ".")
        video_paths = _same_time_scale(video_paths, work_dir)
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt', encoding='utf-8') as f:
            temp_list = f.name
            for path in video_paths:
                safe_path = path.replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")
        
        cmd = get_ffmpeg_merge_cmd(temp_list, output_path, tracks, discard_audio)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        # 14122026 Same check for a merged file: it must have a video stream and not be cut short
        output_check.report_output(output_path, stderr=result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error in merge_videos: {e.stderr}")
        raise Exception(e.stderr)
    finally:
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)
        if temp_list and os.path.exists(temp_list):
            os.remove(temp_list)

def merge_videos_v2(video_paths: list[str], output_path: str, tracks: list = None) -> bool:
    """Merge multiple subparts safely with explicit audio/video stream mapping."""
    if not video_paths:
        raise ValueError(_("No video files provided for merging."))
    
    temp_list = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt', encoding='utf-8') as f:
            temp_list = f.name
            for path in video_paths:
                safe_path = path.replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")
        
        # Call the v2 command from ffmpeg_config
        from app.core.ffmpeg_config import get_ffmpeg_merge_cmd_v2
        cmd = get_ffmpeg_merge_cmd_v2(temp_list, output_path, tracks)
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error in merge_videos_v2: {e.stderr}")
        raise Exception(e.stderr)
    finally:
        if temp_list and os.path.exists(temp_list):
            os.remove(temp_list)

def create_text_watermark_image(text: str, output_image_path: str) -> None:
    """Render text to a transparent PNG file using Pillow with white text and black outline."""
    font_names = ["DejaVuSans.ttf", "arial.ttf", "LiberationSans-Regular.ttf", "FreeSans.ttf"]
    font = None
    for name in font_names:
        try:
            font = ImageFont.truetype(name, 24)
            break
        except IOError:
            continue
            
    if font is None:
        try:
            font = ImageFont.load_default(size=24)
        except TypeError:
            font = ImageFont.load_default()

    dummy_img = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    dummy_draw = ImageDraw.Draw(dummy_img)
    
    try:
        bbox = dummy_draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        padding = 10
        img_width = int(text_width + 2 * padding)
        img_height = int(text_height + 2 * padding)
        offset_x = padding - bbox[0]
        offset_y = padding - bbox[1]
    except AttributeError:
        text_width, text_height = dummy_draw.textsize(text, font=font)
        padding = 10
        img_width = int(text_width + 2 * padding)
        img_height = int(text_height + 2 * padding)
        offset_x = padding
        offset_y = padding

    img = Image.new("RGBA", (img_width, img_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    try:
        draw.text((offset_x, offset_y), text, font=font, fill=(255, 255, 255, 255),
                  stroke_width=2, stroke_fill=(0, 0, 0, 255))
    except TypeError:
        for dx, dy in [(-2, -2), (-2, 2), (2, -2), (2, 2), (-2, 0), (2, 0), (0, -2), (0, 2),
                       (-1, -1), (-1, 1), (1, -1), (1, 1), (0, -1), (0, 1), (-1, 0), (1, 0)]:
            draw.text((offset_x + dx, offset_y + dy), text, font=font, fill=(0, 0, 0, 255))
        draw.text((offset_x, offset_y), text, font=font, fill=(255, 255, 255, 255))

    img.save(output_image_path, "PNG")

def watermark_video(input_path: str, output_path: str, text: str, position: str) -> bool:
    """Add a text watermark to video using Pillow-generated image and FFmpeg overlay."""
    temp_watermark = _make_temp_png()
    
    try:
        create_text_watermark_image(text, temp_watermark)
        position_info = WATERMARK_POSITIONS.get(position, {})
        coords = position_info.get("expr", "x=10:y=10")
        
        cmd = get_ffmpeg_watermark_cmd(input_path, output_path, temp_watermark, coords)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error in watermark_video: {e.stderr}")
        raise Exception(e.stderr)
    finally:
        if os.path.exists(temp_watermark):
            try:
                os.remove(temp_watermark)
            except Exception as e:
                print(f"Failed to remove temporary watermark file: {e}")

def save_overlay_png(overlay_image, width: int, height: int, output_path: str) -> None:
    """Save the text overlay QImage to a PNG matching the frame size; None produces a transparent image."""
    if overlay_image is None:
        Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(output_path, "PNG")
        return
    if (overlay_image.width(), overlay_image.height()) != (width, height):
        # Frames with odd dimensions are resized to even ones, so the overlay must be resized too
        overlay_image = overlay_image.scaled(
            width, height, transformMode=Qt.TransformationMode.SmoothTransformation
        )
    if not overlay_image.save(output_path, "PNG"):
        raise IOError(_("Cannot write text overlay: {output_path}").format(output_path=output_path))

def process_video_ai(
    input_video_path: str = None,
    output_video_path: str = None,
    overlay_image = None,
    use_cuda: bool = False,
    face_blur_enabled: bool = False,
    face_blur_pct: float = 0.0,
    face_blur_type: str = "Square",
    face_blur_image_path: str = None,
    face_blur_style: str = "Gaussian",
    face_blur_strength: int = 15,
    bg_blur_enabled: bool = False,
    bg_blur_strength: int = 101,
    signals = None,
    preview_width=0, 
    preview_height=0,
    progress_callback = None,
    *args,    
    **kwargs
):
    """Run the AI process pipeline using Subprocess Popen to push processed frames into FFmpeg."""
    input_video_path = input_video_path or kwargs.get("input_path")
    output_video_path = output_video_path or kwargs.get("output_path")
    
    def emit_progress(pct, msg):
        if signals:
            try:
                signals.progress.emit(pct, msg)
            except Exception:
                pass
        if progress_callback:
            try:
                progress_callback(pct, msg)
            except TypeError:
                try:
                    progress_callback(pct)
                except Exception:
                    pass

    temp_watermark_path = _make_temp_png()
    
    detector = get_face_detector() if face_blur_enabled else None
    segmenter = get_selfie_segmenter() if bg_blur_enabled else None
    pipeline = AIPipeline(detector=detector, segmenter=segmenter)

    cap = cv2.VideoCapture(input_video_path)
    if not cap.isOpened():
        os.remove(temp_watermark_path)
        err_msg = _("Cannot open input video: {input_video_path}").format(input_video_path=input_video_path)
        if signals:
            signals.finished.emit(False, err_msg)
        return
        
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    width = width if width % 2 == 0 else width - 1
    height = height if height % 2 == 0 else height - 1

    if fps <= 0 or np.isnan(fps):
        fps = 30.0
    if total_frames <= 0:
        total_frames = 1
    # 12232026 The rate is rounded by repeating frames, so the picture stays with the sound
    info = get_video_info(input_video_path)
    fps_rounded, lead = steady_fps.timing(info, fps)
    video_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})

    process = None
    # 1. Create a cross-platform temporary log file (Windows & Linux)
    temp_log_file = tempfile.NamedTemporaryFile(mode="w+", delete=False, encoding="utf-8", suffix=".log")
    log_path = temp_log_file.name

    is_cancelled = False
    pipe_error_msg = None
    
    try:
        # Always create an overlay (transparent if there is no text) because the FFmpeg command always needs this input
        save_overlay_png(overlay_image, width, height, temp_watermark_path)

        bitrate_origin = get_origin_bitrate(input_video_path)
        
        ffmpeg_cmd = get_ffmpeg_pipe_cmd(
            width=width,
            height=height,
            fps=fps_rounded,
            temp_watermark_path=temp_watermark_path,
            input_video_path=input_video_path,
            use_cuda=use_cuda,
            output_video_path=output_video_path,
            bitrate=bitrate_origin,
            color_stream=video_stream
        )
        export = getattr(kwargs.get("worker"), "export", export_options.DEFAULT)  # 12222026 set by the v2 interface
        ffmpeg_cmd = export_options.adapt(ffmpeg_cmd, export, input_video_path, (width, height))
        
        # 2. stdout=None keeps the video stream untouched, stderr goes to the temporary file
        process = subprocess.Popen(
            ffmpeg_cmd,
            stdin=subprocess.PIPE,
            stdout=None,
            stderr=temp_log_file
        )

        worker = kwargs.get("worker", None)
        frame_idx = 0
        steady = steady_fps.SteadyFrames(lambda picture: process.stdin.write(picture), fps_rounded, lead)

        while True:
            if worker and getattr(worker, '_is_cancelled', False):
                print(_("Processing cancelled by user."))
                is_cancelled = True
                break

            ret, frame = cap.read()
            if not ret:
                break
            seconds = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000

            if frame.shape[1] != width or frame.shape[0] != height:
                frame = cv2.resize(frame, (width, height))

            processed_frame = pipeline.process_frame(
                frame=frame,
                face_blur_enabled=face_blur_enabled,
                face_blur_pct=face_blur_pct,
                face_blur_type=face_blur_type,
                face_blur_image_path=face_blur_image_path,
                face_blur_style=face_blur_style,
                face_blur_strength=face_blur_strength,
                bg_blur_enabled=bg_blur_enabled,
                bg_blur_strength=bg_blur_strength
            )
            
            try:
                steady.put(processed_frame.tobytes(), seconds)
            except Exception as pipe_err:
                pipe_error_msg = _("Failed to write to the FFmpeg pipe: {pipe_err}").format(pipe_err=str(pipe_err))
                break
                
            frame_idx += 1
            pct = int((frame_idx / total_frames) * 100)
            emit_progress(pct, _("Rendering CUDA Frame {frame_idx}/{total_frames} ({pct}%)").format(frame_idx=frame_idx, total_frames=total_frames, pct=pct))

        if not is_cancelled and not pipe_error_msg:
            try:
                steady.finish()
            except OSError as pipe_err:
                pipe_error_msg = _("Failed to write to the FFmpeg pipe: {pipe_err}").format(pipe_err=str(pipe_err))

        # 3. Close stdin so FFmpeg starts finalizing the MP4 file
        if process and process.stdin:
            try:
                process.stdin.close()
            except Exception:
                pass
            process.stdin = None

        # 4. Close the temporary log file to flush all log data to disk
        if temp_log_file and not temp_log_file.closed:
            temp_log_file.close()

        # 5. Check the FFmpeg exit status
        return_code = process.wait() if process else 0

        # ROUTE THE FINISHED SIGNAL (without raising an exception)
        if is_cancelled:
            if signals:
                signals.finished.emit(False, _("Process was cancelled by user."))
        elif pipe_error_msg:
            if signals:
                signals.finished.emit(False, pipe_error_msg)
        elif return_code != 0:
            # Read the last few log lines from the temporary file to find the exact cause
            err_details = ""
            if os.path.exists(log_path):
                with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                    err_details = f.read()

            log_lines = [line.strip() for line in err_details.splitlines() if line.strip()]
            short_err = "\n".join(log_lines[-6:]) if log_lines else _("FFmpeg exited with code {return_code}").format(return_code=return_code)
            
            if signals:
                signals.finished.emit(False, _("FFmpeg Render Error (Exit Code {return_code}):\n{short_err}").format(return_code=return_code, short_err=short_err))
        else:
            # SUCCESS: emit True only here
            emit_progress(100, _("Done!"))
            if signals:
                signals.finished.emit(True, _("Processing completed successfully!"))

    except Exception as e:
        # Catch any other Python exceptions and report them through the signals
        err_msg = str(e)
        print(f"[AI Process Exception]: {err_msg}")
        if signals:
            signals.finished.emit(False, _("Processing Failed:\n{error}").format(error=err_msg))

    finally:
        if cap is not None and cap.isOpened():
            cap.release()

        if process is not None:
            if process.stdin and not process.stdin.closed:
                try:
                    process.stdin.close()
                except Exception:
                    pass
            if process.poll() is None:
                try:
                    process.kill()
                    process.wait()
                except Exception:
                    pass

        # Releasing the MediaPipe C++ memory is mandatory
        if detector is not None:
            try:
                detector.close()
            except Exception as e:
                print(f"Error closing detector: {e}")
            detector = None
            
        if segmenter is not None:
            try:
                segmenter.close()
            except Exception as e:
                print(f"Error closing segmenter: {e}")
            segmenter = None

        if not temp_log_file.closed:
            temp_log_file.close()
        for path in (temp_watermark_path, log_path):
            try:
                os.remove(path)
            except OSError:
                pass

        # Run Python garbage collection immediately
        import gc
        gc.collect()
        # 6. RESOURCE CLEANUP BLOCK (clean, no careless `pass`)
        # if cap and cap.isOpened():
        #     cap.release()

        # if process and process.poll() is None:
        #     try:
        #         process.kill()
        #     except Exception:
        #         pass

        # if temp_log_file and not temp_log_file.closed:
        #     try:
        #         temp_log_file.close()
        #     except Exception:
        #         pass

        # if os.path.exists(log_path):
        #     try:
        #         os.remove(log_path)
        #     except Exception:
        #         pass

        # if os.path.exists(temp_watermark_path):
        #     try:
        #         os.remove(temp_watermark_path)
        #     except Exception:
        #         pass

        # if detector is not None:
        #     detector.close()
            
        # if segmenter is not None:
        #     segmenter.close()

def get_video_fps(input_path: str) -> float:
    """Get the FPS of a video file."""
    try:
        ffprobe_path = get_ffprobe_path()
        if not ffprobe_path:
            print("Error getting video FPS: ffprobe not found.")
            return 0.0
        probe = ffmpeg.probe(input_path, cmd=ffprobe_path)
        video_stream = next((stream for stream in probe["streams"] if stream["codec_type"] == "video"), None)
        if video_stream and "avg_frame_rate" in video_stream:
            num, den = map(int, video_stream["avg_frame_rate"].split("/"))
            if den > 0:
                return num / den
    except Exception as e:
        print(f"Error getting video FPS with ffprobe: {e}")
    return 0.0

def take_snapshot(input_path: str, output_path: str, time: str, quality: int, format: str) -> bool:
    """Take a snapshot of a video at a specific time."""
    try:
        if format.lower() == 'jpg':
            q_value = int(31 - (quality / 100.0) * 29)
        else:
            q_value = 0

        cmd = get_ffmpeg_snapshot_cmd(input_path, output_path, time, q_value, format)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error taking snapshot: {e.stderr}")
        raise Exception(e.stderr)

def export_video(input_path: str, output_path: str, options: dict) -> bool:
    """Export video with various options (FPS, tracks, metadata)."""
    try:
        cmd = get_ffmpeg_export_cmd(input_path, output_path, options)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", check=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error in export_video: {e.stderr}")
        raise Exception(e.stderr)