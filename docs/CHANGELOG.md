<!-- Author: Banh Vinh (@apacheservices68) -->
# Changelog

All notable changes to Mini LosslessCut. Each version matches a `v*` tag, which GitHub Actions builds for Windows and Linux, and from 1.0.51 for macOS.
Tiếng Việt: các thay đổi giống nhau, xem tên tính năng trong từng mục.

## [Unreleased]

## [1.0.53] - 2026-12-28

### Fixed
- A closed video no longer leaves its last picture on the other pages that had shown it

## [1.0.52] - 2026-12-28

### Fixed
- Watermark & AI: a text can be turned to exactly 90°. The slider goes from -180° to 180° and stops at 0, 45, 90..., and the angle can be typed beside it
- macOS: the names of the two tabs of **Project > Render** can be read; they stood on a light grey bar

## [1.0.51] - 2026-12-28

### Added
- The app has its own icon: a play button cut in two. It shows on the windows, the taskbar and the Windows .exe. On Linux, `install-shortcut.sh` in the package adds the app and the icon to the applications menu
- A package for macOS 15 and later on Apple Silicon. It passes the automatic checks but nobody has tried it on a real Mac yet. Stabilize video is switched off in it, because its FFmpeg cannot do that; see docs/MACOS.md

### Changed
- The app always opens the v2 interface; the classic one (v1) is switched off. Its projects still open
- Closing the app or the video, or opening another one, while something is being processed asks first
- Cutting without Smart Cut runs in the background, so the window stays usable
- Face blur: the export takes about 12 % less time with an NVIDIA card, because frames are read, searched and drawn at the same time. The soft edge is calculated in whole numbers (at most one level of 255 apart, in very few places)

### Fixed
- A failed or cancelled export no longer leaves a broken file, and temporary files are always removed
- Projects: an error or a power cut while saving keeps the old file, the picture over faces is remembered, a `.json` of another app is never overwritten, and `clip.mp4` and `clip.mov` in one folder no longer share a project
- The sound keeps the bitrate of the source; crop, rotate and resize keep the picture quality of MKV and WebM files
- Old Vietnamese and Western subtitle files that are not UTF-8 are read with the right letters
- The crop that follows a face is on time in `.ts` files
- Rare crashes of the whole app (segmentation faults), most of them while a blur was being exported
- Face blur: a missing face model is an error now, it used to export the video with no face blurred; a picture over the faces that cannot be read is replaced by the blur
- Errors that change the result are shown in the log, which opens by itself; they used to be hidden
- Crop, rotate and resize go on with the CPU when the graphics card fails
- A video whose frame rate FFmpeg does not know (`0/0`) no longer stops crop, resize and Smart Cut
- Videos joined while the question about closing was open are opened when the answer is No

### Documentation
- The READMEs and the guides of both interfaces, in English and Vietnamese, are rewritten step by step with numbered screenshots; the v2 guide now covers Project > Render, and its pictures, which were missing on GitHub, are there. `scripts/doc_screenshots.py` makes all pictures again from a drawn sample video

## [1.0.50] - 2026-12-26

### Added
- v2: **Project > Render** (Ctrl+Enter) puts the edits of all pages into one file: rotate, resize, crop, AI blur, watermark, keyframes, subtitles, audio, cut, speed and colour. The picture is encoded once, with no file in between, and the parts nobody edited stay sharper than after several exports. A list shows what was edited and each edit can be left out; there are formats (TikTok / Reels, YouTube, Zalo / Telegram), quality, resolution, the full video or only the segments, and a job queue. When only segments are cut, nothing is encoded. The export buttons of the pages work as before
- v2, Watermark & AI: with Face blur on, a sample region on the video shows the chosen shape, style and strength at once; drag it over a face. It is only a preview, the export finds the faces by itself
- v2: the project file next to the video also keeps the crop box (with the followed face), rotate, resize, speed, colour and fades, and the options of the Cut and Audio pages. They come back when the video is opened again; the classic interface leaves them in the file
- v2: after the Crop page was used, Watermark & AI, Keyframes and Subtitle show the cropped picture at once, no file is made. A box that follows a face moves there too. The menu View can switch it off. A subtitle is placed inside the crop box, where Project > Render burns it. The export button of a page still exports only that page

### Fixed
- v2: dragging a text over a paused video no longer leaves small dashes behind it
- Watermark & AI (both interfaces): the exported video keeps the colours of the source. The colours of most HD videos (BT.709) used to shift a little, and the colour information of the file was lost. The blur itself is unchanged
- Downloading the AI models tries again after a network error, and a download cut in the middle is no longer taken for a complete model

## [1.0.49] - 2026-12-26

### Added
- v2, Merge videos: a **Frame** choice in the file list. **Frame of the widest video, blurred sides** keeps the widest video as it is and widens the narrower ones to the same frame with a blurred copy of the picture. **Square frame, blurred sides** puts vertical and horizontal videos into one square and fills the space the same way; black bars can now be chosen there too, also for videos of one direction with different shapes

## [1.0.48] - 2026-12-23

### Added
- v2, Cut: type a number and click **Split** to divide the whole video into that many equal parts; they fill the segment list, ready to export. The cuts go to the nearest keyframe, so the parts do not repeat pictures; with Smart Cut the parts are exactly equal

## [1.0.47] - 2026-12-23

### Added
- v2, Merge videos: vertical and horizontal videos together are no longer joined into a broken file. The app says which file is which, and offers **Add black bars and join**, which fits every video into the frame of the first one

### Changed
- Face blur, Watermark AI and everything else that looks for faces: finding the faces takes about a third less time, with the same result. The three face models now run on `onnxruntime` and ship with the app (5.5 MB); when they cannot be loaded the app goes back to MediaPipe and OpenCV

### Fixed
- Face blur, background blur and Watermark & AI: the picture stays with the sound when the video has an uneven frame rate (phones), a rate such as 59.96, or a picture that starts after the sound. The rate is still rounded (59.96 becomes 60), now by repeating a frame instead of playing faster
- v2, Cut: joined segments go to `<name>_Merged_<time>` (`<name>_SmartCut_<time>` with Smart Cut), so a new export no longer replaces the earlier one
- Merge videos: videos that count time in different units (another phone or app, 29.96 and 29.95 fps) no longer play too slow or too fast after the join. Nothing is re-encoded
- Merge videos: the compatibility check now sees a vertical phone video next to a horizontal one, and videos turned in different ways; both used to pass as compatible

## [1.0.46] - 2026-12-22

### Added
- A new interface, v2: dark, one shared player for all pages, one main button always at the same place. The app asks at start-up which interface to use, and the Help menu switches between them. The classic interface stays as it was. Guide: `docs/DOCUMENTATION_V2.md`
- v2: undo and redo on every page (`Ctrl+Z`, `Ctrl+Shift+Z`), `Space` to play or pause, `[` and `]` for the playing speed, `I` and `O` for the start and end of a segment, the waveform on the timeline, Fit / 1:1
- v2: drop a video on the window, recent files, a notice about new versions (at most one question a day to GitHub; it can be switched off)
- v2, export settings: quality, H.264 or H.265, resolution and presets. The default exports as before
- v2, Crop: fixed ratios, quick alignment, live result, search for black bars, and a crop box that follows a face
- v2, Audio: noise reduction. v2, Resize & Rotate: basic colours and fades
- Keyframes (both interfaces): pixelate areas can turn and can follow a face, undo and redo

### Changed
- v2: Watermark, Smart Mute, Crop, Resize and Rotate write to `<name>_<tool>_<month>_<day>_<year>_<hour>_<minute>_<second>`, so a new export no longer replaces the earlier one
- Face blur turns with the tilt of the head and covers the visible ear. It uses a new model, `face_landmarker.task`, downloaded like the other models

## [1.0.45] - 2026-12-15

### Fixed
- Cutting a .webm file (AV1/VP9/VP8 + Opus) failed in Smart cut ("Could not write header") and Exact cut wrote H.264/AAC into webm. For .webm outputs the re-encoded part now keeps the source codec, the source bitrate and Opus audio. Other formats (MOV, MP4, MKV) use the same commands as before.

## [1.0.44] - 2026-12-14

### Added
- Remove Silence (Basic tab, under Merge): finds the parts with speech and fills the segment list; choose how long a silence must be to be cut and how much to keep around the speech.
- Loudness normalisation (Audio tab, in the Volume block): brings the audio to -14 LUFS (online video), -16 (podcast / speech) or -23 (broadcast) with two measured passes; the video stream is copied.
- Stabilize video (Resize & Rotate tab): vidstab in two passes, three strengths and a zoom to hide the borders; keeps the picture size and the source video bitrate, copies the audio.
- After a cut, merge or these tools, the written file is checked (video stream, audio, length) and a warning appears in the log if something is wrong; FFmpeg's "early end of file" on a cut-off source is reported too.

### Changed
- FFmpeg and ffprobe calls no longer inherit the app's stdin (a windowed Windows build could hang on it).
- The window opens taller (970 px, or what the screen allows) so the log console keeps at least 150 px in the tabs with the new blocks.

### Fixed
- Face blur: boxes on the chest or on face-like patterns (e.g. a flower print) and the flicker they caused. Weak detections now count only when they continue a face that was already tracked for a few frames; a box no longer confirms itself.

## [1.0.43] - 2026-12-14

### Changed
- Face blur (Advance tab and autocli) finds many more faces: profile, bowed and distant faces. A second detector, YuNet (about 0.2 MB, downloaded like the other models), runs next to BlazeFace; frames keep their aspect ratio instead of being squeezed to 320x320
- Face blur box is narrower and symmetric (1.35x the detected width instead of 1.7x shifted to one side)
- Detection is slower: about 25 ms per frame more, so a 1080p export takes longer

### Fixed
- Face blur flickered and hit hips, chest and bedsheet patterns: weak detections now need confirmation, tiny low-score boxes are dropped, and a single-frame hit is no longer held
- Face blur lost the face when the head bowed or was cut by the frame edge: the box now follows the image motion for up to 0.75 s

## [1.0.42] - 2026-12-13

### Added
- Audio tab, Smart Mute: "Speech only" skips laughter, screams and moans (YAMNet tells them apart from speech); "Include whispers" also mutes quiet speech the voice detector misses. Both are off by default. The new model `yamnet.tflite` is downloaded like the other models

### Changed
- Audio tab: the three Smart Mute options share one row (long text is shortened, the tooltip shows it in full), and each run button sits inside its own block
- Smart Mute defaults: threshold 0.2, padding 0.2 s (min duration 0.25 s)

### Fixed
- Smart Mute detected almost no speech: the voice detector was called without the context the model needs, the default threshold was 0.005, and the audio kept was the speech while the rest was muted. It now mutes (or beeps over) the detected speech

## [1.0.41] - 2026-12-13

### Added
- Resize & Rotate tab: "Cut multiple segments" keeps the first N seconds of every M seconds of the video and joins the pieces. The timeline previews the kept parts and dims the removed ones; the form validates the values (the kept length must be smaller than the cycle). The video bitrate follows the source, the audio is re-encoded to AAC

### Fixed
- Cut multiple segments on the GPU: the first DTS was about -50 s, so the app's player froze mid-video while mpv played it fine. NVENC now encodes without B-frames (see `docs/KNOWN-ISSUES.md`)

## [1.0.40] - 2026-12-10

### Fixed
- Windows: opening several tabs could black out the screen for a few seconds and crash the app (`Qt6Gui.dll`). The players now decode video on the CPU; exports still use the GPU
- The builds ship the Qt version the app is developed with (6.11) instead of the newest one

## [1.0.39] - 2026-12-10

### Changed
- Burning subtitles keeps the source video bitrate and copies the audio, so the file stays about the size of the original instead of several times larger

### Fixed
- AV1 videos (common from Facebook and YouTube) showed a black picture on computers whose GPU cannot decode AV1. The app now makes an H.264 copy for playback, behind a progress dialog; cutting and exporting still use the original file

## [1.0.38] - 2026-12-10

### Fixed
- Subtitle: dragging a table row moved only the text, so other lines appeared to get new times and lost their word highlight. A dragged row now moves the whole line, and editing a time never moves the row
- Subtitle: ➕ now adds the line above the selected row, starting at the playhead, instead of jumping to the next free gap
- Subtitle: moving a whole line to a later time moves its word times with it

## [1.0.37] - 2026-12-10

### Added
- Auto caption downloads its speech model by itself the first time it is used: a progress dialog, resume after a stop, a checksum for every file, and a confirmation before closing. No Python or commands needed any more

### Documentation
- Full Auto caption guide with screenshots

## [1.0.36] - 2026-12-10

### Fixed
- Windows release build failed at the FFmpeg download (exit 127): the runner image no longer ships `unzip`, so the zip is now unpacked with the built-in `tar.exe`. v1.0.35 was released for Linux only, so this is the first Windows build with Auto caption
- The smoke test of the packaged app now runs Auto caption (speech libraries and a real recognition with a small model), on Windows and Linux

### Documentation
- Auto caption: how to create the speech model on Windows and macOS, and the Vietnamese docs name the controls as the app shows them

## [1.0.35] - 2026-12-09

### Added
- **Subtitle: Auto caption** (radio next to Type text / Load file): *Generate captions* listens to the video and fills the table with the recognized speech, with the time of every word. Uses `faster-whisper` with the PhoWhisper medium model (Vietnamese, int8, about 770 MB), on the GPU when it works and the CPU otherwise (about real time on a 12-thread CPU). The model is not bundled: for now create it once with `scripts/convert_phowhisper.sh` (it lands in the per-user cache folder `models/phowhisper-medium-int8`)
- Auto caption: an optional *Hint words* box (names, places, rare words) so the model spells them right; lines made of impossible speech (more than 8 words a second, or segments the model itself doubts) are dropped, which removes words invented from noise at the end of a video; word times are trimmed to the real sound so a word does not start in the silence before it
- Subtitle: **Word by word** highlight with its own color (like karaoke): the word being spoken is colored while the rest of the line stays; for lines that have word times, and it follows a typo fix (the times are kept)
- Subtitle: **background box** behind the text (color + opacity slider, 0 = off; choosing a color turns an Off opacity to 70%), in the preview and in the burned video
- Subtitle: **a style for each line** (font, size, colors, outline, background, position). The style block edits the selected line, a new line starts with the style on screen, *Apply this style to all lines* copies the look (positions are kept), and several lines shown at the same time are previewed and dragged on their own. Word by word and its color are the exception: they apply to every line. Older projects load with their one style given to every line

### Changed
- Subtitle layout: the burn button sits next to the line count, and the text of a line is a single-line input with the update button beside it
- Subtitle text now wraps inside the frame (5% margin on each side) in the burned video and in the preview, instead of running out of a portrait video
- New dependency: `faster-whisper` (with `ctranslate2`); the release build collects both

### Known issues
- Auto caption needs the speech model (see above); a download button is not done yet
- Reported on Windows, not reproduced yet: after minimizing the app it may not come back. If it happens, send `diagnostics.log` from `%LOCALAPPDATA%\minilossless`

## [1.0.34] - 2026-12-07

### Fixed
- After Ctrl+W (close video) a tab that was playing, such as Manual Keyframes Watermark, kept showing the old total time and a stale visible range until you pressed Ctrl+W again. A cleared player now reports 0 / stopped at once, so a late update from the old video can no longer redraw the label (`SafeMediaPlayer`)

## [1.0.33] - 2026-12-07

### Changed
- The video is loaded into a tab's player only when that tab is open. Other tabs get it the first time you open them (or when they still hold an older video), with a spinner until the player has the full data (shown for a whole number of seconds, one at least, so it can always be seen); a tab that already has the current video is left alone. With only the Basic tab open the app uses about 95 threads and 450 MB instead of 220 threads and 1.25 GB

## [1.0.32] - 2026-12-07

### Added
- User documentation with screenshots: `DOCUMENTATION.md` and `DOCUMENTATION_Vi.md`; the readmes link to it and the keyframe how-to now covers pixelate and the interpolation select

### Added
- **Subtitle** tab: type lines with start and end times, or load an `.srt` / `.vtt` file; one style for all lines (font, size, colors, outline); drag the text on the preview to place it; burned into a new `_sub` video (GPU when available)
- Subtitle lines and style are saved in the project JSON and restored with the video
- **Manual Keyframes Watermark** tab: text and picture layers with keyframes like Kdenlive (move, resize, rotate, skew, fade; linear in between), a keyframe bar per layer, a visible range, free transform reused from the Watermark tab, export frame by frame into a `_kf` video (GPU when available), layers saved in the project JSON; ✂️ deletes a layer from the playhead on, 🗑️ removes it entirely; the bar keeps the selected layer's keyframes; the select next to the keyframe buttons sets Linear / Discrete / Smooth for the layer, and the export button sits on that row; ▦ adds a pixelate area (red frame you drag and resize, size shown inside; block size X / Y and interpolation chosen once when added), made by an FFmpeg filter in the export

### Fixed
- Subtitle burn failed on Windows ("Unable to parse option value"): the drive-letter colon of the temp file and font paths was not escaped for the filter graph; the paths are now quoted. (v1.0.31 was tagged but its build failed on this and was never released)
- Lossless cut: a segment with no keyframe inside it (long GOP, e.g. screen recordings) came out with no video at all. The seek and stop are now input options, so the cut starts from the keyframe before the start (it can be a little longer than the selected range)
- Smart Cut / merge: the cut parts had AAC audio with negative timestamps, which the merge squeezed into 1-sample packets; the player stalled about 1 s at each join (mpv did not). Parts now start at zero. Files made by older versions keep the stall: cut or merge them again from the original
- The app could freeze for good ("not responding") right after an export when the original file was kept, or on Ctrl+W: Qt's audio thread waited for Python's GIL while holding a Qt lock the UI thread needed. The players now queue play / pause / stop / setSource / setPosition (`SafeMediaPlayer`)
- Subtitle burn on NVENC with a fractional fps (e.g. 24000/1001) no longer leaves a negative first DTS, which made players stop a few seconds in

## [1.0.29] - 2026-12-06

### Added
- Audio tab: **Volume** block with a slider and a dB box that follow each other, range 0.001 to 30 dB (boost only), and its own process button
- Result is loaded back and you are asked whether to delete the original, like the other tools

## [1.0.28] - 2026-12-06

### Changed
- Crop tab: rulers use round steps, labels are aligned, the video size is shown at the end and the crop range is highlighted

## [1.0.27] - 2026-12-06

### Added
- Rotate & Resize tab: **Speed up / Slow down** block with optional separate audio speed and fps (GPU when available)
- Audio tab: **Audio Fix** block, to add a silent track or replace the audio so Telegram does not turn a silent video into a GIF
- `diagnostics.log` records the stacks of all threads when the app freezes or crashes

### Fixed
- GPU speed change no longer shifts DTS with fractional fps (the video played without sound in the app)
- Speed change keeps an exact fps and a sane timescale; sliders move in steps of 0.05

## [1.0.26] - 2026-12-06

### Added
- Image watermarks with free transform (move, resize, rotate, stretch, skew, perspective) in the Advance Watermark tab
- Text color and border width/color for text overlays
- Merge dialog with ordering, compatibility check and keep/delete originals

### Fixed
- Image watermarks are saved and restored in the project file
- A new image starts at full opacity instead of taking the text opacity
- Partial output that Windows still holds is retried before removal

## [1.0.25] - 2026-12-06

### Fixed
- Low-opacity text no longer shows its outline through the fill
- Background blur default is 101 after reset; old projects keep a valid blur type and style
- Size, rotation and opacity sliders act on the text just added

## [1.0.24] - 2026-12-05

### Fixed
- On Linux and macOS the language restart reuses the same process, so the terminal gets its prompt back

## [1.0.23] - 2026-12-05

### Added
- English and Vietnamese interface (gettext), language chosen on first launch and switchable with the 🌐 button
- Every tab, dialog and worker is translated

## [1.0.22] - 2026-12-05

### Added
- After processing, the result replaces the current video in every tab and you are asked whether to delete the original (moved to the system trash)
- Remembered answer, and **Clear Cache** to forget it
- Separate cuts keep the current video

### Fixed
- Running jobs stop cleanly when you quit or close the video, and cannot be started twice
- A cancelled audio export no longer reports success

## [1.0.21] - 2026-12-05

### Added
- LosslessCut-style segment timeline in Basic Cut and Audio tabs: keyframe markers, zoom with the mouse wheel, draggable segment edges, preview of the range being marked
- Up / Down volume keys in every player

### Fixed
- Windows build, lossless cut from zero, AI models failing to load from unicode paths
- Linux build without a system FFmpeg
- Player first frames and video size on load

## [1.0.0] to [1.0.20] - 2026-09-05 to 2026-09-07

- First releases: lossless cut and merge, watermark, face and background blur, audio mute and Smart Mute, crop, resize and rotate
- Most of these tags were build and CI fixes for Windows, Linux and macOS packaging
