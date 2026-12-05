# Mini LosslessCut

**English** | [Tiếng Việt](README_Vi.md)

A desktop video toolkit for lossless cutting and merging, with watermarking, cropping, audio muting and AI-powered privacy blur. Built with **PyQt6** and **FFmpeg**.

[![Latest release](https://img.shields.io/github/v/release/apacheservices68/minilossless)](https://github.com/apacheservices68/minilossless/releases/latest)
[![Build](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml/badge.svg)](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)

## Table of Contents

- [Download](#download)
- [Features](#features)
- [Usage](#usage)
- [Keyboard and Mouse Controls](#keyboard-and-mouse-controls)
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
- Multiple text overlays with adjustable size, rotation and opacity, placed directly on the preview

### AI Privacy Filters

- Face blur: Gaussian, pixelate, box blur or blackout
- Square or elliptical blur area, or replace faces with an image
- Background blur
- Optional CUDA acceleration

### Audio Processing

- Mute the whole video or only selected segments
- Smart Mute: automatic voice detection with adjustable threshold, minimum duration and padding
- Optional beep sound in place of muted audio

### Crop, Resize and Rotate

- Interactive crop area, adjustable on the preview or by exact position and size
- Resize with optional aspect ratio lock
- Rotate with preview before applying

### Project Files

- Work is saved automatically to `<video_name>.json` next to the video and restored when the video is reopened

<!--
Adding a feature:
- Extends an existing area: add one bullet under its "###" heading.
- New area: add a new "###" section above this comment. The Table of Contents does not need to change.
- New shortcut: add one row to "Keyboard and Mouse Controls".
-->

## Usage

1. Open a video.
2. Pick the tab for your task:

| Tab                     | Purpose                                         |
| ----------------------- | ----------------------------------------------- |
| Basic Cut / Main        | Cut, merge, tracks, snapshots, quick watermark  |
| Advance Watermark & AI  | Text overlays, face blur, background blur       |
| Audio Processing        | Mute segments, Smart Mute, beep replacement     |
| Crop Video              | Crop the picture area                           |
| Resize & Rotate         | Change resolution or orientation                |

3. Run the export. Progress and messages appear in the log console.

## Keyboard and Mouse Controls

| Control             | Action                  | Where                       |
| ------------------- | ----------------------- | --------------------------- |
| `Space`             | Play / pause            | Basic Cut, Audio Processing |
| `[` / `]`           | Set segment start / end | Basic Cut, Audio Processing |
| `←` / `→`           | Seek 5 seconds          | Video players               |
| `↑` / `↓`           | Volume up / down        | Video players               |
| `Ctrl+W` / `Cmd+W`  | Close the current video | Whole app                   |
| Mouse wheel         | Zoom the timeline       | Segment timeline            |
| `Shift` + wheel     | Scroll the timeline     | Segment timeline            |
| Drag a segment edge | Adjust start / end      | Segment timeline            |

## Built With

[Python](https://www.python.org/) · [PyQt6](https://pypi.org/project/PyQt6/) · [FFmpeg](https://ffmpeg.org/) · [OpenCV](https://opencv.org/) · [MediaPipe](https://github.com/google-ai-edge/mediapipe) · [ONNX Runtime](https://onnxruntime.ai/) · [Silero VAD](https://github.com/snakers4/silero-vad)

## Contributing

Bug reports and feature requests are welcome in [Issues](https://github.com/apacheservices68/minilossless/issues).

For pull requests:

- Keep UI code in `app/ui/`, media processing in `app/services/` and AI code in `app/ai/`
- Run long tasks in background workers so the UI stays responsive
- Add tests under `tests/` and run `./run_tests.sh` (Windows: `run_tests.bat`)
- Document new features in the [Features](#features) section
