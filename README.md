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
- [Changelog](CHANGELOG.md)
- [User Documentation](DOCUMENTATION.md)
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

### Subtitles

- Type subtitle lines with a start and end time (or take the time from the playhead), or load an `.srt` / `.vtt` file
- A style for each line: font, size, text and outline color, bold, a background box (color and opacity); *Apply this style to all lines* copies the look
- **Auto caption** (Vietnamese): recognizes the speech of the video and fills the table with timed lines (faster-whisper + PhoWhisper); **Word by word** colors the word being spoken, like karaoke
- Double-click a cell in the table to edit it; drag a row to move its text to another time slot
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

The app has no manual inside, so this is the short version (the full guide is in [DOCUMENTATION.md](DOCUMENTATION.md)). Every button shows only an icon: **hover it to see its name**. Progress and errors appear in the **Global Log Console** at the bottom right.

### 1. Open a video

Click 📂 in **Video Input Source** at the top of any tab. All tabs share the same video. Press `Ctrl+W` (`Cmd+W`) to close it.

### 2. Cut without re-encoding (Basic Cut / Main)

1. Play the video, press `[` where the part should start and `]` where it should end (or use 🟢[ and ]🔴, or type the times in the Start / End boxes).
2. Click ➕ to add the segment. Select a segment and use ✏️ to update it or 🗑️ to delete it. Drag the edges of a segment on the timeline to fine-tune it.
3. Click ⚡ to export. Pick *separate files*, or also *merge* them into one, and Smart Cut when you need an exact cut point.
4. **Merge** (🔗): choose files of the same format, set the order, and the app checks they are compatible.
5. **Tracks**: switch video / audio tracks on or off and edit their metadata. **Keep audio** toggles discarding the audio.
6. 📸 captures the current frame as an image.

Tip: the lossless cut can only start at a keyframe (the markers on the timeline). Use Smart Cut when the exact frame matters. A lossless cut with no keyframe inside it starts at the keyframe before your start, so it can be a little longer than the range you picked.

### 3. Watermark, text and AI blur (Advance Watermark & AI)

1. ➕ adds a text overlay: type the text, then set size, rotation, opacity, color and border. Drag it on the preview to move it.
2. 🖼️ adds an image watermark. Press ❓ to see how to move, resize, rotate and skew it.
3. In **AI Filters** choose face blur, background blur or both, and the blur style. CUDA is used when available.
4. Click 🚀 to render. This re-encodes the video.

### 4. Audio (Audio Processing)

- **Mute / Audio Controls**: tick *Mute All*, or add segments in the Segments Manager to mute only those parts. *Smart Mute* finds speech by itself (tune threshold, minimum duration and padding); *Beep* replaces muted audio with a beep. Click 🚀.
- **Volume (dB)**: drag the slider or type a value from 0.001 to 30 dB, then click 🔊. It only boosts; the result is saved as `<name>_vol`.
- **Audio Fix**: *Prevent GIF* adds a silent track, *Replace with audio* uses a file you choose (it loops if shorter than the video). Click 🎞️. Telegram turns videos without sound into GIFs, which is why this exists.

### 5. Crop (Crop Video)

Drag the crop box on the preview, or type the exact position and size. The rulers show the video size and highlight the crop range. ↩️ resets, ✂️ processes.

### 6. Resize, rotate and speed (Resize & Rotate)

- **Resize**: set the size (lock the aspect ratio to keep the shape), click 📐.
- **Rotate**: 👁️ previews, 🔄 applies.
- **Speed up & Slow down**: choose the direction and the video speed. Tick *Speed audio too* for a separate audio speed. Output fps follows the source fps times the speed unless you set it. Click ⏩.

### 7. Subtitles (Subtitle)

- **Type text**: ➕ adds a line at the playhead; edit its start, end and text below the table (⏱️ takes the playhead time).
- **Load file**: pick an `.srt` or `.vtt`; the lines fill the same table and can still be edited.
- **Auto caption**: the app writes the subtitles from the speech, see below.
- Pick a line, then set its font, size (% of the video height), colors, outline and background (choose a color, then the opacity), and drag the text on the preview to place it. A new line starts with the style on screen; *Apply this style to all lines* copies the look to every line.
- Tick **Word by word** (and pick its color) to color each word while it is spoken; this applies to every line and needs lines from Auto caption.
- Click 🎬 (next to the line count) to burn the subtitles into a new `_sub` video. This re-encodes the video.

#### Auto caption: subtitles from speech

The app listens to the video, writes the Vietnamese speech as timed lines and can color each word while it is spoken.

![Auto caption in the Subtitle tab](docs/images/auto-caption.png)

1. Once: create the speech model ([Windows, Linux, macOS](DOCUMENTATION.md#step-1-set-up-the-speech-model-once); it is not in the download).
2. Subtitle tab → **Auto caption** → optional hint words → **Generate captions**.
3. Fix wrong words in the table, choose the style, tick **Word by word** if you like.
4. Click 🎬 to burn them in.

![Result: the spoken word is highlighted](docs/images/auto-caption-result.png)

Full guide: [Auto caption](DOCUMENTATION.md#auto-caption-subtitles-from-speech).

### 8. Keyframe watermark (Manual Keyframes Watermark)

- 🅣 adds a text layer and 🖼️ a picture layer at the playhead; they show until the end of the video.
- Move the playhead, then drag the layer on the preview (or type X, Y, Size, Rotation, Opacity): a keyframe is made at that time (a click that changes nothing makes none) and the layer glides between keyframes.
- The bar shows a diamond per keyframe (red when the playhead is on it). ⏮️ / ⏭️ jump to the previous / next keyframe; the ◆ button adds a keyframe, and becomes ◇ to delete the one under the playhead. The layer stays.
- The bar keeps the diamonds of the selected layer. *Show from / to* sets when the layer is visible. ✂️ deletes the layer from the playhead on (it still shows before that); 🗑️ deletes the whole layer.
- ▦ adds a pixelate area (a red frame you drag and resize, with its size shown inside). A small window asks for Block Size X / Y and the interpolation once; to change them, delete the area and add it again. It follows keyframes like any other layer.
- The select next to the keyframe buttons sets how the layer moves between keyframes: *Linear*, *Discrete* (jumps at each keyframe) or *Smooth* (eased curve). It applies at once.
- Click 🎬 (the last button of the keyframe row) to draw the layers into a new `_kf` video. This re-encodes the video, and is slower the more layers move.

### 9. After processing

The new file is loaded at once in the open tab, and in the other tabs when you open them (with a spinner). A window asks whether to delete the original (it goes to the system trash); tick *Remember my choice* to stop being asked, and use **Clear Cache** to ask again. Output files are written next to the source with a suffix such as `_vol`, `_nogif` or `_smart_mute`, and an existing file is never overwritten.

### Troubleshooting

- Nothing happens when you click a button: a job may already be running (the button shows its progress). Wait, or close the video with `Ctrl+W` to cancel it.
- A tab still shows the time of a closed video: update to 1.0.34 or later (it needed a second `Ctrl+W` before).
- The result looks wrong: read the log console, and attach `diagnostics.log` when reporting a problem (see [Diagnostics log](#diagnostics-log)).

## Usage

1. Open a video.
2. Pick the tab for your task:

| Tab                     | Purpose                                         |
| ----------------------- | ----------------------------------------------- |
| Basic Cut / Main        | Cut, merge, tracks, snapshots, quick watermark  |
| Advance Watermark & AI  | Text overlays, face blur, background blur       |
| Audio Processing        | Mute segments, Smart Mute, beep, volume boost    |
| Crop Video              | Crop the picture area                           |
| Resize & Rotate         | Change resolution or orientation                |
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
