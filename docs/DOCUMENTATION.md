<!-- Author: Banh Vinh (@apacheservices68) -->
# Mini LosslessCut — User Documentation

Tiếng Việt: [DOCUMENTATION_Vi.md](DOCUMENTATION_Vi.md) · Overview and download: [README.md](../README.md) · Versions: [CHANGELOG.md](CHANGELOG.md)

This guide is for people who use the app. Every button shows only an icon: **hover it to see its name**. Progress and errors appear in the **Global Log Console** at the bottom right of the window.

## Contents

1. [Basics](#1-basics)
2. [Basic Cut / Main](#2-basic-cut--main)
3. [Advance Watermark & AI](#3-advance-watermark--ai)
4. [Audio Processing](#4-audio-processing)
5. [Crop Video](#5-crop-video)
6. [Resize & Rotate](#6-resize--rotate)
7. [Subtitle](#7-subtitle)
    - [Auto caption (subtitles from speech)](#auto-caption-subtitles-from-speech)
8. [Manual Keyframes Watermark](#8-manual-keyframes-watermark)
9. [After a job finishes](#9-after-a-job-finishes)
10. [Output files](#10-output-files)
11. [Project files and saved settings](#11-project-files-and-saved-settings)
12. [Keyboard and mouse](#12-keyboard-and-mouse)
13. [Lossless cut or re-encode?](#13-lossless-cut-or-re-encode)
14. [Troubleshooting](#14-troubleshooting)

## 1. Basics

- **Install**: download the package for your system from the Releases page, extract it and run `minilossless.exe` (Windows) or `./minilossless` (Linux). FFmpeg and the AI models are included.
- **Open a video**: click 📂 in *Video Input Source* at the top of any tab. All tabs share the same video, but each tab loads it into its own player only when you open that tab: the first time you open a tab (or when it still holds an older video) a spinner shows for a second or so, and a tab that already has the video opens at once. This keeps the app light on memory.
- **AV1 videos** (common from Facebook and YouTube): the app first makes a copy for playback, with a progress bar. Cutting and exporting still use your original file.
- **Close the video**: `Ctrl+W` (`Cmd+W` on macOS). This also cancels any job that is running for it.
- **GPU**: an NVIDIA GPU is optional. When it is found, re-encoding tools use NVENC / CUDA, and fall back to the CPU if the GPU fails.
- **Language**: English or Vietnamese. Use 🌐 (top-right) to switch; the app offers to restart.
- **Clear Cache** (top-right) forgets the remembered "delete the original?" answer and resets the saved language.

## 2. Basic Cut / Main

![Basic Cut / Main tab](images/basic-cut.png)

Cuts parts of a video **without re-encoding**, so it is fast and keeps the quality.

1. Play the video. Press `[` where a part starts and `]` where it ends, or type the times in the Start / End boxes.
2. Click ➕ to add the segment. Select one to update it (✏️) or delete it (🗑️). Drag a segment edge on the timeline to fine-tune it.
3. Click ⚡ to export. Choose **separate files**, or **merge** the segments into one file.
4. Tick **Smart Cut** when you need the exact cut point (see [section 13](#13-lossless-cut-or-re-encode)).

Other tools on this tab:

- **Merge Videos (🔗)**: pick several files of the same format, set their order. The app checks they are compatible before merging. The result is loaded without asking to delete anything.
- **Tracks**: turn video / audio tracks on or off and edit their metadata (title, language). **Keep audio** toggles throwing the audio away.
- **Snapshot (📸)**: saves the current frame as PNG or JPG. The current video stays open.
- **Quick watermark**: a text or image stamped on the whole video (re-encodes).
- The timeline shows keyframe markers; the mouse wheel zooms it, `Shift` + wheel scrolls it.

## 3. Advance Watermark & AI

![Advance Watermark & AI tab](images/advance-ai.png)

Re-encodes the video with overlays and privacy blur.

- **Text overlay (➕)**: type the text, set size, rotation, opacity, color and border. Drag it on the preview to place it.
- **Image overlay (🖼️)**: choose a PNG/JPG/etc. Press ❓ to see how to move, resize, rotate and skew it.
- **AI Filters**: *Face blur* (square, ellipse or replace with an image; Gaussian, pixel, box or blackout style; strength; the top % of the face to cover) and *Background blur*. They can be combined.
- Click 🚀 to render. It writes `<name>_watermark_output.mp4`.

## 4. Audio Processing

![Audio Processing tab](images/audio.png)

- **Mute / Audio Controls**: tick *Mute All*, or add segments in the Segments Manager to mute only those parts. *Smart Mute* finds speech by itself (tune threshold, minimum duration and padding). *Beep* replaces muted audio with a beep. Click 🚀 (`_smart_mute`).
- **Volume (dB)**: slider or typed value from 0.001 to 30 dB. It only boosts, and a limiter stops peaks from clipping, so a loud video may gain less than the number you typed. Click 🔊 (`_vol`).
- **Audio Fix**: *Prevent GIF* adds a silent audio track; *Replace with audio* uses a file you choose (it loops if shorter than the video). Click 🎞️. Telegram turns videos without sound into GIFs, which is why this exists. The video picture is copied, not re-encoded.

## 5. Crop Video

![Crop Video tab](images/crop.png)

Drag the crop box on the preview, or type the exact X, Y, width and height. The rulers show the video size and highlight the crop range. ↩️ resets the box, ✂️ crops (`_cropped`).

## 6. Resize & Rotate

![Resize & Rotate tab](images/resize-rotate.png)

- **Resize**: set width and height (🔒 *Keep Ratio* keeps the shape), click 📐 (`_resized`).
- **Rotate**: choose 90°, 180°, 270° or a flip. 👁️ previews, 🔄 applies (`_rotated`).
- **Speed up / Slow down**: pick the direction and the video speed. Tick *Speed audio too* to follow the video, or untick it for a separate audio speed. Output fps follows the source fps times the speed (between 1 and 60), or set it by hand. Click ⏩.
- **Cut multiple segments**: keeps the first part of every cycle and joins the pieces. *Keep length (s)* is how much stays at the start of each cycle (default 1), *Repeat every (s)* is the cycle length, from the start of one kept segment to the start of the next (default 5). Example: 2 and 10 keep 2 s out of every 10 s. The timeline shows the result: the removed parts are dimmed, a faint line marks where each kept segment starts. Keep length must be smaller than Repeat every, otherwise a message appears and the button is locked. Click ✂️ (`_cut2s_every10s`). The video is re-encoded at the source bitrate and the audio to AAC.

## 7. Subtitle

![Subtitle tab](images/subtitle.png)

- **Type text**: ➕ adds a line at the playhead, listed above the selected one. Edit its start, end and text under the table (⏱️ takes the playhead time). Double-click a cell to edit it.
- **Load file**: pick an `.srt` or `.vtt`; the lines fill the same table and stay editable.
- **Auto caption**: the app writes the subtitles from the speech in the video. See [Auto caption](#auto-caption-subtitles-from-speech) below.
- **Style** (for the selected line): font, size (% of the video height), colors, outline and a background box (choose a color, then the opacity; 0 = off). Drag the text on the preview to place it. A new line starts with the style on screen; *Apply this style to all lines* copies the look to every line (positions are kept).
- **Word by word**: colors each word while it is spoken, in the Highlight color. It applies to every line and needs lines from Auto caption.
- Click 🎬 (next to the line count) to burn the subtitles into a new `<name>_sub.mp4`. This re-encodes the video at the original video bitrate; the audio is copied.

### Auto caption (subtitles from speech)

Auto caption listens to the video, writes what is said and times every word. It understands **Vietnamese only**: speech in other languages (such as English) comes out as wrong text, and the app does not translate. With two voices at once the louder one is usually followed, so check the result.

![Subtitle tab in Auto caption mode: the recognized lines, the preview and the style block](images/auto-caption.png)

#### Step 1: download the speech model (once, automatic)

Choose **Auto caption** in the Subtitle tab. The first time, the app downloads the speech model by itself and shows the progress. There is nothing to install or type.

![The speech model download dialog with its progress bar](images/model-download.png)

- About 740 MB is downloaded, once. Keep the window open until it closes by itself. After that, recognition works offline.
- If you close the window, the app asks first: without the model Auto caption cannot be used. To get it later, choose Auto caption again or click **Download the speech model**; the download continues where it stopped.
- If the internet drops, click **Try again**.

#### Step 2: make the captions

1. Open the video (📂) and go to the **Subtitle** tab.
2. Choose **Auto caption** (next to *Type text* and *Load file*).
3. Optional: type **hint words** in the box, such as names, places or product names that are said in the video, separated by commas. They help the spelling.
4. Click **Generate captions**. The progress bar moves while the app listens; **Cancel** stops it. If the table already has lines, the app asks before replacing them.

An NVIDIA GPU is used when it works. On the CPU it takes about as long as the video (12-thread CPU).

#### Step 3: check and fix the text

- The table fills with short lines (about 32 characters, 4 seconds) with their start and end times.
- Click a line to see it on the video. Fix a wrong word by double-clicking the cell, or in *Edit Line* and then ✔️. Fixing the text keeps the word highlight.
- Add (➕) or delete (🗑️) lines as with typed subtitles. ➕ adds a line above the selected one; drag a row to reorder it. A line keeps its time until you change it. Always check the result: noise or music can be heard as words.

#### Step 4: style it

- Pick a line, then set the font, size, colors, outline and **background box** (choose a color, then the opacity). Drag the text on the preview to move it.
- **Apply this style to all lines** gives every line the same look (positions are kept).
- Tick **Word by word** and pick the **Highlight** color to color each word while it is spoken, like karaoke. It applies to all lines. Lines you typed yourself or loaded from a file have no word times, so they are not highlighted.
- The colored word is **not shown in the preview**, only in the burned video.

#### Step 5: burn the subtitles

Click 🎬 next to the line count. The result is a new file `<name>_sub.mp4` (the video is re-encoded):

![A frame of the result: the word being spoken is colored yellow on a dark background box](images/auto-caption-result.png)

#### If something goes wrong

- **Generate captions is greyed out**: the model is not downloaded yet. Click **Download the speech model** (step 1).
- **"Not enough free disk space"**: free up about 850 MB on the system drive and try again.
- **"No speech was found in this video"**: check that the video has sound with someone speaking Vietnamese.
- **The GPU failed**: the app carries on with the CPU by itself.
- **Another error**: report it with the log text and `diagnostics.log` (see [section 11](#11-project-files-and-saved-settings)).

## 8. Manual Keyframes Watermark

![Manual Keyframes Watermark tab: a text layer and a pixelate area (red frame)](images/keyframes.png)

Text, pictures and blur areas that move, resize, rotate, skew or fade over time, like keyframes in a video editor.

**Layers**

- 🅣 adds a text layer, 🖼️ a picture layer, ▦ a pixelate area, all at the playhead. They show until the end of the video unless you set *Show from / to*.
- The layer list sets which layer is edited and its stacking order.
- ✂️ deletes the layer from the playhead on (it still shows before that); 🗑️ removes the whole layer.

**Keyframes**

1. Move the playhead to a time, then drag the layer on the preview (or type X, Y, Size, Rotation, Opacity). A keyframe is made at that time. A click that changes nothing makes none.
2. Between two keyframes the layer glides. Move the playhead to see it.
3. The bar shows a diamond per keyframe (red when the playhead is on it) for the selected layer. ⏮️ / ⏭️ jump to the previous / next keyframe. The ◆ button adds a keyframe; on a keyframe it shows ◇ and deletes it. The layer itself always stays.
4. The select next to the keyframe buttons sets the interpolation of the layer, and applies at once: **Linear** (even), **Discrete** (jumps at each keyframe), **Smooth** (eased curve).

**Undo**: `Ctrl+Z` takes back the last change of the layers (adding, deleting, moving, keyframes, typed values, following a face), up to 100 steps; `Ctrl+Shift+Z` makes it again. Opening another video clears the steps.

**Pixelate area (▦)**

- A red frame on the preview: drag to move, drag a corner to resize, drag just outside a corner to turn it (`Shift`: steps of 15°); its size is shown inside the frame. X, Y, Width, Height and Rotation are keyframed like any layer.
- When you add it, a small window asks for **Block Size X / Y** (how coarse the mosaic is) and the interpolation. These cannot be changed later: delete the area and add it again.
- Block Size is only shown while a pixelate area is selected.
- **Follow a face (🙂)**: put the playhead where the face appears, drag the area near it, and click 🙂 in *Layer Properties* (click again to stop). From the playhead to the end of the area, keyframes for position, size and rotation are made so the area stays on that face, and the interpolation becomes Linear. Existing keyframes after the playhead are replaced (you are asked first). Play the video to check the result; the log tells when the face was out of sight for more than a second.

**Export**: click 🎬 (the last button on the keyframe row). The layers are drawn frame by frame into `<name>_kf.mp4`. This re-encodes the video, and is slower the more layers move.

## 9. After a job finishes

- The new file is loaded in the tab you have open at once, and in the other tabs when you open them (with the spinner). The inputs of the finished tool are reset so you can carry on in another tab.
- A window asks whether to delete the original file (optionally with its project data). It goes to the **system trash**, never erased permanently. Tick *Remember my choice* to stop being asked; **Clear Cache** asks again.
- The current video is **not** replaced after: Basic Cut to separate files, snapshots, or when you opened a different video meanwhile.
- A running job is shown on its button. A job cannot be started twice.
- Closing the app during a job asks for confirmation, stops FFmpeg and removes half-written files.

## 10. Output files

Written next to the source video; most tools add a number when the file already exists. The merged cuts, Watermark, Smart Mute, Crop, Resize and Rotate use a fixed name and overwrite the file of an earlier run: rename it first to keep it.

| Tool | Output |
| --- | --- |
| Lossless cut, separate | `<name>_<n>_<start>_<end>.mp4` |
| Lossless cut, merged | `<name>_merged.mp4` |
| Smart Cut | `<name>_seg<n>_<start>_<end>.mp4` / `<name>_smartcut_merged.mp4` |
| Advance Watermark & AI | `<name>_watermark_output.mp4` |
| Smart Mute | `<name>_smart_mute.mp4` |
| Volume | `<name>_vol.mp4` |
| Crop / Resize / Rotate | `_cropped` / `_resized` / `_rotated` |
| Cut multiple segments | `_cut2s_every10s` (the numbers you typed) |
| Subtitle | `<name>_sub.mp4` |
| Keyframe watermark | `<name>_kf.mp4` |

## 11. Project files and saved settings

- Your work is saved automatically to `<video_name>.json` next to the video and restored when you open the video again. It keeps segments, overlays, subtitle lines and style, and the keyframe layers.
- The remembered answer (`delete_original.json`) and the language (`language.json`) are stored in `%LOCALAPPDATA%\minilossless\` (Windows), `~/.cache/minilossless/` (Linux) or `~/Library/Caches/minilossless/` (macOS).
- If the app freezes or crashes it writes `diagnostics.log` in that folder (a freeze is recorded after about 8 seconds). Attach it when you report a problem.

## 12. Keyboard and mouse

| Control | Action | Where |
| --- | --- | --- |
| `Space` | Play / pause | Basic Cut, Audio Processing |
| `[` / `]` | Set segment start / end | Basic Cut, Audio Processing |
| `←` / `→` | Seek 5 seconds | Video players |
| `↑` / `↓` | Volume up / down | Video players |
| `Ctrl+W` / `Cmd+W` | Close video, stop jobs | Whole app |
| Mouse wheel | Zoom the timeline | Segment timeline |
| `Shift` + wheel | Scroll the timeline | Segment timeline |
| Drag a segment edge | Adjust start / end | Segment timeline |

## 13. Lossless cut or re-encode?

| | Lossless cut | Smart Cut | Re-encoding tools |
| --- | --- | --- | --- |
| Speed | Very fast | Fast (re-encodes only the ends) | Slower |
| Quality | Unchanged | Unchanged except the ends | Re-encoded |
| Cut point | Keyframe only | Exact frame | — |

A lossless cut can only start at a keyframe (the markers on the timeline). If there is no keyframe inside your range, the cut starts at the keyframe **before** your start, so the file can be a little longer than the range you picked. Use Smart Cut when the exact frame matters.

Screen recordings often have very few keyframes, which makes this more visible.

## 14. Troubleshooting

- **Nothing happens on click**: a job may be running (the button shows its progress). Wait, or press `Ctrl+W` to cancel it.
- **The app does not answer after a job**: wait about 10 seconds, then check `diagnostics.log` (see section 11) and report it with that file. Update to the latest release first.
- **A video stutters for about a second at the joins in the app's player** (other players are fine): the file was made by an older version's Smart Cut / merge. Cut or merge it again from the original with the current version.
- **Subtitles or text show the wrong font**: pick a font in the style block; the bundled font is used by default.
- **A tab still shows the time of a closed video** (a second `Ctrl+W` was needed): fixed in 1.0.34, please update.
- **The result looks wrong**: read the Global Log Console; it shows the FFmpeg messages.
- **Reporting a problem**: open an issue at <https://github.com/apacheservices68/minilossless/issues> with the version, the steps, the log and `diagnostics.log`.
