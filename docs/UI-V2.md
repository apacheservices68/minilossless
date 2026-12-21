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
  - File: Open video, Close video (`Ctrl+W`), Export segments, Exit.
  - Edit: **đổi theo trang đang mở** (xem bảng dưới). Lệnh không dùng được ở trang hiện tại thì làm xám.
  - View: chuyển 7 trang, bật/tắt Log console, Fit / 1:1.
  - Tools: Watermark, Merge, Remove silence, Capture frame, Clear cache.
  - Language: danh sách ngôn ngữ như v1.
  - Help: Keyboard shortcuts, Switch to classic UI (v1).
- **Thanh trang** ở đáy: Cut, Watermark & AI, Audio, Crop, Resize & Rotate, Subtitle, Keyframes.
- Giữa: viewer dùng chung (+ thanh transport). Dưới viewer: timeline của trang. Trái/phải: panel của trang.
- Thanh trạng thái cuối: dòng log mới nhất, trạng thái (Idle / Processing), NVENC, FFmpeg.
- Log console đầy đủ nằm ở cột phải (hoặc drawer), có Copy / Clear.

| Trang | Menu Edit chứa |
|---|---|
| Cut, Audio | Add / Update / Delete segment, Set start `[`, Set end `]` |
| Watermark & AI | Add text, Add image, Delete overlay |
| Keyframes | Add layer, previous / next keyframe, Delete layer |
| Crop, Resize, Subtitle | Reset crop, Reset position... |

## Phím tắt thật của v1 (không thêm phím mới khi chưa hỏi)
`[` Set start, `]` Set end, `Space` Play/Pause (chỉ Cut và Audio), `Ctrl+W` / `Cmd+W` đóng video.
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
- Player dùng chung: `SharedPlayerWidget` đưa ra cùng thuộc tính như `VideoPlayerWidget` (`player`, `audio_output`, `slider_timeline`,
  `lbl_time`, `btn_*`) để logic cũ chạy được. Trang v2 mượn viewer khi mở, trả khi rời.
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
- Khi ngữ cảnh gần 400k token: ghi handoff (mục dưới) rồi báo user mở phiên mới.

## Handoff
(Phiên sau đọc mục này trước. Cập nhật sau mỗi lần làm.)
- Trạng thái: vừa tạo nhánh `feature/ui-v2`, đã viết docs. Chưa có code `app/ui_v2/`.
