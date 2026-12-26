<!-- Author: Banh Vinh (@apacheservices68) -->
# FFmpeg commands used by the app

Every command the app runs, written so it can be pasted in a terminal to reproduce a bug by hand.
Each section names the code that builds it, so the doc can be checked against the source.
The examples were printed from the real builder functions on 13/12/2026 (v1.0.41). If a builder changes, update this file.

## Before you run one

- **Binary:** the app uses the bundled FFmpeg 6.0 (`assets/bin/ffmpeg`, `assets/bin/ffprobe`), not the system one. Use the same binary by hand, or the result can differ.
- **Placeholders:** `in.mp4`, `out.mp4` and the numbers are samples. Put your own file and values.
- **Quoting:** the examples are for bash/zsh. The app passes arguments as a list (no shell), so on Windows `cmd`/PowerShell quote the filter strings yourself. In bash, `\,` inside double quotes stays `\,`, which is what FFmpeg needs.
- **GPU or CPU:** the app tries one NVENC test frame first (`check_cuda_support` in `app/core/helpers.py`). With a GPU it runs the "GPU" form; if that fails it runs the "CPU" form again. Test both when a bug only shows on one machine.
- **Player freezes but mpv is fine:** check the timestamps first (see [KNOWN-ISSUES.md](KNOWN-ISSUES.md)):
  `ffprobe -v error -select_streams v -show_entries packet=pts_time,dts_time -read_intervals "%+#3" -of csv=p=0 out.mp4`
- **Video bitrate** (used by several commands): `ffprobe -v error -select_streams v:0 -show_entries stream=bit_rate -of default=nw=1:nk=1 in.mp4` (bits per second; the app passes it as `<n>k`).
- Presets and quality values come from `FFMPEG_CONFIGS` in `app/core/ffmpeg_config.py`: CPU `libx264 -preset fast -crf 22`, GPU `h264_nvenc -preset p4 -rc vbr`, audio `aac -b:a 192k`.

## Contents

1. [Basic Cut / Main tab](#1-basic-cut--main-tab)
2. [Smart cut](#2-smart-cut)
3. [Watermark and AI blur](#3-watermark-and-ai-blur)
4. [Audio tab](#4-audio-tab)
5. [Crop, Resize, Rotate](#5-crop-resize-rotate)
6. [Speed](#6-speed)
7. [Cut multiple segments](#7-cut-multiple-segments)
8. [Subtitles](#8-subtitles)
9. [Manual keyframes watermark](#9-manual-keyframes-watermark)
10. [Helpers: preview copy, snapshot, probing](#10-helpers-preview-copy-snapshot-probing)

---

## 1. Basic Cut / Main tab

### Lossless cut
`get_ffmpeg_cut_cmd` in `app/core/ffmpeg_config.py`. Stream copy, so it cuts on keyframes.
```bash
ffmpeg -y -ss 00:00:10.000 -to 00:00:20.000 -i in.mp4 \
  -map 0:0 -map 0:1 -metadata:s:1 title=Main \
  -c copy -avoid_negative_ts make_zero -movflags +faststart out.mp4
```
- `-ss` and `-to` come **before** `-i` (input options). After `-i`, a cut with no keyframe inside came out with no video.
- `-ss` is left out when the start is 0 (it drops the first GOP with stream copy).
- Without `-map` tracks (no track list) the maps and metadata are omitted. With audio removed it adds `-an` and uses `-c copy`.

### Merge cut files
`get_ffmpeg_merge_cmd` (v1) and `get_ffmpeg_merge_cmd_v2` (smart cut) in the same file. `list.txt` has one line per file: `file '/path/a.mp4'` (a `'` in the path is written as `'\''`).
```bash
# v1
ffmpeg -f concat -safe 0 -i list.txt -map 0:v? -map 0:s? -map 0:a? -c copy \
  -metadata:s:1 title=Main -y out.mp4
# v2 (no subtitle map)
ffmpeg -f concat -safe 0 -i list.txt -map 0:v? -map 0:a? -c copy -metadata:s:1 title=Main -y out.mp4
```
With "discard audio" v1 uses `-an` instead of `-map 0:a?`.

### Export with options (fps, tracks, metadata)
`get_ffmpeg_export_cmd`. With no filter and no removed track it is only `-c copy`.
```bash
ffmpeg -i in.mp4 -filter:v fps=30 -map 0:a? -map 0:v? \
  -c:v libx264 -preset fast -crf 22 -c:a aac -b:a 192k -map_metadata 0 -y out.mp4
```
Custom metadata replaces `-map_metadata 0` with `-map_metadata -1 -metadata key=value ...`.

### Exact cut (re-encoded, frame accurate)
`get_ffmpeg_exact_cut_cmd`; `exact_cut_service.py` builds a similar one per track.
```bash
ffmpeg -ss 00:00:10 -i in.mp4 -to 00:00:20 -vf setpts=PTS-STARTPTS -af asetpts=PTS-STARTPTS \
  -c:v libx264 -preset fast -crf 22 -c:a aac -b:a 192k -y out.mp4
```
`exact_cut_service.py` form (tracks given): `-ss START -i in.mp4 -t DURATION -vf setpts=PTS-STARTPTS -af asetpts=PTS-STARTPTS -pix_fmt yuv420p`, then per output stream `-c:v:N libx264` / `-c:a:N aac` / `-c:N copy`, then `-map 0:IDX` and `-metadata:s:N key=value`.

## 2. Smart cut

`app/core/keyframes_helper.py`. A cut is three parts: a re-encoded head, a lossless middle, a re-encoded tail. The parts are joined with the v2 merge above.

### Lossless middle (`cut_copy_subpart`)
```bash
ffmpeg -hide_banner -y -ss 12.50000 -i in.mp4 -t 8.00000 -c:v copy -c:a copy -map_metadata 0 \
  -map 0:v:0 -map 0:a:0? -avoid_negative_ts make_zero -movflags +faststart \
  -default_mode infer_no_subs -ignore_unknown [-video_track_timescale TBN] out_mid.mp4
```
- `make_zero` matters: AAC priming gives negative audio timestamps, and the concat demuxer then makes the player stall about 1 s at each join.

### Re-encoded head / tail (`encode_subpart`)
```bash
ffmpeg -hide_banner -y -ss 10.00000 -i in.mp4 -ss 0 -t 2.50000 -map 0:v:0 -map 0:a:0? \
  -c:v libx264 -b:v 5000k -c:a copy -profile:v high -avoid_negative_ts make_zero \
  -ignore_unknown [-video_track_timescale TBN -r FPS] out_head.mp4
```
- Bitrate is the source bitrate (default `4000k` when unreadable). `TBN` and `FPS` come from `get_origin_tbn_fps` (time base denominator and `avg_frame_rate`).

## 3. Watermark and AI blur

### Text watermark, quick (`get_ffmpeg_watermark_cmd`)
`wm.png` is a transparent PNG with the rendered text; `x=10:y=10` is the position (see `app/core/watermark_constants.py`).
```bash
ffmpeg -i in.mp4 -i wm.png -filter_complex '[0:v][1:v]overlay=x=10:y=10[outv]' \
  -map '[outv]' -map 0:a? -c:v libx264 -preset fast -crf 22 -y out.mp4
```

### Image watermark (`img_watermark_service.py`, ffmpeg-python)
The command ffmpeg-python compiles from the code (printed with `.compile()`). Note: no preset or crf, so libx264 uses its defaults (crf 23, preset medium), and the audio is copied.
```bash
ffmpeg -i in.mp4 -i logo.png -filter_complex '[0][1]overlay=eof_action=repeat:x=10:y=10[s0]' \
  -map '[s0]' -map 0:a -acodec copy -vcodec libx264 out.mp4 -y
```

### Watermark and AI blur by pipe (`get_ffmpeg_pipe_cmd`)
Python draws the overlay frames (BGR24, full size) and writes them to FFmpeg's stdin (`-i -`). FFmpeg overlays them on the video and encodes. Hard to run by hand: pipe your own raw frames, or replace `-i -` with a video/PNG input to test only the encode part.
```bash
# GPU
ffmpeg -y -f rawvideo -pix_fmt bgr24 -s 1920x1080 -r 30.0 -i - -i wm.png -i in.mp4 \
  -filter_complex '[0:v][1:v]overlay=0:0[outv]' -map '[outv]' -map 2:a? -c:a copy \
  -profile:v high -fps_mode cfr -c:v h264_nvenc -preset p4 -rc:v vbr -spatial_aq 1 \
  -temporal_aq 1 -max_muxing_queue_size 9999 -g 120 -b:v 5000k out.mp4
# CPU
ffmpeg -y -f rawvideo -pix_fmt bgr24 -s 1920x1080 -r 30.0 -i - -i wm.png -i in.mp4 \
  -filter_complex '[0:v][1:v]overlay=0:0[outv]' -map '[outv]' -map 2:a? -c:a copy \
  -profile:v high -fps_mode cfr -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p -g 120 out.mp4
```
- With a known source bitrate the `-cq`/`-crf` flags are removed and `-b:v <bitrate>` is appended before the output.
- When the source names its colour matrix (BT.709, BT.601), both inputs of the overlay go through `scale=out_color_matrix=bt709:out_range=tv,format=yuv420p` (`yuva420p` for the PNG) and the colour tags of the source are written (`-colorspace`, `-color_range tv`, `-color_primaries`, `-color_trc`). Without it FFmpeg writes RGB as BT.601 and the colours of an HD video shift.
- `-g` is twice the configured GOP size (2 seconds of frames).

## 4. Audio tab

### Mute all / copy (`audio_worker.py`)
```bash
ffmpeg -y -i in.mp4 -c:v copy -an out.mp4          # mute all
ffmpeg -y -i in.mp4 -c:v copy -c:a copy out.mp4    # nothing to change
```

### Mute or beep chosen segments
Audio filter built by `audio_service.py`; the video is copied.
```bash
# mute
ffmpeg -y -i in.mp4 -c:v copy \
  -af "volume=enable='between(t,5.0,8.0)':volume=0,volume=enable='between(t,12.0,14.0)':volume=0" out.mp4
# beep (1 kHz tone over the muted parts)
ffmpeg -y -i in.mp4 -c:v copy \
  -af "volume=enable='between(t,5,8)+between(t,12,14)':volume=0,aeval='if(between(t,5,8)+between(t,12,14), sin(1000*2*PI*t)*0.3, val(0))':c=same" out.mp4
```

### Smart Mute (mute the silence between speech)
The VAD finds speech intervals; the app writes a filter script and runs:
```bash
ffmpeg -y -i in.mp4 -filter_complex_script filter.txt -map 0:v -map "[a]" -c:v copy out.mp4
```
The script is `[0:a]<chain>[a]`, where the chain is one `volume=0:enable='between(t,S,E)'` per silent interval, joined by commas (no speech at all: `volume=0`).

### Volume boost (`volume_service.py`)
```bash
ffmpeg -y -i in.mp4 -map 0:v? -map 0:a? -c:v copy -af "volume=6.000dB,alimiter=limit=0.98" \
  -c:a aac -movflags +faststart out.mp4
```
`libopus` instead of `aac` for `.webm`; `-movflags +faststart` only for `.mp4/.mov/.m4v`.

### Audio Fix (`audio_fix_service.py`)
```bash
# add a silent track (so Telegram does not turn the video into a GIF)
ffmpeg -y -i in.mp4 -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -map 0:v -map 1:a -c:v copy -c:a aac -shortest -t 10.000 -movflags +faststart out.mp4
# replace the audio (the audio file loops)
ffmpeg -y -i in.mp4 -stream_loop -1 -i a.mp3 -map 0:v -map 1:a -c:v copy -c:a aac \
  -shortest -t 10.000 -movflags +faststart out.mp4
```
`-t` is the video duration.

## 5. Crop, Resize, Rotate

`get_ffmpeg_crop_cmd` in `app/core/ffmpeg_config.py`, used by `crop_service.py` and `util_service.py`. Only the `-filter:v` differs:

| Action | Filter |
|---|---|
| Crop | `crop=W:H:X:Y,fps=FPS` |
| Resize | `scale=W:H,fps=FPS` (the bitrate is scaled by the pixel-area ratio) |
| Rotate 90 / 270 | `transpose=1` / `transpose=2` |
| Flip | `hflip` / `vflip` |

```bash
# GPU
ffmpeg -hwaccel cuda -y -i in.mp4 -filter:v crop=640:360:100:50,fps=30 -preset p4 -c:a copy \
  -c:v h264_nvenc -rc:v vbr -multipass qres -spatial_aq 1 -temporal_aq 1 \
  -video_track_timescale 60000 -profile:v high -b:v 5000k out.mp4
# CPU
ffmpeg -y -i in.mp4 -filter:v crop=640:360:100:50,fps=30 -preset fast -c:a copy -c:v libx264 \
  -crf 22 -video_track_timescale 60000 -max_muxing_queue_size 9999 -profile:v high out.mp4
```
- With the source bitrate known, `-cq`/`-crf` are removed and `-b:v <bitrate>` is added before the output (as in the GPU example). Without it the GPU form has `-cq 28`.
- `FPS` and `-video_track_timescale` come from the source (`get_origin_tbn_fps`).

## 6. Speed

`app/services/speed_service.py` (example: speed x1.5, 30 fps source, 60 s).
```bash
# GPU
ffmpeg -y -hwaccel cuda -i in.mp4 -map 0:v:0 -vf setpts=PTS/1.5,fps=45/1 \
  -c:v h264_nvenc -preset p4 -rc vbr -cq 23 -b:v 0 -pix_fmt yuv420p -video_track_timescale 10035 \
  -map 0:a:0 -af atempo=1.5 -c:a aac -b:a 192k -t 40.000 -movflags +faststart out.mp4
# CPU
ffmpeg -y -i in.mp4 -map 0:v:0 -vf setpts=PTS/1.5,fps=45/1 \
  -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p -video_track_timescale 10035 \
  -map 0:a:0 -af atempo=1.5 -c:a aac -b:a 192k -t 40.000 -movflags +faststart out.mp4
```
- Output fps = source fps x speed, kept between 1 and 60 (or set by hand).
- The `-video_track_timescale` is a multiple of the fps numerator (a huge one breaks mp4 timestamps).
- A fractional fps (e.g. `2400/143`) on the GPU adds `-bf 0` (see KNOWN-ISSUES).
- `atempo` only accepts 0.5 to 2.0, so a bigger factor is a chain: `atempo=2,atempo=2,atempo=1.25`. If the audio ends before the video it adds `,aloop=loop=-1:size=2147483647`; `-t` cuts it to the video length.

## 7. Cut multiple segments

`app/services/periodic_cut_service.py`. Keep the first N seconds of every M seconds (example N=2, M=10, source bitrate 4000k).
```bash
# GPU
ffmpeg -y -hwaccel cuda -i in.mp4 -map 0:v:0 \
  -vf "select='lt(mod(t\,10)\,2)',setpts=N/(FRAME_RATE*TB)" \
  -c:v h264_nvenc -preset p4 -rc vbr -bf 0 -b:v 4000k -pix_fmt yuv420p \
  -map 0:a:0 -af "aselect='lt(mod(t\,10)\,2)',asetpts=N/(SR*TB)" \
  -c:a aac -b:a 192k -movflags +faststart out.mp4
# CPU
ffmpeg -y -i in.mp4 -map 0:v:0 \
  -vf "select='lt(mod(t\,10)\,2)',setpts=N/(FRAME_RATE*TB)" \
  -c:v libx264 -preset fast -b:v 4000k -pix_fmt yuv420p \
  -map 0:a:0 -af "aselect='lt(mod(t\,10)\,2)',asetpts=N/(SR*TB)" \
  -c:a aac -b:a 192k -movflags +faststart out.mp4
```
- `-bf 0` on the GPU is required (negative DTS, see KNOWN-ISSUES).
- No audio stream: the `-map 0:a:0 -af ... -c:a ...` part is left out.
- No readable bitrate: GPU uses `-cq 26 -b:v 0`, CPU uses `-crf 26`.
- Output name: `<name>_cut2s_every10s.mp4`.

## 8. Subtitles

`app/services/subtitle_service.py`. The subtitles are burned in from an `.ass` file. The filter runs on the CPU; only the encoder uses the GPU. Bitrate = source bitrate (`-maxrate` 1.5x, `-bufsize` 2x).
```bash
# GPU (add -bf 0 and -video_track_timescale when the fps is fractional, e.g. 24000/1001)
ffmpeg -y -i in.mp4 -map 0:v:0 -map 0:a? \
  -vf "ass=filename='/path/sub.ass':fontsdir='/path/fonts'" \
  -c:v h264_nvenc -preset p4 -rc vbr -b:v 5000000 -maxrate 7500000 -bufsize 10000000 \
  -pix_fmt yuv420p -c:a copy -movflags +faststart out.mp4
# CPU: -c:v libx264 -preset fast with the same -b:v/-maxrate/-bufsize
```
- Audio is copied unless the codec cannot live in mp4, then `-c:a aac -b:a 192k`.
- Paths in the filter: forward slashes, single quotes, `:` escaped. On Windows a path looks like `'C\:/Users/...'` (see `escape_filter_path`). A wrong escape gives "Unable to parse option value".
- The `.ass` file is written by the app next to a temp folder; keep it to reproduce.

## 9. Manual keyframes watermark

`app/services/keyframe_service.py`. Python draws each frame (text, pictures, pixelate masks) as raw BGRA and pipes it to `pipe:0`. Reproduce the encode with any BGRA stream or a stand-in video as the second input.
```bash
# no pixelate area (CPU)
ffmpeg -y -i in.mp4 -f rawvideo -pix_fmt bgra -video_size 1920x1080 -framerate 30/1 -i pipe:0 \
  -filter_complex '[0:v][1:v]overlay=0:0:format=auto:eof_action=pass[v]' -map '[v]' -map 0:a? \
  -c:v libx264 -preset fast -crf 22 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart out.mp4
# GPU encoder: -c:v h264_nvenc -preset p4 -rc vbr -cq 23 -b:v 0 (plus -bf 0 for a fractional fps)
```
With one pixelate area the frame is taller (`-video_size 1920x2160`: overlay on top, one mask below) and the filter graph is:
```
[1:v]split=2[s0][s1];[s0]crop=1920:1080:0:0[ov];[s1]crop=1920:1080:0:1080,format=gray[m0];
[0:v]split[a0][b0];[b0]scale=120:68:flags=area,scale=1920:1080:flags=neighbor,format=yuva420p[p0];
[p0][m0]alphamerge[q0];[a0][q0]overlay=0:0:format=auto[v0];[v0][ov]overlay=0:0:format=auto:eof_action=pass[v]
```
(`scale=120:68` is width and height divided by the block size, 16 here).

## 10. Helpers: preview copy, snapshot, probing

### Preview copy for the player (`preview_service.py`)
Made for videos the player cannot decode (AV1). Same size and timing as the source, so positions match.
```bash
ffmpeg -y -v error -nostats -progress pipe:1 -i in.mp4 -map 0:v:0 -map 0:a:0? \
  -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" -c:v libx264 -preset veryfast -b:v 5000000 \
  -pix_fmt yuv420p -c:a copy -movflags +faststart out.part.mp4
```
(`-crf` instead of `-b:v` when the bitrate is unknown; `-c:a aac` when the audio cannot be copied.)

### Snapshot
`get_ffmpeg_snapshot_cmd` (and `snapshot_service.py`, ffmpeg-python):
```bash
ffmpeg -ss 00:00:05 -i in.mp4 -frames:v 1 -q:v 2 out.jpg      # JPG, -q:v 1 (best) to 31
ffmpeg -ss 5 -i in.mp4 -f image2 -vcodec png -vframes 1 out.png   # PNG (snapshot_service)
ffmpeg -ss 5 -i in.mp4 -f image2 -q 2 -vcodec mjpeg -vframes 1 out.jpg   # JPG (snapshot_service)
```

### Probing
```bash
ffprobe -v quiet -print_format json -show_format -show_streams in.mp4     # get_video_info / get_media_info
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 in.mp4
```

### GPU check
`check_cuda_support` encodes one frame with NVENC; if this fails by hand, the app uses the CPU forms:
```bash
ffmpeg -hide_banner -loglevel error -f lavfi -i color=s=256x256:d=0.1 -frames:v 1 -c:v h264_nvenc -f null -
```

### Make a small test video
```bash
ffmpeg -y -f lavfi -i testsrc=size=1080x1920:rate=30000/1001:duration=56 -f lavfi -i sine=duration=56 \
  -pix_fmt yuv420p -c:v libx264 -b:v 8M -c:a aac src.mp4
```
