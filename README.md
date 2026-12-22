# Mini LosslessCut

**English** | [Tiếng Việt](README_Vi.md)

A desktop video toolkit for lossless cutting and merging, with watermarking, cropping, audio muting and AI-powered privacy blur. Built with **PyQt6** and **FFmpeg**.

[![Latest release](https://img.shields.io/github/v/release/apacheservices68/minilossless)](https://github.com/apacheservices68/minilossless/releases/latest)
[![Build](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml/badge.svg)](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)

## Table of Contents

- [Download](#download)
- [Features](#features)
- [How to Use](#how-to-use)
- [Usage](#usage)
- [Changelog](docs/CHANGELOG.md)
- [User Documentation](docs/DOCUMENTATION.md)
- [User Documentation of the new interface (v2)](docs/DOCUMENTATION_V2.md)
- [FFmpeg commands used by the app](docs/FFMPEG-COMMANDS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Tests](docs/TESTING.md)
- [Keyboard and Mouse Controls](#keyboard-and-mouse-controls)
- [Your Files and Data](#your-files-and-data)
- [Build from Source](#build-from-source)
- [Built With](#built-with)
- [Contributing](#contributing)

## Download

Get the latest build from the **[Releases page](https://github.com/apacheservices68/minilossless/releases/latest)**.

| Platform       | Package                      | How to run                           |
| -------------- | ---------------------------- | ------------------------------------ |
| Windows 64-bit | `minilossless-win64.zip`     | Extract, then run `minilossless.exe` |
| Linux 64-bit   | `minilossless-linux64.tar.gz` | Extract, then run `./minilossless`   |

FFmpeg and the AI models are included in the packages. An NVIDIA GPU is optional and enables hardware acceleration (CUDA / NVENC).

## Features

### Cutting and Merging

- Lossless segment export without re-encoding
- Smart Cut (exact cut) mode for precise cut points
- Export segments as separate files, or also merge them into one
- Merge multiple videos of the same format without re-encoding
- Segment timeline with keyframe markers, zoom and draggable segment edges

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

### Audio Processing

- Mute the whole video or only selected segments
- Smart Mute: automatic voice detection with adjustable threshold, minimum duration and padding
- Optional beep sound in place of muted audio
- Volume boost from 0.001 to 30 dB, set with a slider or typed in dB (the video stream is copied, only the audio is re-encoded)
- Audio Fix: add a silent track or replace the audio, so Telegram does not turn a silent video into a GIF

### Crop, Resize and Rotate

- Interactive crop area, adjustable on the preview or by exact position and size
- Resize with optional aspect ratio lock
- Rotate with preview before applying
- Speed up or slow down a video, with an optional separate audio speed and fps (GPU when available)
- Cut multiple segments: keep the first N seconds of every M seconds, with a preview on the timeline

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

<!--
Adding a feature:
- Extends an existing area: add one bullet under its "###" heading.
- New area: add a new "###" section above this comment. The Table of Contents does not need to change.
- New shortcut: add one row to "Keyboard and Mouse Controls".
-->

## How to Use

Open a video with 📂, pick the tab for your task, then run the export. Hover a button to see its name. Step-by-step instructions with screenshots are in **[DOCUMENTATION.md](docs/DOCUMENTATION.md)**.

| I want to | In short |
| --- | --- |
| [Cut or merge without re-encoding](docs/DOCUMENTATION.md#2-basic-cut--main) | `[` and `]` mark a part, ➕ adds it, ⚡ exports |
| [Add text, pictures or AI blur](docs/DOCUMENTATION.md#3-advance-watermark--ai) | add the layers or filters, click 🚀 |
| [Mute or boost audio](docs/DOCUMENTATION.md#4-audio-processing) | mute parts, Smart Mute, volume, Audio Fix |
| [Crop](docs/DOCUMENTATION.md#5-crop-video) | drag the box, click ✂️ |
| [Resize, rotate, change speed, cut multiple segments](docs/DOCUMENTATION.md#6-resize--rotate) | set the value, apply |
| [Add subtitles](docs/DOCUMENTATION.md#7-subtitle) | type, load a file or use Auto caption, then 🎬 |
| [Animate text, pictures or pixelate](docs/DOCUMENTATION.md#8-manual-keyframes-watermark) | add a layer, move it at different times, 🎬 |
| [Fix a problem](docs/DOCUMENTATION.md#14-troubleshooting) | log console and `diagnostics.log` |

**Auto caption** writes Vietnamese subtitles from the speech and can color each word as it is spoken ([guide](docs/DOCUMENTATION.md#auto-caption-subtitles-from-speech)).

![Result: the spoken word is highlighted](docs/images/auto-caption-result.png)

## Usage

1. Open a video.
2. Pick the tab for your task:

| Tab                     | Purpose                                         |
| ----------------------- | ----------------------------------------------- |
| Basic Cut / Main        | Cut, merge, tracks, snapshots, quick watermark  |
| Advance Watermark & AI  | Text overlays, face blur, background blur       |
| Audio Processing        | Mute segments, Smart Mute, beep, volume boost    |
| Crop Video              | Crop the picture area                           |
| Resize & Rotate         | Change resolution, orientation or speed; cut multiple segments |
| Subtitle                | Type or load subtitles and burn them in         |
| Manual Keyframes Watermark | Text and pictures that move or fade over time |

3. Run the export. Progress and messages appear in the log console.
4. Continue with the processed video, which is loaded automatically.

The current video is **not** replaced in these cases:

- Basic Cut export to **separate files** (only *cut and merge* switches to the result)
- Snapshots
- Another job is still running, or you opened a different video in the meantime

Merging files picked with **Merge Videos...** loads the result without asking to delete anything.

## Keyboard and Mouse Controls

| Control             | Action                  | Where                       |
| ------------------- | ----------------------- | --------------------------- |
| `Space`             | Play / pause            | Basic Cut, Audio Processing |
| `[` / `]`           | Set segment start / end | Basic Cut, Audio Processing |
| `←` / `→`           | Seek 5 seconds          | Video players               |
| `↑` / `↓`           | Volume up / down        | Video players               |
| `Ctrl+W` / `Cmd+W`  | Close video, stop jobs  | Whole app                   |
| Mouse wheel         | Zoom the timeline       | Segment timeline            |
| `Shift` + wheel     | Scroll the timeline     | Segment timeline            |
| Drag a segment edge | Adjust start / end      | Segment timeline            |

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

Release packages for Windows and Linux are built by GitHub Actions when a `v*` tag is pushed.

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
