<!-- Author: Banh Vinh (@apacheservices68) -->
# Mini LosslessCut v2: user guide

English | [Tiếng Việt](DOCUMENTATION_V2_Vi.md) | [Guide of the classic interface (v1)](DOCUMENTATION.md)

v2 is the new, dark interface. Choose **Try v2** when the app starts. To go back: **Help > Switch to classic UI (v1)**. Files and projects are the same in both.

## Contents

1. [First steps](#1-first-steps)
2. [Cut](#2-cut)
3. [Watermark & AI](#3-watermark--ai)
4. [Audio](#4-audio)
5. [Crop](#5-crop)
6. [Resize & Rotate, colour and fade](#6-resize--rotate-colour-and-fade)
7. [Subtitle](#7-subtitle)
8. [Keyframes](#8-keyframes)
9. [Export settings](#9-export-settings)
10. [Keyboard shortcuts](#10-keyboard-shortcuts)
11. [Output files](#11-output-files)
12. [Troubleshooting](#12-troubleshooting)

## 1. First steps

- **Open a video**: drop a file anywhere on the window, or click **Open Video**. The last 10 videos are in **File > Open recent**.
- **Change page**: the bar at the bottom. All pages share one video and one playing position.
- **The blue button** at the bottom right always runs the open page. On a page with several tools it follows the tool you opened or edited last (blue line at its title).
- **Titles with an arrow**: click to open, click again to close.
- **1.0x** is the playing speed; click it to go back to 1x. **Fit** switches between the fitted picture and the actual size (1:1). Both change only what you see, not the exported file.
- **Undo** is `Ctrl+Z` and redo is `Ctrl+Shift+Z`, on every page. An exported file is not undone.
- **Log console** at the bottom of the right column lists what the app does; the status bar shows the latest line.
- **Language**: the **Language** menu. The app offers to restart.
- **New versions**: the app asks the download page at most once a day and shows one line. It downloads nothing. Switch it off in **Help > Tell me about new versions**.

Every tool saves a new file next to the original, then asks whether to delete the original. A deleted original goes to the system trash.

## 2. Cut

![Cut page](images/v2/cut_en.png)

Cuts without encoding the video again, so it is very fast and keeps the quality.

1. Play the video. Press `I` at the start and `O` at the end of a part.
2. Click **Add**. Repeat for other parts. Drag the edge of a segment on the waveform to adjust it.
3. Choose **Separate files** or a merged file, then click **Export Segments (Lossless)**.

- A normal cut starts at the nearest keyframe before your start, so it can be slightly longer. Tick **Enable Smart Cut** for the exact frame.
- **Number of equal parts**: type 5 and click **Split** to fill the list with 5 parts of the whole video, then export. The cuts move to the nearest keyframe, so the lengths differ a little; tick Smart Cut before splitting for exactly equal parts.
- **Tracks** chooses the tracks to keep; **Keep audio** switches the sound on or off.
- **Capture frame** saves the current picture as JPG or PNG.
- **Advanced tools**: a quick watermark, merging videos of the same format, and **Remove Silence**, which finds the speech and fills the segment list.
- Vertical and horizontal videos cannot be merged as they are. Choose a **Frame** in the file list, or in the notice the app shows: **Frame of the widest video, blurred sides** (list only) suits videos of one direction with different widths: the widest has no sides, the narrower ones get blurred sides up to the same width. **Square frame, blurred sides** puts every video into a square (at most 1920x1920) and fills the space with a blurred copy of the picture, **black bars** fits every video into the frame of the first one. All of them encode the videos again and write `<name>_Merged_<time>.mp4`.

## 3. Watermark & AI

![Watermark & AI page](images/v2/watermark_en.png)

1. Type the **Text** and click **Add text**, or click **Add image**.
2. Drag it on the video to place it. Set size, rotation, colour, border and opacity in the right column.
3. Open **AI Filters** to blur faces (shape, style and strength) or the background.
4. Click **Run AI export**.

## 4. Audio

![Audio page](images/v2/audio_en.png)

| Tool | What it does |
| --- | --- |
| Mute / Audio Controls | Mutes everything, the parts in the list, or the speech found by **Smart Mute**. **Beep** fills the muted parts |
| Volume (dB) | Makes the sound louder, with a limiter against distortion |
| Loudness | Brings the sound to the standard level for online video, podcasts or broadcast |
| Audio Fix (prevent gif) | Adds a silent track so Telegram does not turn the video into a GIF, or replaces the sound with another file |
| Noise reduction | Takes out a steady noise such as a fan, an air conditioner or hiss |

**Noise reduction**: choose Light, Medium or Strong and click **Remove noise**. The app measures the noise in the quiet moments, so it works best on speech. A video with music from start to end may sound dull: listen to the result before deleting the original. Start with Medium.

The tools of this page change only the sound; the picture is copied.

## 5. Crop

![Crop page](images/v2/crop_en.png)

1. Choose a ratio: **9:16** for TikTok / Reels, **1:1**, **4:5**, **16:9**, or **Free**.
2. Drag inside the box to move it, drag the yellow handles to resize it, or drag outside to draw a new one. You can also type exact numbers.
3. Check the **Result** and click **Crop**.

- **Follow face**: go to a moment where the face is clear, put the box near it and click. The app searches the whole video, then the box follows that face.
- **Find black bars**: fits the box to the picture inside the black bars.

## 6. Resize & Rotate, colour and fade

![Resize & Rotate page with Colour & fade open](images/v2/resize_en.png)

| Tool | What it does |
| --- | --- |
| Rotate & Flip | 90 / 180 / 270 degrees or a flip; click **Preview** before applying |
| Resize Video | Sets the width and height |
| Speed up & Slow down video | Changes the speed; the sound follows or has its own speed |
| Cut multiple segments | Keeps the first seconds of every period and joins them |
| Stabilize video | Reduces camera shake |
| Colour & fade | Basic colours, and a fade at the start and the end |

**Colour & fade**:

1. Pause on the scene you want to judge. The small picture shows the result at that moment.
2. Drag **Brightness**, **Contrast**, **Saturation** and **Warmth** (right is warmer, left is cooler).
3. Set **Fade in** and **Fade out** from 0.5 to 3 seconds if you want them. They fade picture and sound, and are not shown in the small picture.
4. Click **Apply colours**. **Reset** puts everything back to zero.

## 7. Subtitle

![Subtitle page](images/v2/subtitle_en.png)

1. Choose the source: **Type text**, **Load file** (.srt, .vtt), or **Auto caption** from the speech. With a video open you can also drop a subtitle file on the window.
2. Correct times and text in **Edit line**; **Now** takes the playing position.
3. Open **Style** for the font, size, colour, border and background. Drag the text on the video to place it.
4. Click **Burn subtitles**.

Auto caption understands Vietnamese only. The first time, the app downloads a speech model of about 740 MB; after that it works offline. Read the text through before exporting.

## 8. Keyframes

![Keyframes page](images/v2/keyframes_en.png)

Moves text, pictures or a pixelated area over time.

1. Add a text, image or pixelate layer at the playing position.
2. Go to another moment and drag the layer to a new place. The app adds a keyframe and moves the layer between the two.
3. Choose the movement: linear, discrete or smooth.
4. Click **Apply**.

For a pixelated area, **Follow face** makes the keyframes for you, from the playing position to the end of the area.

## 9. Export settings

![Export settings dialog](images/v2/export-settings_en.png)

The **Settings: Original** button stands beside the blue button on Watermark & AI, Crop, Resize & Rotate, Subtitle and Keyframes. One choice is used by all five pages, and it is **Original** again when you restart the app.

| Preset | Quality | Resolution |
| --- | --- | --- |
| Original | Original | Original |
| TikTok / Reels | High | 1080p |
| YouTube | High | Original |
| Zalo / Telegram | Small file | 720p |

- **Quality** is a share of the bitrate of the original: High about 150%, Medium 70%, Small file 40%.
- **H.265** makes smaller files, but old devices may not play them. It needs an MP4, MOV, MKV or TS file; others stay H.264.
- **Resolution** counts the shorter side, so a vertical 1080p video is 1080 x 1920. A smaller video is never enlarged. Resize Video uses the size you type instead.
- Cut and Audio do not encode the picture, so they have no such button.

## 10. Keyboard shortcuts

| Key | Action |
| --- | --- |
| `Space` | Play / pause, on every page |
| `]` / `[` | Play faster / slower by 0.1 (0.2x to 10x) |
| `I` / `O` | Set the start / end of a segment (Cut, Audio) |
| `Ctrl+Z` / `Ctrl+Shift+Z` | Undo / redo |
| `Ctrl+W` | Close the video and stop its jobs |

Use `Cmd` instead of `Ctrl` on macOS. In a text field these keys type normally. In v1, `[` and `]` set the start and the end instead.

## 11. Output files

| Tool | File name |
| --- | --- |
| Watermark & AI, Watermark Video (Cut) | `<name>_Watermark_<time>` |
| Mute / Noise reduction | `<name>_SmartMute_<time>` / `<name>_denoised` |
| Volume | `<name>_vol` |
| Crop / Resize / Rotate | `<name>_Crop_<time>` / `_Resize_<time>` / `_Rotate_<time>` |
| Stabilize / Colour & fade | `<name>_stabilized` / `<name>_color` |
| Subtitle / Keyframes | `<name>_sub` / `<name>_kf` |

`<time>` is month_day_year_hour_minute_second, for example `film_Crop_12_22_26_14_05_09.mp4`, so a new export never replaces an earlier one. The other tools in the table add a number to the name.

Segments joined on the Cut page go to `<name>_Merged_<time>` (`<name>_SmartCut_<time>` with Smart Cut).

Your work is saved in `<video name>.json` next to the video and comes back when you open it again. The settings of crop, rotate, colour and noise reduction are not saved.

## 12. Troubleshooting

- Open the **Log console** and read the last line. **Copy** puts the log on the clipboard for a report.
- **NVENC not available** in the status bar: the computer has no suitable NVIDIA GPU. The app uses the CPU, which is slower.
- **Noise reduction says there is no noise**: the quiet moments are already silent.
- The app freezes or closes: send `diagnostics.log`; the [v1 guide](DOCUMENTATION.md) says where it is.
