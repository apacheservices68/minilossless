<!-- Author: Banh Vinh (@apacheservices68) -->
# Known issues and lessons learned

## NVENC re-encode: the in-app player freezes mid-video (negative DTS)

**Seen in:** Speed up / Slow down (12062026), Cut multiple segments (13122026). Same cause both times.

**Symptom**
- The output plays fine in mpv, but the app's own player stops at some point (the speed case also lost the sound).
- Only the GPU path is affected; the libx264 path is fine.

**Cause**
- A filter rewrites the timestamps (`setpts=PTS/x`, `select` + `setpts=N/(FRAME_RATE*TB)`).
- NVENC then encodes with B-frames and pushes the first DTS back by tens of seconds, while PTS starts at 0.
- Example: the first packets were `pts=0.000, dts=-50.100`. mpv tolerates it, Qt Multimedia does not.

**Check a file** (metadata only):
`ffprobe -v error -select_streams v -show_entries packet=pts_time,dts_time -read_intervals "%+#3" -of csv=p=0 file.mp4`
- Healthy: dts equals pts for the first packets (0.000,0.000 / 0.033,0.033).
- Broken: dts is far below zero.

**Fix:** add `-bf 0` to the NVENC branch of the command (no B-frames, so DTS == PTS).
- `app/services/speed_service.py` adds it only for a fractional fps (that was the trigger there).
- `app/services/periodic_cut_service.py` always adds it.
- Both have a test that asserts `-bf 0`.

**Rule for new code:** any new command that re-encodes with NVENC after changing timestamps
(select, setpts, fps, trim, concat) gets `-bf 0`, and a test for it.
Files encoded before the fix stay broken and must be produced again.
