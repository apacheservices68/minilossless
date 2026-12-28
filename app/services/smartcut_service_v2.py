# Author: Banh Vinh (@apacheservices68)
import os
import shutil
import tempfile
import traceback
from PyQt6.QtCore import QThread, pyqtSignal

from app.core.helpers import get_origin_tbn_fps
import app.services.ffmpeg_service as ffmpeg_service
from app.core.process_control import Job
from app.core.keyframes_helper import (
    get_video_keyframes,
    plan_smart_cut_segment,
    cut_copy_subpart,
    encode_subpart,
    select_smart_cut_tracks,
    has_sound
)
from app.core.i18n import _

class SmartCutWorkerV2(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)
    segment_started = pyqtSignal(int, int)  # segment number, total

    def __init__(self, input_path: str, dest_dir: str, segments: list, options: dict, parent=None):
        super().__init__(parent)
        self.input_path = input_path
        self.dest_dir = dest_dir
        self.segments = segments
        self.options = options
        self.parent = parent
        self.output_files = []  # 12052026 Merged result, filled in by run()
        self.merged_path = None  # 12232026 Where the joined video goes; None = <name>_smartcut_merged
        self.job = Job()

    def cancel(self):
        self.job.cancel()

    def run(self):
        work_dir = None
        with self.job.running():
            try:
                # 12052026 A private folder per run: runs never share part files, and cleanup is complete
                work_dir = tempfile.mkdtemp(prefix=".smartcut_tmp_", dir=self.dest_dir or ".")
                self._export(work_dir)
            except Exception as e:
                if self.job.cancelled:
                    self.log_signal.emit(_("[SmartCut] Cancelled."))
                else:
                    self.log_signal.emit(f"\n[ERROR]\n{traceback.format_exc()}")
                    self.error_signal.emit(_("SmartCut Failed: {error}").format(error=str(e)))
            finally:
                if work_dir:
                    shutil.rmtree(work_dir, ignore_errors=True)

    def _export(self, work_dir):
        export_mode = self.options.get("export_mode", "separate")
        is_smart_cut = self.options.get("is_smart_cut", True)
        do_cleanup = self.options.get("do_cleanup", True)
        base_name, ext = os.path.splitext(os.path.basename(self.input_path))

        self.log_signal.emit(_("[SmartCut] Analyzing keyframes..."))
        keyframes = get_video_keyframes(self.input_path)
        self.log_signal.emit(_("[SmartCut] Found {count} keyframes.").format(count=len(keyframes)))

        fps_tbn = get_origin_tbn_fps(self.input_path)
        timescale = fps_tbn[1] if len(fps_tbn) > 1 else None

        tracks = self.options.get("tracks") or None
        output_tracks = select_smart_cut_tracks(tracks) if tracks else None
        if tracks:
            if not output_tracks:
                raise ValueError(_("Smart Cut needs at least one enabled video or audio track."))
            kept = ", ".join(f"#{t['index']} {t['codec_type']}" for t in output_tracks)
            self.log_signal.emit(_("[SmartCut] Output tracks: {kept}").format(kept=kept))

        processed_segment_files = []

        for seg_idx, segment in enumerate(self.segments):
            self.job.check()
            self.segment_started.emit(seg_idx + 1, len(self.segments))
            start_sec = float(segment["start"])
            end_sec = float(segment["end"])
            self.log_signal.emit(_("\n[Segment {number}] Range: {start_sec:.3f}s -> {end_sec:.3f}s").format(number=seg_idx+1, start_sec=start_sec, end_sec=end_sec))

            # plan = plan_smart_cut_segment(start_sec, end_sec, keyframes, self.input_path) if is_smart_cut else [{"type": "copy", "start": start_sec, "end": end_sec}]
            plan = plan_smart_cut_segment(start_sec, end_sec, keyframes, input_path=self.input_path) if is_smart_cut else [{"type": "copy", "start": start_sec, "end": end_sec}]

            part_files = []
            for part_idx, part in enumerate(plan):
                p_start, p_end, p_type = part["start"], part["end"], part["type"]
                p_dur = p_end - p_start

                if p_dur <= 0.001:
                    continue

                part_file = os.path.join(work_dir, f"tmp_seg_{seg_idx+1}_part_{part_idx+1}_{p_type}{ext}")
                part_files.append(part_file)

                if p_type == "copy":
                    self.log_signal.emit(_("  -> Part {number}: LOSSLESS COPY ({p_start:.3f}s -> {p_end:.3f}s)").format(number=part_idx+1, p_start=p_start, p_end=p_end))
                    cut_copy_subpart(self.input_path, p_start, p_dur, part_file, timescale, tracks)
                else:
                    self.log_signal.emit(_("  -> Part {number}: RE-ENCODE ({p_start:.3f}s -> {p_end:.3f}s)").format(number=part_idx+1, p_start=p_start, p_end=p_end))
                    encode_subpart(self.input_path, p_start, p_dur, part_file, tracks)

            # 12272026 Sounds with long packets: a silent head in front would silence the whole segment when they are joined
            if len(part_files) == 2 and not has_sound(part_files[0]) and has_sound(part_files[1]):
                self.log_signal.emit(_("  -> The re-encoded part is too short to hold sound, so it is left out."))
                os.remove(part_files.pop(0))

            # Join the parts into one complete segment
            if len(part_files) == 1:
                seg_final_file = part_files[0]
            else:
                seg_final_file = os.path.join(work_dir, f"tmp_seg_{seg_idx+1}_complete{ext}")
                ffmpeg_service.merge_videos_v2(part_files, seg_final_file, output_tracks)
                
                for pf in part_files:
                    if os.path.exists(pf) and pf != seg_final_file:
                        try: os.remove(pf)
                        except OSError: pass  # the work folder is removed at the end

            processed_segment_files.append(seg_final_file)

        # Write the output file
        if export_mode == "separate":
            for i, seg_file in enumerate(processed_segment_files):
                start_str = ffmpeg_service.format_seconds_to_time(self.segments[i]["start"]).replace(":", "-")
                end_str = ffmpeg_service.format_seconds_to_time(self.segments[i]["end"]).replace(":", "-")
                out_name = os.path.join(self.dest_dir, f"{base_name}_seg{i+1}_{start_str}_{end_str}{ext}")
                self.job.check()
                os.replace(seg_file, out_name)

            self.finished_signal.emit(_("Exported {count} SmartCut segments!").format(count=len(self.segments)))

        elif export_mode == "merge":
            final_output = self.merged_path or os.path.join(self.dest_dir, f"{base_name}_smartcut_merged{ext}")
            self.log_signal.emit(_("\n[Merge] Final Output: {final_output}").format(final_output=final_output))
            # 12052026 Merge privately first so a cancelled run never leaves a half-written result
            merged_file = os.path.join(work_dir, f"merged{ext}")
            ffmpeg_service.merge_videos_v2(processed_segment_files, merged_file, output_tracks)
            self.job.check()
            os.replace(merged_file, final_output)

            if not do_cleanup:
                for sf in processed_segment_files:
                    os.replace(sf, os.path.join(self.dest_dir, os.path.basename(sf)))

            self.output_files.append(final_output)
            self.finished_signal.emit(_("Merged video: {name}").format(name=os.path.basename(final_output)))
