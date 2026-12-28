<!-- Author: Banh Vinh (@apacheservices68) -->
<img src="assets/icons/app.png" width="96" alt="Mini LosslessCut icon">

# Mini LosslessCut

**English** | [Tiếng Việt](README_Vi.md)

A desktop video toolkit for lossless cutting and merging, with watermarking, cropping, audio muting and AI-powered privacy blur. Built with **PyQt6** and **FFmpeg**.

![The new interface (v2)](docs/images/v2/cut_en.png)

[![Latest release](https://img.shields.io/github/v/release/apacheservices68/minilossless)](https://github.com/apacheservices68/minilossless/releases/latest)
[![Build](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml/badge.svg)](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-blue)

## Table of Contents

- [Download](#download)
- [Two Interfaces](#two-interfaces)
- [User Guides](#user-guides)
- [Features](#features)
- [Keyboard and Mouse Controls](#keyboard-and-mouse-controls)
- [Your Files and Data](#your-files-and-data)
- [Build from Source](#build-from-source)
- [Built With](#built-with)
- [Contributing](#contributing)
- [Changelog](docs/CHANGELOG.md) · [FFmpeg commands used by the app](docs/FFMPEG-COMMANDS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Tests](docs/TESTING.md)

## Download

Get the latest build from the **[Releases page](https://github.com/apacheservices68/minilossless/releases/latest)**.

| Platform       | Package                      | How to run                           |
| -------------- | ---------------------------- | ------------------------------------ |
| Windows 64-bit | `minilossless-win64.zip`     | Extract, then run `minilossless.exe` |
| Linux 64-bit   | `minilossless-linux64.tar.gz` | Extract, then run `./minilossless`   |
| macOS 15 or later, Apple Silicon (M1 and newer) | `minilossless-macos-arm64.dmg` | Open it, drag the app into Applications |

On Linux, `./install-shortcut.sh` in the extracted folder adds the app and its icon to the applications menu; `./install-shortcut.sh --remove` takes it out.

The macOS build is new: it passes the automatic checks, but has not been tried on a real Mac yet. It is not signed with an Apple certificate, so macOS blocks it the first time: open **System Settings > Privacy & Security** and click **Open Anyway**. Stabilize video is not available there, and videos are exported with the CPU. Intel Macs are not supported.

FFmpeg and the AI models are included in the packages. An NVIDIA GPU is optional and enables hardware acceleration (CUDA / NVENC).

## Two Interfaces

The app opens the new interface (v2). The classic one (v1) is switched off since 1.0.51; its project files still open.

| | v2 (new) | v1 (classic) |
| --- | --- | --- |
| Look | Dark, editor-style, buttons with text | Light, tabs, icon buttons |
| Cut, merge, watermark, AI blur, audio, crop, resize, subtitles, keyframes | ✅ | ✅ |
| **Project > Render**: the edits of all pages in one file, encoded once | ✅ | |
| Waveform, undo on every page, export settings (quality, H.265, resolution) | ✅ | |
| Noise reduction, colours and fades, follow a face with the crop box, find black bars, equal parts | ✅ | |
| Merge vertical and horizontal videos in one frame | ✅ | |

| v2 | v1 |
| --- | --- |
| ![v2](docs/images/v2/ai-blur_en.png) | ![v1](docs/images/v1/cut_en.png) |

## User Guides

Step-by-step guides with numbered screenshots:

- **[Guide of the new interface (v2)](docs/DOCUMENTATION_V2.md)**
- **[Guide for the Mac](docs/DOCUMENTATION_MACOS.md)**: installing, and every page with pictures taken on macOS
- **[Guide of the classic interface (v1)](docs/DOCUMENTATION.md)**

| I want to | v2 | v1 |
| --- | --- | --- |
| Cut or merge without re-encoding | [Cut](docs/DOCUMENTATION_V2.md#2-cut) | [Basic Cut](docs/DOCUMENTATION.md#2-basic-cut--main) |
| Add text, pictures or AI blur | [Watermark & AI](docs/DOCUMENTATION_V2.md#3-watermark--ai) | [Advance Watermark & AI](docs/DOCUMENTATION.md#3-advance-watermark--ai) |
| Mute, boost or clean the sound | [Audio](docs/DOCUMENTATION_V2.md#4-audio) | [Audio Processing](docs/DOCUMENTATION.md#4-audio-processing) |
| Crop | [Crop](docs/DOCUMENTATION_V2.md#5-crop) | [Crop Video](docs/DOCUMENTATION.md#5-crop-video) |
| Resize, rotate, change the speed | [Resize & Rotate](docs/DOCUMENTATION_V2.md#6-resize-rotate-speed-colour) | [Resize & Rotate](docs/DOCUMENTATION.md#6-resize--rotate) |
| Add subtitles | [Subtitle](docs/DOCUMENTATION_V2.md#7-subtitle) | [Subtitle](docs/DOCUMENTATION.md#7-subtitle) |
| Get subtitles from the speech (Vietnamese) | [same steps](docs/DOCUMENTATION.md#auto-caption-subtitles-from-speech) | [Auto caption](docs/DOCUMENTATION.md#auto-caption-subtitles-from-speech) |
| Animate text, pictures or pixelate | [Keyframes](docs/DOCUMENTATION_V2.md#8-keyframes) | [Manual Keyframes](docs/DOCUMENTATION.md#8-manual-keyframes-watermark) |
| Do several of these in one export | [Render](docs/DOCUMENTATION_V2.md#9-put-all-edits-into-one-file-render) | |
| Fix a problem | [Troubleshooting](docs/DOCUMENTATION_V2.md#13-troubleshooting) | [Troubleshooting](docs/DOCUMENTATION.md#14-troubleshooting) |

![Project > Render puts the edits of all pages into one file](docs/images/v2/render_en.png)

## Features

Features marked **(v2)** are only in the new interface.

### Render **(v2)**

- **Project > Render** puts the edits of all pages into one file: rotate, resize, crop, AI blur, watermark, keyframes, subtitles, audio, cut, speed and colour, in this order
- The picture is encoded once, with no file in between; when there are only segments to cut, nothing is encoded
- Every edit can be left out; presets for TikTok / Reels, YouTube and Zalo / Telegram; the whole video or only the segments
- A job queue: go on editing while it renders
- The export button of every page still works on its own

### Cutting and Merging

- Lossless segment export without re-encoding
- Smart Cut (exact cut) mode for precise cut points
- Export segments as separate files, or also merge them into one
- Merge multiple videos of the same format without re-encoding
- Segment timeline with keyframe markers, zoom and draggable segment edges, over the waveform in v2
- Remove silence: finds the parts with speech and fills the segment list
- Divide the whole video into equal parts **(v2)**
- Merge vertical and horizontal videos: one frame with blurred sides or black bars **(v2)**

### Tracks and Snapshots

- Enable or disable individual video and audio tracks, and edit track metadata
- Discard audio with one click
- Capture the current frame as JPG or PNG, with a custom file name pattern

### Watermarks and Text Overlays

- Text or image watermark at preset positions
- Multiple text overlays with adjustable size, rotation, opacity, text color and border (width slider, color, or no border), placed directly on the preview
- Image watermarks (PNG, JPG, WEBP or BMP up to 5 MB) with Photoshop-style free transform: move, resize, rotate, stretch, skew and perspective; the ❓ button explains the gestures

### AI Privacy Filters

- Face blur: Gaussian, pixelate, box blur or blackout
- Square or elliptical blur area, or replace faces with an image
- Background blur
- Optional CUDA acceleration
- A sample region on the video shows the chosen blur before exporting **(v2)**

### Audio Processing

- Mute the whole video or only selected segments
- Smart Mute: automatic voice detection with adjustable threshold, minimum duration and padding; only speech, or whispers too
- Optional beep sound in place of muted audio
- Volume boost from 0.001 to 30 dB, set with a slider or typed in dB (the video stream is copied, only the audio is re-encoded)
- Loudness: brings the sound to the level for online video, podcasts or broadcast
- Noise reduction for a steady noise such as a fan or hiss **(v2)**
- Audio Fix: add a silent track or replace the audio, so Telegram does not turn a silent video into a GIF

### Crop, Resize and Rotate

- Interactive crop area, adjustable on the preview or by exact position and size
- Ratio buttons (9:16, 1:1, 4:5, 16:9), a crop box that follows a face, and finding black bars **(v2)**
- The cropped picture shows on the watermark, subtitle and keyframe pages at once **(v2)**
- Resize with optional aspect ratio lock
- Rotate with preview before applying
- Speed up or slow down a video, with an optional separate audio speed and fps (GPU when available)
- Cut multiple segments: keep the first N seconds of every M seconds, with a preview on the timeline
- Stabilize a shaky video
- Brightness, contrast, saturation, warmth, and a fade at the start and the end **(v2)**

### Subtitles

- Type subtitle lines with a start and end time (or take the time from the playhead), or load an `.srt` / `.vtt` file
- A style for each line: font, size, text and outline color, bold, a background box (color and opacity); *Apply this style to all lines* copies the look
- **Auto caption** (Vietnamese): recognizes the speech of the video and fills the table with timed lines (faster-whisper + PhoWhisper); **Word by word** colors the word being spoken, like karaoke
- Double-click a cell in the table to edit it; drag a row to move the whole line; a line keeps its time until you change it
- Drag the text on the preview to place it anywhere; the position is kept as a fraction of the frame
- Hard-burned into a new video (re-encodes, GPU when available)

### Manual Keyframes Watermark

- Text and picture layers that change over time, like keyframes in Kdenlive: move, resize, rotate, skew and fade a layer, and it glides between the keyframes
- A keyframe bar per layer with a diamond for each keyframe, previous / add-or-delete / next buttons, and a visible-from / until range
- Dragging a layer on the preview, or typing a value, at a new time creates a keyframe there; deleting a keyframe never deletes the layer
- The free-transform handles of the Watermark tab are reused; that tab is not changed
- ▦ adds a pixelate area: a red frame on the preview that you drag and resize (its size is shown inside) and that moves and resizes between keyframes. Block Size X / Y and the interpolation are asked once when it is added and cannot be changed later (delete it and add it again)
- Follow face: the keyframes of a pixelate area are made for you, so it stays on a face
- Exported frame by frame into a new video (re-encodes, GPU when available); the layers are saved in the project file

### Continuous Workflow

- When processing finishes, the result replaces the current video in every tab and the related inputs are reset, so you can carry on in another tab
- You are asked whether to delete the original file, optionally with its project data; your answer can be remembered
- **Clear Cache** (top-right corner) forgets the remembered answer and resets the saved language
- The video is loaded into a tab's player when you open that tab (a spinner shows for a second or so the first time, or when the tab still holds an older video); the open tab loads it at once and a tab that already has the current video is left alone. This keeps the app light: with only the Basic tab open it uses about a third of the memory and threads
- Running jobs are shown on their buttons and cannot be started twice
- Closing the app during processing asks for confirmation, stops FFmpeg and removes half-written files; closing the video also cancels its jobs

### Languages

- English and Vietnamese; you choose on first launch (closing the dialog selects English)
- The 🌐 button (top-right corner) switches language: the app offers to restart, or, while a job is running, applies the choice the next time you open it
- On Linux and macOS the restart reuses the same process, so a terminal that launched the app stays attached until you close it
- **Clear Cache** also resets the saved language to English, taking effect on the next launch

### Project Files

- Work is saved automatically to `<video_name>.json` next to the video and restored when the video is reopened
- Subtitle lines and their styles (including the positions) are saved there too, in a `subtitles` key
- The layers and keyframes of the keyframe tab are saved in a `keyframe_watermarks` key
- v2 also keeps the crop box, rotate, resize, speed, colours and audio options, in an `editor` key; v1 leaves them untouched

<!--
Adding a feature:
- Extends an existing area: add one bullet under its "###" heading.
- New area: add a new "###" section above this comment. The Table of Contents does not need to change.
- New shortcut: add one row to "Keyboard and Mouse Controls".
- Keep README.md and README_Vi.md in sync. New screenshots: scripts/doc_screenshots.py.
-->

## Keyboard and Mouse Controls

| Control | v2 | v1 |
| --- | --- | --- |
| `Space` | Play / pause, every page | Play / pause (Basic Cut, Audio) |
| `I` / `O` | Set segment start / end (Cut, Audio) | |
| `[` / `]` | Play slower / faster | Set segment start / end (Basic Cut, Audio) |
| `←` / `→` | Seek 5 seconds, every page | Seek 5 seconds |
| `↑` / `↓` | Volume up / down, every page | Volume up / down |
| `Ctrl+Z` / `Ctrl+Shift+Z` | Undo / redo, every page | Undo / redo (Keyframes) |
| `Ctrl+Enter` | Open Render | |
| `Ctrl+W` / `Cmd+W` | Close video, stop jobs | Close video, stop jobs |
| Mouse wheel / `Shift` + wheel | Zoom / scroll the timeline | Zoom / scroll the timeline |
| Drag a segment edge | Adjust start / end | Adjust start / end |

On macOS use `Cmd` instead of `Ctrl`.

## Your Files and Data

- Deleted originals are moved to the **system trash**, never erased permanently
- Project data is the `<video_name>.json` file next to the video
- The remembered answer (`delete_original.json`) and the language (`language.json`) are stored in:

| Platform | Folder                        |
| -------- | ----------------------------- |
| Windows  | `%LOCALAPPDATA%\minilossless\` |
| Linux    | `~/.cache/minilossless/`      |
| macOS    | `~/Library/Caches/minilossless/` |

### Diagnostics log

If the app freezes or crashes, it writes the stacks of all its threads to `diagnostics.log` in the folder above
(a freeze is recorded after about 8 seconds, so wait about 10 seconds before you force quit). Attach this file
when you report a problem. Unhandled errors are written there too. A log over 1 MB is moved to
`diagnostics.log.1`. On Linux and macOS you can also run `kill -USR1 <pid>` to write the stacks on demand.

## Build from Source

Requires Python 3.10. FFmpeg is taken from `assets/bin/` or from your `PATH`.

```bash
git clone https://github.com/apacheservices68/minilossless.git
cd minilossless
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt -r requirements-test.txt
python main.py
```

Release packages for Windows, Linux and macOS are built by GitHub Actions when a `v*` tag is pushed.

### Translations

Source strings are English, wrapped in `_()` (gettext). After adding or changing a string, run `./scripts/i18n.sh`, translate the new `msgstr` entries in `assets/locales/vi/LC_MESSAGES/app.po`, then run it again and commit the `.po` and `.mo` files.

## Built With

[Python](https://www.python.org/) · [PyQt6](https://pypi.org/project/PyQt6/) · [FFmpeg](https://ffmpeg.org/) · [OpenCV](https://opencv.org/) · [MediaPipe](https://github.com/google-ai-edge/mediapipe) · [ONNX Runtime](https://onnxruntime.ai/) · [Silero VAD](https://github.com/snakers4/silero-vad)

## Contributing

Bug reports and feature requests are welcome in [Issues](https://github.com/apacheservices68/minilossless/issues).

For pull requests:

- Keep UI code in `app/ui/`, media processing in `app/services/` and AI code in `app/ai/`
- Run long tasks in background workers so the UI stays responsive
- Add tests under `tests/` and run `./run_tests.sh` (Windows: `run_tests.bat`)
- Document new features in the [Features](#features) section
