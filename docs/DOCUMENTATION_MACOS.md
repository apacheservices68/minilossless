<!-- Author: Banh Vinh (@apacheservices68) -->
# Mini LosslessCut on a Mac: user guide

English | [Tiếng Việt](DOCUMENTATION_MACOS_Vi.md) | [Guide for Windows and Linux](DOCUMENTATION_V2.md) | [Home](../README.md) | [Versions](CHANGELOG.md)

All pictures on this page were taken on macOS 15. On every picture, **the number in the orange circle is the number of the step** written right below it.

## Contents

- [Installing on a Mac](#installing-on-a-mac)

1. [First steps](#1-first-steps)
2. [Cut](#2-cut)
3. [Watermark & AI](#3-watermark--ai)
4. [Audio](#4-audio)
5. [Crop](#5-crop)
6. [Resize, rotate, speed, colour](#6-resize-rotate-speed-colour)
7. [Subtitle](#7-subtitle)
8. [Keyframes](#8-keyframes)
9. [Put all edits into one file (Render)](#9-put-all-edits-into-one-file-render)
10. [Export settings of the pages](#10-export-settings-of-the-pages)
11. [Keyboard shortcuts](#11-keyboard-shortcuts)
12. [Output files and the project file](#12-output-files-and-the-project-file)
13. [Troubleshooting](#13-troubleshooting)

## Installing on a Mac

**Which Macs**: Apple silicon (M1 or newer) with macOS 15 or later. Intel Macs cannot run it. To see what you have: Apple menu > **About This Mac**.

1. Download `minilossless-macos-arm64.dmg` from the [Releases page](https://github.com/apacheservices68/minilossless/releases/latest) and double-click it.
2. Drag **Mini LosslessCut** onto **Applications**.

![The window of the disk image: the app and the Applications folder](images/mac/install-dmg.png)

### Opening it the first time

The app has no paid Apple certificate, so macOS blocks it the first time. This is needed only once:

1. Open the app in **Applications**. macOS checks it first (**Verifying**), which can take more than a minute.
2. When this box appears, click **Done**. Do not click **Move to Trash**: that deletes the app.

   ![macOS says the app was not opened: choose Done](images/mac/install-blocked.png)

3. Open **System Settings > Privacy & Security**, scroll down to **Security**, click **Open Anyway** next to Mini LosslessCut, and confirm.

No **Open Anyway**? Open the app once more so that the box appears, then come back to this page. Do this only with the file from the Releases page above.

FFmpeg and the AI models are inside the app. Only automatic subtitles download a speech model, the first time.

### What differs from Windows and Linux

- **Stabilize video** is not available yet.
- Version 1.0.51: the names of the two tabs at the top of the Render window stand on grey and are hard to read, but they work. The next version has it repaired, as in the pictures.
- Videos are exported with the CPU; the acceleration of Apple chips is not used yet.
- The window is at least about 1240 points wide. If its right edge is out of sight: **System Settings > Displays**, choose a size with more space.

## 1. First steps

![The window with a video open](images/mac/open_en.png)

1. **Open a video**: click this button, or drop a file anywhere on the window. The last 10 videos are in **File > Open recent**.
2. **Change page** in the bar at the bottom. All pages share one video and one playing position.
3. **The viewer**, the waveform and the play buttons.
4. **The tools** of the page. A title with an arrow opens on a click and closes on another.
5. **The log console** lists what the app does; the status bar shows the latest line too.

Good to know:

- **The blue button** at the bottom right always runs the open page. On a page with several tools it follows the tool you opened or edited last (blue line at its title).
- **1.0x** is the playing speed; click it to go back to 1x. **Fit** switches between the fitted picture and the actual size (1:1). Both change only what you see, not the exported file.
- **Undo** is `Cmd+Z` and redo is `Cmd+Shift+Z`, on every page. An exported file is not undone.
- **The menus are at the top of the screen**, not in the window, as in every Mac app: File, Edit, View, Project, Tools, Language, Help.

  ![The menu bar at the top of the screen](images/mac/menu_en.png)

- **Language**: the **Language** menu. The app offers to restart.
- **New versions**: the app asks the download page at most once a day and shows one line. It downloads nothing. Switch it off in **Help > Tell me about new versions**.

### Two ways to export

| | The blue button of a page | Project > Render |
| --- | --- | --- |
| Exports | Only the tool of that page | The edits of all pages, at once |
| Good for | One single job | Several jobs on one video |
| Quality | Every export encodes once more | Encoded once, so the picture stays sharper |

A blue button saves a new file next to the original, then the app asks whether to delete the original. A deleted file goes to the system trash.

![The question whether to delete the original, after a job](images/mac/finished_en.png)

## 2. Cut

Cuts without encoding the video again, so it is very fast and keeps the quality.

![The steps of cutting a video](images/mac/cut_en.png)

1. Click the waveform to go to the place to cut. The wheel zooms, `Shift` + wheel scrolls.
2. Click **Set start (I)** at the start and **Set end (O)** at the end. You can also type the times in the **Start** and **End** boxes.
3. Click **Add**. Repeat for other parts.
4. The segments are in the list and coloured on the waveform. Drag an edge to adjust it; choose a row to **Update** or **Delete** it.
5. Choose **Separate files**, or **Merge & Separate** for one joined file.
6. A normal cut starts at the keyframe before your start, so it can be slightly longer. Tick **Enable Smart Cut** for the exact frame.
7. Click **Export Segments (Lossless)**.

### The other tools of the Cut page

![Equal parts, tracks, capture, quick watermark, merge, remove silence](images/mac/cut-tools_en.png)

1. **Equal parts**: type a number and click **Split** to fill the list. The cuts move to the nearest keyframe, so the lengths differ a little; tick Smart Cut before splitting for exactly equal parts.
2. **Tracks** opens the list of tracks to keep; **Keep audio** switches the sound on or off.
3. **Capture frame** saves the current picture as JPG or PNG.
4. A quick **watermark**: a text or a picture in a corner, for the whole video.
5. **Merge Videos...** joins several files, see below.
6. **Remove Silence**: set how long a silence must be and how much to keep around the speech, then click **Find speech**. The parts with speech fill the segment list; check them and export.

![Choosing tracks and editing their metadata](images/mac/tracks_en.png)

Untick a track in the first column to leave it out. The lower table edits the metadata of the chosen track, such as the language. Click **Save**.

### Merge several videos

![The steps of merging videos](images/mac/merge_en.png)

1. **Add files**.
2. Drag to change the order; the top file plays first.
3. Or use **Up**, **Down** and **Sort A→Z**.
4. Choose a **Frame** (table below).
5. Click **Merge files**.

| Frame | When to use it |
| --- | --- |
| Join as they are (no re-encode) | Videos of the same format and size. The fastest |
| Frame of the widest video, blurred sides | One direction, different widths: the narrower videos get blurred sides up to the widest |
| Square frame, blurred sides | Vertical and horizontal videos together; the frame is at most 1920x1920 |
| Frame of the first video, black bars | Vertical and horizontal videos together, the space is filled with black |

The last three encode the videos again, so they take longer. If you join vertical and horizontal videos as they are, the app stops and asks.

## 3. Watermark & AI

![The steps of adding a text](images/mac/watermark_en.png)

1. Type the **Text**.
2. Click **Add text**, or **Add image** for a logo.
3. Drag the text or picture on the video to place it. Drag the corners of a picture to resize, turn or skew it; **Help** lists the gestures.
4. Set the size, rotation, colour, border and opacity of the chosen layer.
5. Click **Run AI export**.

### Blur faces and the background

![The steps of blurring faces, with the sample region](images/mac/ai-blur_en.png)

1. Open **AI Filters** and tick **Face**. The number beside it is the top part of the face to cover; 0 is the whole face.
2. Choose the shape (square, ellipse or a picture instead), the style and the strength.
3. **The sample region** shows the chosen blur at once. Drag it over a face to judge it. It is only a sample and is not in the exported file: the export finds every face by itself.
4. Tick **BG** to blur the background. This has no preview.
5. Click **Run AI export**.

## 4. Audio

The tools of this page change only the sound; the picture is copied.

### Mute some parts

![The steps of muting a part](images/mac/audio_en.png)

1. Set the start and the end of the part to mute (`I`, `O`).
2. Click **Add**.
3. Check the list; the part shows on the waveform too.
4. Or tick **Mute All** to remove all sound, or **Smart Mute** to let the app find the speech.
5. Click **Run export**.

### Smart Mute

![The options of Smart Mute](images/mac/smart-mute_en.png)

1. Tick **Smart Mute**.
2. **Threshold**: low catches more sounds, high catches only clear speech.
3. **Min Duration**: sounds shorter than this are left alone.
4. **Padding**: mutes a little more before and after the speech.
5. **Speech only** leaves laughter and screams. **Include whispers** also mutes very quiet speech, with less precise edges.
6. **Beep** fills the muted parts; you can choose your own beep file, smaller than 1 MB.
7. Click **Run export**.

### Volume, loudness, noise reduction

![Volume, loudness, audio fix and noise reduction](images/mac/audio-tools_en.png)

1. **Volume (dB)**: makes the sound louder by 0.001 to 30 dB, with a limiter against distortion.
2. **Loudness**: brings the sound to the standard level for online video (-14), podcasts (-16) or broadcast (-23).
3. **Audio Fix**: adds a silent track so Telegram does not turn the video into a GIF, or replaces the sound with another file.
4. **Noise reduction**: takes out a steady noise such as a fan, an air conditioner or hiss. Start with **Medium**.
5. The blue button runs the tool you opened or edited last. Read its name before you click.

Noise reduction measures the noise in the quiet moments, so it works best on speech. A video with music from start to end may sound dull: listen to the result before deleting the original.

## 5. Crop

![The steps of cropping](images/mac/crop_en.png)

1. Choose a ratio: **9:16** for TikTok / Reels, **1:1**, **4:5**, **16:9**, or **Free**.
2. Drag inside the box to move it, drag the yellow handles to resize it, or drag outside to draw a new one.
3. You can type exact numbers. The buttons **Left**, **Center**, **Right**... place the box quickly.
4. **Follow face**: go to a moment where the face is clear, put the box near it and click; the app searches the whole video, then the box follows that face. **Find black bars** fits the box to the picture inside the black bars.
5. Check the **Result** and click **Crop**.

### See the cropped picture on the other pages

Set the crop box and that is all, no export needed: Watermark & AI, Subtitle and Keyframes show the cropped picture at once, so you can place a text where it belongs.

![The Subtitle page with the cropped picture](images/mac/crop-elsewhere_en.png)

To see the whole picture again: open the **View** menu at the top of the screen and untick **Show the cropped picture on the other pages**.

The export button of a page still does only the work of that page and does not crop. To have the crop and the texts in one file, use [Render](#9-put-all-edits-into-one-file-render).

## 6. Resize, rotate, speed, colour

![The six tools of the Resize & Rotate page](images/mac/resize_en.png)

1. **Rotate & Flip**: 90 / 180 / 270 degrees or a flip; click **Preview** before applying.
2. **Resize Video**: type the width and height; **Keep Ratio** keeps the picture from being distorted.
3. **Speed up & Slow down video**, see below.
4. **Cut multiple segments**: keeps the first seconds of every period and joins them, for example 2 seconds of every 10. The time bar dims what is dropped.
5. **Stabilize video**: not available on a Mac yet, its button is off. The Windows and Linux versions have it.
6. **Colour & fade**, see below.
7. The blue button runs the open tool.

### Speed

![The steps of changing the speed](images/mac/speed_en.png)

1. Choose **Speed up** or **Slow down**.
2. Drag the video speed.
3. **Speed audio too**: untick it to get a slider for the sound alone.
4. **FPS**: leave it on **Auto**, or choose **Manual** and type it.
5. Click **Apply speed**.

### Colour and fade

![The steps of changing the colours](images/mac/colour_en.png)

1. Pause on the scene you want to judge and drag **Brightness**, **Contrast**, **Saturation** and **Warmth** (right is warmer, left is cooler).
2. **Fade in** and **Fade out**: 0.5 to 3 seconds, for picture and sound.
3. The small picture shows the result at the moment you paused. It does not show the fades.
4. Click **Apply colours**. **Reset** puts everything back to zero.

## 7. Subtitle

![The steps of making subtitle lines](images/mac/subtitle_en.png)

1. Choose the source: **Type text**, **Load file** (.srt, .vtt), or **Auto caption** from the speech. With a video open you can also drop a subtitle file on the window.
2. **Add** a line at the playing position.
3. Click a line to see it on the video, double-click a cell to edit it, drag a row to reorder it.
4. **Edit line**: change the times and the text; **Now** takes the playing position.

![The style of the subtitles](images/mac/subtitle-style_en.png)

1. Open **Style** for the font, size, colour, outline and background. **Apply this style to all lines** copies it to the whole list. **Word by word** colours the word being spoken (needs lines from Auto caption).
2. Drag the text on the video to place it.
3. Click **Burn subtitles**.

**Auto caption** understands Vietnamese only. The first time, the app downloads a speech model of about 740 MB; after that it works offline. Read the text through before exporting. The steps with pictures are in the [v1 guide](DOCUMENTATION.md#auto-caption-subtitles-from-speech); they are the same here.

## 8. Keyframes

Moves and resizes text, pictures or a pixelated area over time.

![First: add a layer](images/mac/keyframes-1_en.png)

1. Go to where the layer should appear and click **Text**, **Add image** or **Pixelate**.
2. The layer is in the list; ▲ ▼ change which one is on top.
3. Edit the text, colour and outline in **Layer Properties**.
4. Drag the layer to where it starts.

![Then: add a second keyframe](images/mac/keyframes-2_en.png)

1. Go to another moment.
2. Drag the layer to a new place or resize it. The app adds a keyframe and moves the layer between the two.
3. **Prev key** and **Next key** jump between the keyframes; the button in the middle adds or removes one where you are.
4. The movement: **Linear** (even), **Discrete** (jumps) or **Smooth**.
5. Click **Apply**.

For a pixelated area, **Follow face** makes the keyframes for you, from the playing position to the end of the area.

## 9. Put all edits into one file (Render)

Edit on as many pages as you like without exporting in between, then export once. The picture is encoded only once, so it stays sharper than after several exports in a row.

Open the **Project** menu at the top of the screen and choose **Render...**, or press `Cmd+Enter`.

![The Render window](images/mac/render_en.png)

1. **Output file**: its name and folder.
2. **Format**: presets for TikTok / Reels, YouTube and Zalo / Telegram, or **Custom**.
3. **Edits to put in the file, in this order**: what you edited is ticked already; untick to leave it out. A grey row was not edited. The speed is ticked by itself only after you changed it.
4. **Full video**, or **Only the segments of the Cut page**, joined into one file.
5. **Result**: the size and length of the file. A warning, if there is one, shows right below.
6. Click **Render to file**.

The order is always: rotate, resize, crop, AI blur and watermark, keyframes, subtitles, audio, cut, speed, colour. The crop box stays the area you see on the Crop page; when you also resize, it is scaled along. When there are only segments to cut, nothing is encoded again.

Render does **not** include these tools, run them with the button of their page: Loudness, Noise reduction, Audio Fix, Cut multiple segments and the quick watermark.

![More options of Render](images/mac/render-more_en.png)

1. **Quality**, **Codec** and **Resolution**, as in the [export settings](#10-export-settings-of-the-pages).
2. Tick **More options** to see these rows. Untick **Render the sound** for a file without sound; **Keep the metadata** keeps the information of the original.
3. **Play after render**, **Open the folder after render**.
4. The FFmpeg parameters, for information.

![The job queue of Render](images/mac/render-queue_en.png)

1. **The job queue** shows the state, progress and time. Jobs run one after the other; meanwhile you can go on editing or add more jobs.
2. **Abort job** stops the chosen job and removes the unfinished file.
3. **Play** or **Open folder** for a finished file.
4. **Clean up** takes the finished jobs off the list. The files stay.

Render does not replace the open video and does not ask to delete the original.

## 10. Export settings of the pages

![Export settings dialog](images/mac/export-settings_en.png)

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

## 11. Keyboard shortcuts

| Key | Action |
| --- | --- |
| `Space` | Play / pause, on every page |
| `]` / `[` | Play faster / slower by 0.1 (0.2x to 10x) |
| `I` / `O` | Set the start / end of a segment (Cut, Audio) |
| `Cmd+Z` / `Cmd+Shift+Z` | Undo / redo |
| `Cmd+Enter` | Open Render |
| `Cmd+W` | Close the video and stop its jobs |
| `←` / `→` | Seek 5 seconds, every page |
| `↑` / `↓` | Volume up / down, every page |
| Wheel / `Shift` + wheel on the waveform | Zoom / scroll (Cut, Audio) |

In a text field these keys type normally.

## 12. Output files and the project file

The results are saved next to the original video.

| Tool | File name |
| --- | --- |
| Render | `<name>_Render_<time>` |
| Joined segments / with Smart Cut | `<name>_Merged_<time>` / `<name>_SmartCut_<time>` |
| Videos merged in a frame | `<name>_Merged_<time>` |
| Watermark & AI, quick watermark | `<name>_Watermark_<time>` |
| Mute / Noise reduction | `<name>_SmartMute_<time>` / `<name>_denoised` |
| Volume / Loudness | `<name>_vol` / `<name>_loud` |
| Crop / Resize / Rotate | `<name>_Crop_<time>` / `_Resize_<time>` / `_Rotate_<time>` |
| Speed up / Slow down | `<name>_speed1_5x` / `<name>_slow0_5x` |
| Colour & fade | `<name>_color` |
| Subtitle / Keyframes | `<name>_sub` / `<name>_kf` |

`<time>` is month_day_year_hour_minute_second, for example `film_Crop_12_22_26_14_05_09.mp4`, so a new export never replaces an earlier one. The other tools add a number to the name.

**The project file** `<video name>.json` stands next to the video. It is saved by itself and comes back when you open the video again. It keeps the segments, texts and pictures, AI filters, subtitles, keyframes, the crop box (also one that follows a face), rotate, resize, speed, colours and the audio options. To move a project to another computer, copy both the video and this file.

## 13. Troubleshooting

- Open the **Log console** and read the last line. **Copy** puts the log on the clipboard for a report.
- **Render says there is nothing to render**: no edit is ticked and the format is still the original one.
- **Render says some texts lie outside the crop box**: they will not be seen in the file. Drag them inside the box.
- **NVENC not available** in the status bar: normal on a Mac. The app exports with the CPU.
- **Noise reduction says there is no noise**: the quiet moments are already silent.
- The app freezes or closes: send `diagnostics.log` from the folder `~/Library/Caches/minilossless/`. In Finder press `Cmd+Shift+G` and paste this path.
