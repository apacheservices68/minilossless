# Giao diện v2 (Editor kiểu DaVinci Resolve)

> Nhánh: `feature/ui-v2`. Mã nguồn: `app/ui_v2/`. UI cũ (v1) giữ nguyên, không sửa.

## Mục tiêu và quyết định đã chốt
- Giữ nguyên UI v1. Khi mở app hiện hộp thoại hỏi dùng thử v2; đồng ý thì mở v2.
- **Không** có ô "nhớ lựa chọn" và **không** có công tắc trong cài đặt. User đổi qua lại bằng menu
  `Help > Switch to classic UI (v1)` (v2) và một mục tương ứng ở v1 sau này. Đổi bản thì khởi động lại app
  (`app/core/restart.py`) cho sạch.
- Chỉ viết UI mới và player dùng chung. Tái sử dụng nguyên `app/services/`, các worker, `app/core/`, helper.
  Không nhân đôi logic xử lý, không đổi lệnh FFmpeg.
- Một `QMediaPlayer` dùng chung cho mọi trang (v1: mỗi tab một player, xem `LazyPlayers`).
  Mỗi trang gắn overlay riêng lên viewer và tháo ra khi rời trang; timeline là panel thay được theo trang.
- Làm từng trang, bắt đầu bằng **Cut**. Trang chưa làm lại tạm hiển thị tab v1 bên trong khung v2.

## Khung giao diện (tham chiếu DaVinci Resolve)
- Nền tối, màu nhấn xanh `#2f81f7`, font Inter, timecode JetBrains Mono (nếu thiếu font thì dùng font hệ thống).
- **Menu bar** trên cùng (góc trái):
  - File: Open video, Open recent, Close video (`Ctrl+W`), Export segments, Exit.
  - Edit: **đổi theo trang đang mở** (xem bảng dưới). Lệnh không dùng được ở trang hiện tại thì làm xám.
  - View: chuyển 7 trang, bật/tắt Log console, Fit / 1:1.
  - Tools: Watermark, Merge, Remove silence, Capture frame, Clear cache.
  - Language: danh sách ngôn ngữ như v1.
  - Help: Keyboard shortcuts, Tell me about new versions, Switch to classic UI (v1).
- **Thanh trang** ở đáy: Cut, Watermark & AI, Audio, Subtitle, Keyframes.
- Giữa: viewer dùng chung (+ thanh transport). Dưới viewer: timeline của trang. Trái/phải: panel của trang.
- Thanh trạng thái cuối: dòng log mới nhất, trạng thái (Idle / Processing), NVENC, FFmpeg.
- Log console là ngăn kéo ở đáy cột phải, đóng sẵn, có Copy / Clear.
- Mỗi trang có **một nút chính màu xanh** (`ActionBar`) ở cùng một chỗ: đáy cột phải, ngay trên Log, ngoài vùng cuộn. Không tô xanh nút khác.

Mọi trang có Undo / Redo ở đầu menu Edit.

| Trang | Menu Edit chứa |
|---|---|
| Cut, Audio | Add / Update / Delete segment, Set start `I`, Set end `O` |
| Watermark & AI | Add text, Add image, Delete overlay |
| Keyframes | Add layer, previous / next keyframe, Delete layer |
| Crop, Resize, Subtitle | Reset crop, Reset position... |

## Phím tắt thật của v1 (không thêm phím mới khi chưa hỏi)
`[` Set start, `]` Set end (Cut và Audio), `Ctrl+W` / `Cmd+W` đóng video. `Space` Play/Pause: v1 chỉ ở Cut và Audio, **v2 ở mọi trang**
(user yêu cầu 2026-12-22): là phím riêng của player, không bấm nút hay checkbox đang focus; chỉ trong ô nhập chữ mới gõ ra dấu cách.
`Ctrl+Z` / `Cmd+Z` hoàn tác thay đổi layer ở tab Keyframes (user yêu cầu 2026-12-22; `app/services/undo_history.py`, ghi bước trong `KeyframeTab.request_save`), `Ctrl+Shift+Z` / `Cmd+Shift+Z` làm lại.
**v2 khác v1 (user yêu cầu 2026-12-22):** `]` / `[` tăng / giảm tốc độ phát 0.1 (0.2 đến 10) ở mọi trang; Set start / Set end là `I` / `O`. Trong ô nhập chữ các phím này vẫn là chữ.
Phím mũi tên / âm lượng do `KeyboardSeekController`, `KeyboardVolumeController` xử lý (`app/core/control.py`).

## Đối chiếu tính năng v1 (v2 phải có đủ)
- **Cut:** Source (mở/đóng video), Tracks (hộp thoại Track management + Keep audio), Capture frames (JPG/PNG + mẫu tên),
  Segments (bảng, Start/End, Add/Update/Delete), Export (Separate files / Merge & Separate, Smart Cut, xoá file rời sau khi ghép),
  Advanced tools **thu gọn mặc định, bấm mới mở**: Watermark (text, vị trí, ảnh), Merge, Remove silence. Player có Set start/end,
  Prev/Next segment, mute, volume, Help. Log console.
- **Watermark & AI:** text overlay (nội dung, cỡ chữ, góc xoay, màu, viền, độ trong suốt), ảnh, danh sách overlay,
  AI (CUDA, Face + % phần trên, hình dạng, kiểu blur, cường độ, BG + kernel), tiến trình, hướng dẫn kéo thả.
- **Audio:** segments; Smart Mute (ngưỡng, thời gian tối thiểu, padding, Speech only, Include whispers, Beep) **các input chỉ hiện
  khi bật Smart Mute** (xem ảnh thật khi làm); Mute All; Volume dB + LUFS; Audio Fix (Prevent GIF / Replace with audio).
- **Crop:** thước, khung crop, Position X/Y, Size W/H, Crop, Reset.
- **Resize & Rotate:** Rotate/Flip (combobox + preview), Resize (giữ tỉ lệ), Speed, Stabilize, Periodic cut
  (Stabilize và Periodic cut CÓ trong code v1, nằm ở tab này: `right_stabilize_block_widget`, `right_periodic_cut_block_widget`).
- **Subtitle:** nguồn (Type text / Load file / Auto caption), bảng dòng, Edit line, Style, Apply to all, Burn.
- **Keyframes:** Layers (text, ảnh, pixelate, cắt từ playhead, xoá, lên/xuống), keyframe, Interpolation (Linear/Discrete/Smooth),
  X/Y/W/H/Rotation/Opacity, Show from/to/Until end, Layer properties, Apply.

## Hộp thoại (nội dung phải đúng v1)
- Xoá file gốc (`delete_original_dialog.py`): 2 checkbox (xoá luôn file project .json; nhớ lựa chọn), nút Delete Original / Keep Original,
  Enter mặc định Keep.
- Track management (`tracks_dialog.py`), Merge (`merge_dialog.py`, 2 bước), tải model giọng nói (`model_download_dialog.py`),
  chuẩn bị preview AV1 (`preview_dialog.py`), Help đóng video, bảng cử chỉ watermark (`HelpPopover`).
- Mới ở v2: hộp thoại hỏi dùng thử v2.

## Kiến trúc
- `MainWindowV2(MainWindow)` ghi đè `init_ui` để đổi khung (menu bar, thanh trang, trạng thái); giữ nguyên toàn bộ logic của
  `MainWindow` (mở video, project .json, xoá file gốc, ngôn ngữ, đóng app). Các tab v1 vẫn được tạo để lưu/nạp project và
  `running_jobs()` hoạt động.
- Trang v2 kế thừa tab v1 (ví dụ `CutPageV2(BasicCutTab)`) và chỉ ghi đè `init_ui` để dựng bố cục mới trên **chính các widget và
  service cũ**; mọi `*_action` (export, watermark, merge, silence, snapshot...) dùng lại nguyên.
- Player dùng chung: `PlayerEngine` (một `QMediaPlayer` + audio output + `QVideoWidget`) tạo một lần trong `MainWindowV2.engine`.
  Mỗi trang v2 có `PlayerViewV2` riêng (thanh transport + hàng timeline, cùng thuộc tính như `VideoPlayerWidget` nên logic cũ chạy được).
  `QVideoWidget` là một widget duy nhất, chuyển vào trang đang mở bằng `view.claim()` (gọi khi đổi trang); vị trí, âm lượng, mute thuộc
  về engine nên đi theo. `page.load_player()` chỉ nạp video khi engine chưa giữ video đó (đổi trang không nạp lại, không hiện spinner).
- Trang v2 lớn nhỏ: tab v1 được thay bằng lớp v2 trong lúc `MainWindow.init_ui` chạy (`V2_PAGES` trong `main_window_v2.py`), rồi trả lại.
- Widget v1 dùng lại nguyên (ví dụ `MuteControlWidget`, `VolumeWidget`) được đặt trong `Panel`; `strip_group_titles` bỏ tiêu đề QGroupBox,
  `label_buttons(module...)` đổi `IconButton` (nút emoji) thành `LabelButton` (nút chữ) trong lúc tạo widget, không sửa file v1.
- Giao diện (QSS) ở `app/ui_v2/theme.py`; không dùng QSS này cho v1.
- Chuỗi mới bọc `_()` và dịch trong `assets/locales/vi/.../app.po` (`./scripts/i18n.sh`).
- Chạy được trên Linux, Windows, macOS và khi đóng gói PyInstaller (cần smoke test v2).

## Kế hoạch commit (mỗi mục một commit, test trước khi commit)
1. docs v2 + quy ước.
2. Theme QSS tối + test.
3. Khung `MainWindowV2` (menu bar, thanh trang bọc tab v1, thanh trạng thái).
4. Hộp thoại hỏi dùng thử v2 + chọn bản khi khởi động + đổi bản bằng restart.
5. `SharedPlayerWidget` + test.
6. Trang Cut: cột trái (Source, Tracks, Capture), viewer + transport, timeline segment, cột phải (Segments, Export), Advanced tools
   thu gọn, Log. Menu Edit theo trang. Smoke test v2.
7. Các trang còn lại (một trang một nhánh con hoặc một nhóm commit).

## Bản vẽ
Mockup nằm trong artifact "Mini LosslessCut v2 – UI draft" (8 màn hình, có hộp thoại). Bản vẽ Audio chưa khớp ảnh thật: Smart Mute có 3 hàng
slider + ô số, rồi Speech only / Include whispers / Beep.

## Quy ước làm việc
- Mỗi chức năng nhỏ một commit, test xong mới commit. Không commit `CLAUDE.md`, `.claude/`, video/frame mẫu của user.
- Khi ngữ cảnh gần 400k token: ghi handoff ra `docs/handoff-mmddYY-HHmmss.md`, thêm link ở mục dưới, rồi báo user mở phiên mới.

## Handoff
(Phiên sau đọc mục này trước. Cập nhật sau mỗi lần làm.)

**Cập nhật 2026-12-23 (chốt phiên).** Đã dọn model cũ; xoá phông và xuất gộp nhiều tab để sau: [handoff-122326-153636.md](handoff-122326-153636.md).

**Cập nhật 2026-12-23 (cuối phiên).** Đã phát hành v1.0.47 và v1.0.48, thêm chia đều video thành N đoạn, không còn việc dở: [handoff-122326-153242.md](handoff-122326-153242.md).

**Cập nhật 2026-12-23 (chiều).** Sửa nối video và lệch tiếng, thêm viền đen khi nối video đứng với ngang; v1.0.47 đã phát hành xong (sau khi ghi handoff). Sau đó thêm chia đều video thành N đoạn ở trang Cut, đã phát hành trong v1.0.48: [handoff-122326-143717.md](handoff-122326-143717.md).

**Cập nhật 2026-12-23.** Tìm mặt bằng ONNX trong app; autocli thêm cờ; thử model xoá phông mới nhưng chưa đạt, đã gỡ: [handoff-122326-134017.md](handoff-122326-134017.md).

**Cập nhật 2026-12-22.** Tóm tắt phiên, lỗi chưa sửa và việc còn lại: [handoff-122226-235221.md](handoff-122226-235221.md). Đã merge vào master và phát hành v1.0.46; làm tiếp trên `feature/ui-v2`. Cuối phiên làm autocli (chỉ có trên máy), app không đổi. Cả 7 trang đã làm xong; suite pass (879).

Đã làm và commit (đều có test trong `tests/test_ui_v2_*.py`):
- `theme.py`, `widgets.py` (`Panel`, `CollapsibleSection`, `strip_group_titles`), `label_button.py` (`LabelButton`, `label_buttons`, `wordify_labels`, `FIELD_WORDS`).
- `main_window_v2.py`: menu bar (Edit đổi theo trang), thanh trang, thanh trạng thái (FFmpeg / NVENC thăm dò nền, `start_hardware_probe`, do launcher gọi),
  `engine` (player dùng chung), `V2_PAGES`, `claim_player`, nút Copy / Clear dưới log, `enable_click_seek`.
- `page_commands.py`, `launcher.py` + `main.py` (hộp thoại hỏi dùng thử, `--ui v1|v2`), `shared_player.py` (`PlayerEngine`, `PlayerViewV2`, `use_widget`).
- 7 trang: Cut (`cut_page.py`), Watermark & AI (`watermark_page.py`), Audio (`audio_page.py`), Crop (`crop_page.py`, `ruler_v2.py`),
  Resize & Rotate (`resize_page.py`), Subtitle (`subtitle_page.py`), Keyframes (`keyframes_page.py`). `graphics_player.py`: `RotatePlayerView`, `LeftHolder`.
- `seek_slider.py`: click lên thanh thời gian / âm lượng thì nhảy tới điểm click (chỉ v2).
- Logic AI (ngoài UI v2): hình blur mặt nghiêng theo trục giữa hai mắt → giữa miệng (`app/ai/detectors.py` `roll_degrees`), xoay quanh tâm mặt
  (`app/ai/pipeline.py` `tilted_shape_mask`). Đã bỏ `TILT_GAIN`: đo trên video thật, tỉ lệ so với đường mắt là khoảng 1.37 khi mặt gần chính diện
  nhưng 0.69 khi mặt quay ngang, nên không có hệ số cố định nào đúng. Không đo được góc thì giữ góc trước đó của mặt.
  YuNet đọc góc thiếu khi mặt nghiêng nhiều (nghiêng 30° chỉ đọc khoảng một nửa), nên góc do `FaceMeter` đo bằng MediaPipe face landmarker
  (478 điểm, model `face_landmarker.task` 3,7 MB, tự tải như các model khác): sai số 0,2-2°, thêm khoảng 10-20 ms mỗi khung. Nó cũng nới hộp về phía tai đang lộ.
  Thiếu model thì quay về góc của YuNet.
- Vùng Pixelate (tab Keyframes, code dùng chung v1 và v2) xoay được: giá trị keyframe `angle`, kéo ngay ngoài góc khung (Shift: nấc 15°) hoặc ô Rotation;
  mask export xoay theo (`keyframe_renderer._turned_mask`). Project cũ không có `angle` thì là 0. 
- Nút "Bám theo mặt" (khối thuộc tính của vùng Pixelate, cả v1 và v2): `app/services/face_follow_service.py` + `face_follow_worker.py`. Dò mặt từ playhead đến
  cuối vùng, theo mặt gần vùng nhất, làm mượt hai chiều, rút gọn thành ít keyframe (Douglas-Peucker). Mặt ở chỗ khác phải thấy 5 khung liên tiếp mới đổi theo (chuyển cảnh).
- Smoke test `ui v2` kiểm cả 7 trang là trang v2. Build local (`./scripts/build.sh`) chạy được và `ui v2` OK trong binary;
  các mục khác FAIL vì build local không gom assets/model như CI (`--collect-all ...` trong `release.yml`), không liên quan v2.

Mẫu làm một trang: lớp kế thừa tab v1, ghi đè constructor/`init_ui`, `player_view` có `claim()`, `load_player` dùng `engine.load`, thêm vào `V2_PAGES`.
Trang có overlay hoặc xem thử xoay phải vẽ video vào `QGraphicsVideoItem` (`engine.player.setVideoOutput(item)` khi `claim`): `QVideoWidget` là cửa sổ native
nên trên máy thật nó đè lên overlay. Khối công cụ phụ thu gọn bằng `CollapsibleSection`.

Việc kế tiếp:
0. Hướng dẫn sử dụng v2 đã có: `docs/DOCUMENTATION_V2.md`, `DOCUMENTATION_V2_Vi.md`, ảnh ở `docs/images/v2/`. Đổi giao diện thì cập nhật cả hai.
   Chụp lại: `QT_QPA_PLATFORM=xcb` trên `Xvfb` (mỗi ngôn ngữ một màn hình riêng), `primaryScreen().grabWindow(0)`, video tự tạo.
1. CI Windows xanh trước khi bàn giao (cần user cho đẩy nhánh / tag; không tự đẩy).
2. Còn thiếu so với bản vẽ (chưa làm, cần user quyết định có làm không): icon thanh trang.
3. Hộp thoại v1 (xoá file gốc, Merge, ngôn ngữ, tải model) đã chụp thử dưới theme tối: đọc được, nhận theme của cửa sổ cha. Chưa chụp Track và Preview AV1.
4. User cần kiểm trên máy thật: overlay khung crop hiện trên video (Crop), xem thử xoay, overlay Subtitle/Watermark.

Đợt sửa khuyết điểm UI (2026-12-22, chỉ trong `app/ui_v2/`, không đụng v1 và logic):
- `ActionBar` (nút chính), `ToolSections` (Audio và Resize: mỗi công cụ tự mở/đóng riêng, nút chính theo công cụ vừa mở hoặc vừa chỉnh, có vạch xanh ở tiêu đề; nút vẫn là nút thật của block v1).
- `theme.py`: mũi tên combo/spin, dấu tick, trạng thái khoá; icon PNG ở `assets/icons/` (đóng gói theo `assets`, có bản `@2x`).
- `transport_bar.py`: hàng nút player tự xếp 2 dòng khi hẹp; cửa sổ thu được tới khoảng 1200 px (trước 1595).
- `SourceBarV2` (Source một hàng), `make_log_drawer`, `enable_space_key`, `pixelate_item_v2.py` (viền trắng, chỉ preview v2), `tighten` (bỏ lề thừa của block v1).

Đợt thêm tính năng (2026-12-22, chỉ v2):
- Tốc độ phát: `PlayerEngine.set_speed`, nút `SpeedButton` (`viewer_tools.py`, click để về 1x), phím ở `main_window_v2.enable_player_keys`.
- Sóng âm trên timeline của Cut và Audio: `app/services/waveform_service.py` (chạy nền), `waveform_timeline.py`.
- Fit / 1:1 ở mọi trang: `zoom.py`, `ZoomButton`, menu View. Ở 1:1 lăn chuột, Shift + lăn, hoặc kéo nút giữa để di chuyển hình.
- Crop: tỉ lệ 9:16 / 1:1 / 4:5 / 16:9 / Free, căn nhanh, tìm viền đen, khung kết quả trực tiếp. `crop_geometry.py` (tính toán thuần),
  `crop_overlay_v2.py` (kéo trong khung là di chuyển, 8 nút là đổi cỡ, kéo ngoài khung là vẽ mới), `crop_preview.py` (view thứ hai trên scene của player),
  `app/services/black_bars_service.py` (cropdetect ở 6 điểm, gộp hộp). Lệnh export crop giữ nguyên.
- Khối thu gọn và ngăn Log đóng mở mượt 0,25 giây: `Reveal` trong `widgets.py`. Test phải `wait_until` nội dung ẩn, vì nó chỉ ẩn khi trượt xong.
- Crop bám theo mặt: nút "Bám theo mặt" (`crop_follow.py`). `CropFaceSearchWorker` dò cả video một lần (không đo góc nghiêng, khoảng 1/4 thời lượng video),
  bám mặt gần khung nhất tại playhead, đi cả hai chiều. `crop_follow_service.Camera` tính đường đi: đứng yên khi mặt còn gần giữa, lướt mềm khi mặt đi xa, nhảy khi
  chuyển cảnh. Đổi cỡ khung hoặc kéo khung thì tính lại ngay, không dò lại. Xuất bằng `CropFollowWorker`: vị trí ghi vào file cho filter `sendcmd`, tên ra `_cropped` (không ghi đè).
- Hoàn tác / làm lại ở mọi trang (user yêu cầu 2026-12-22): `page_undo.py`. Mỗi trang khai báo `read` / `write` trạng thái; `PageUndo` đọc lại khi có tín hiệu và chuột đã nhả,
  khác thì ghi một bước. Trang Keyframes giữ undo riêng của v1. Mở / đóng video thì bắt đầu lại (`fresh_undo`). Không hoàn tác file đã xuất.
- Smart Mute của trang Audio xếp lại trong `mute_panel.py` (widget và logic v1 giữ nguyên).
- Tiện ích: kéo thả video vào bất cứ đâu trên cửa sổ (`window_drop.py`, bắt sự kiện ở cửa sổ native; file .srt/.vtt vào bảng phụ đề khi đang mở video),
  10 file gần đây (`app/core/recent_files.py`), báo bản mới (`update_service.py`, launcher gọi, tối đa 1 lần/ngày, tắt ở menu Help).
  Khi phát hành: sửa `APP_VERSION` trong `app/core/version.py` cùng lúc với `docs/CHANGELOG.md` (có test so hai chỗ).
- Tuỳ chọn xuất: nút "Cài đặt: ..." cạnh nút chính của 5 trang có nén lại hình (`export_settings.py`). `app/services/export_options.py` `adapt()` sửa phần mã hoá của lệnh
  mà công cụ đã dựng; mặc định "Như gốc" thì lệnh trả về nguyên vẹn, v1 không bao giờ đặt tuỳ chọn nên không đổi. Mỗi worker chụp tuỳ chọn lúc được tạo.
  Chất lượng là phần của bitrate gốc (Cao 150%, Vừa 70%, Nhẹ 40%; H.265 nhân 0,65). Công cụ mới có nén lại hình phải gọi `adapt()`.
- Lọc ồn (Audio, `denoise_service.py`): `afftdn` không tự biết mức ồn (đo: mặc định và `tn=1` gần như không giảm gì), nên app đo các đoạn lặng rồi đặt `nf`.
  Bộ lọc làm tiếng trễ 25 ms, đã bù. Đo được: giảm khoảng 8 / 15 / 24 dB theo 3 mức, giọng giữ nguyên độ lớn. Nhạc liên tục không có đoạn lặng thì log cảnh báo.
- Màu và fade (Resize & Rotate, `color_service.py`, `color_block.py`): `eq`, `colortemperature`, `fade`/`afade`; ảnh xem trước là một khung do FFmpeg làm với cùng bộ lọc.
  Khối này khoá / mở theo khối Stabilize (`share_lock`) vì v1 không biết nó.

### Xuất gộp nhiều tab (user chốt 2026-12-26, đang làm)

Mục tiêu: chỉnh ở nhiều tab rồi bấm xuất một lần, như các phần mềm dựng video lớn. Mở tab nào trước cũng được, app tự xếp thứ tự.

- **Thứ tự user chốt:** xoay → resize → crop → watermark / blur → phụ đề → audio → cắt → tốc độ → chỉnh sửa khác. Sau đó có thể quay lại sửa tab bất kỳ.
  Khi xuất, code được phép quy đổi để crop trước rồi mới resize cho nhẹ, miễn là hình ra giống như người dùng thấy.
- **Nút xuất (user chốt):** giữ nguyên nút xuất ở mọi tab, mỗi nút chỉ xuất phần của tab đó như hiện nay. Thêm lệnh **Export All** trên menu:
  gom chỉnh sửa của mọi tab vào một file. Người dùng có nhiều cách xuất, tự chọn.
- **Cách mở (user chốt, mẫu Kdenlive):** menu Project → Render mở một bảng tuỳ chọn: file đích, danh sách định dạng theo nhóm, chất lượng hình và tiếng,
  cả video hay chỉ đoạn đã chọn, ô "Tuỳ chọn khác" mở thêm cột (tốc độ mã hoá, đổi cỡ, có xuất tiếng hay không, phát sau khi xuất, giữ metadata), nút Render và Đóng.
  Thêm danh sách các tab đã chỉnh để bỏ tick phần không muốn. Dùng lại `export_settings.py` và `export_options.py`.
  Thiết kế và những gì học được từ mã nguồn Kdenlive: [RENDER-DESIGN.md](RENDER-DESIGN.md). Có hàng đợi job.
- **Xem trước không dùng file tạm** (nặng máy): code tính từ thông số. Crop xong, sang tab khác thì player chỉ hiện đúng vùng đã crop.
  - Blur mặt: chỉ vẽ vùng blur giả theo cỡ và kiểu đã chọn, như vùng pixelate của Keyframes. Không chạy blur thật khi xem trước.
  - Xoá phông: không làm hiệu ứng giả. Cách làm theo phần mềm lớn, chưa thiết kế.
- **Cấu hình:** giữ file `.json` cạnh video, gom mọi tab vào một file. Đo project lớn (2.000 dòng phụ đề, 200 đoạn, 5.000 điểm): 901 KB, đọc 5 ms, ghi 28 ms.
- Số đo cũ (20 giây 720p, NVENC, bitrate gốc): nén 1 lần PSNR 43,8 dB; 2 lần 42,8; 3 lần 42,1. Lợi ích chính là đỡ thời gian và thao tác.
- Lệnh mới đặt trong `app/services/`, không sửa lệnh cũ đang chạy ổn; thử nhiều tổ hợp tab, cả GPU và CPU.

Các bước, mỗi bước một commit:

1. **Xong:** lưu đủ các tab v2 vào `.json`, khoá `editor` (`app/ui_v2/project_state.py`). Chưa lưu: chọn track ở trang Cut.
2. Phép tính khung hình chung (xoay, resize, crop): đổi toạ độ giữa khung gốc và khung đã chỉnh, không có Qt, có test.
3. Player của các trang khác hiện khung hình đã chỉnh (`app/ui_v2/edited_frame.py`): chỉ đổi vùng nhìn thấy, vật thể giữ toạ độ của video gốc,
   nên sửa lại crop không làm lệch watermark và nút xuất của tab không đổi kết quả. Menu View có mục tắt.
   - **Xong:** crop (cả crop bám mặt) ở Watermark & AI, Keyframes và Phụ đề (phụ đề đặt theo khung đã crop, khớp với Render).
     Cảnh báo watermark nằm ngoài vùng crop: có trong bảng Render.
   - Còn lại: xoay và resize ở các trang khác; trang Crop hiện hình đã xoay.
4. **Xong:** vùng blur mặt mẫu khi xem trước (`app/ui_v2/blur_sample.py`): kéo lên mặt để xem kiểu, hình dạng, độ mạnh; không xuất ra file.
5. **Xong:** lõi xuất gộp: `app/services/render_service.py` (kế hoạch, phép tính khung hình, lệnh FFmpeg), `render_painter.py` (chữ, ảnh, lớp phủ blur), `render_worker.py`.
   Nén đúng một lần. Có test so blur với nút export của tab (`tests/test_render_service.py`).
6. **Xong:** menu Project → Render: `app/ui_v2/render_window.py`, `render_edits.py` (đọc trạng thái mọi trang), `render_queue.py` (hàng đợi). Có smoke test.

Render không gồm: chống rung, cắt theo chu kỳ, chuẩn hoá độ lớn, giảm ồn, Audio Fix, watermark nhanh ở trang Cut, chọn track. Video nhiều track tiếng: khi tiếng bị chỉnh thì chỉ giữ track đầu.
Tốc độ blur mặt (1080p, 5 giây, GTX 1650 SUPER): nút của tab 6,9 giây, Render 9,7 giây.

Lưu ý khi làm tiếp:
- Chuỗi mới bọc `_()`, chạy `./scripts/i18n.sh`, dịch cả msgid nhiều dòng, chạy lại; `tests/test_i18n.py` kiểm tra.
- Test Qt: `selectRow` lại sau khi bảng dựng lại; tránh gọi hành động mở `QMessageBox` (treo test, timeout 60 giây).
- Chụp thử giao diện: `QT_QPA_PLATFORM=offscreen`, `window.grab().save(...)` (video không vẽ khi offscreen).
- Cột phải dùng QScrollArea tắt thanh cuộn ngang; widget v1 có chiều rộng tối thiểu lớn thì thu bằng `setSizeAdjustPolicy(AdjustToMinimumContentsLengthWithIcon)`
  hoặc xếp lại layout; mỗi trang có test "không có thanh cuộn ngang" (test chạy tiếng Anh, chữ dài hơn tiếng Việt).
- `QProxyStyle` sở hữu và xoá style gốc: tạo bằng tên style (`QApplication.style().objectName()`), không truyền style dùng chung (segfault).
- File của user chưa commit, để nguyên: `docs/images/short-video-sample.png`, `docs/short-video-stack.md`.
