<!-- Author: Banh Vinh (@apacheservices68) -->
# Bản macOS: tình trạng và cách build

**Tình trạng (26/12/2026): thử nghiệm.** GitHub đã build ra file dmg, nhưng chưa ai mở app trên máy Mac thật.

## Build

Không cần máy Mac, GitHub build giúp. File: `.github/workflows/macos.yml`, tách khỏi release Windows/Linux.

1. Đẩy một nhánh tên `macos-<gì đó>`, hoặc vào tab Actions > **Trial build for macOS** > Run workflow (chỉ hiện khi file đã có trên `master`).
2. Tải `minilossless-macos-arm64.dmg` trong mục Artifacts của lần chạy đó.
3. Đọc log của **Run Tests** và **Smoke Test**: hai bước này lỗi vẫn cho ra file dmg, để biết còn phải sửa gì.

## Quyết định và lý do

| Mục | Chọn | Lý do |
| --- | --- | --- |
| Dòng máy | Chỉ Apple Silicon (M1 trở lên) | Các bản mediapipe gần đây không còn gói cho Mac Intel |
| macOS | Từ 15 | Build trên macOS 15 (GitHub đã bỏ macOS 14), và pip chọn gói OpenCV dành cho macOS 15 |
| FFmpeg | 6.0.1 của Jellyfin | Cùng dòng 6.0 với Windows/Linux, giấy phép GPL, có libass, x264, x265, opus, SVT-AV1 |
| Không dùng FFmpeg 9.1 (martin-riedl.de) | | Đã bỏ `-filter_complex_script`, và test làm mờ của Render bị trượt |
| Không dùng FFmpeg của mifi | | Thiếu libass và opus, build `--enable-nonfree` nên không được phân phối lại |
| Icon | `assets/icons/app.icns` | Theo khung của Apple: thân 824 px trong ô 1024 px |

## Giới hạn đã biết

- **Chống rung không chạy**: FFmpeg này không có vidstab. Smoke test `loudness+stabilize` sẽ báo lỗi vì lý do đó.
- Tab Audio Processing của giao diện cũ: khung log cao 138 px thay vì 150 px, không ảnh hưởng chức năng.
- Chưa dùng VideoToolbox, nên xuất video bằng CPU.
- Chưa ký bằng tài khoản Apple Developer (99 USD/năm). Lần đầu mở, macOS sẽ chặn: vào System Settings > Privacy & Security > **Open Anyway**, hoặc chạy
  `xattr -dr com.apple.quarantine "/Applications/Mini LosslessCut.app"`.

## Trước khi đưa vào release

1. Workflow chạy xanh, trừ phần chống rung.
2. Một người có Mac mở app và thử: mở video, phát, cắt, crop, Render.
3. Thêm vidstab (tự build FFmpeg) hoặc ẩn Stabilize trên macOS.
4. Nối vào `release.yml` và thêm dòng tải trong README.
