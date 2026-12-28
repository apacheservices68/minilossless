<!-- Author: Banh Vinh (@apacheservices68) -->
# Bản macOS: tình trạng và cách build

**Tình trạng (28/12/2026): có trong release từ v1.0.51.** Test và smoke test tự động chạy trên máy Mac của GitHub, nhưng chưa ai mở app trên máy Mac thật.

## Build

Không cần máy Mac, GitHub build giúp. File: `.github/workflows/macos.yml`. Đẩy tag `v*` thì file dmg được đưa vào release cùng Windows/Linux. Build thử không phát hành:

1. Đẩy một nhánh tên `macos-<gì đó>`, hoặc vào tab Actions > **Build for macOS** > Run workflow.
2. Tải `minilossless-macos-arm64.dmg` trong mục Artifacts của lần chạy đó.
3. **Run Tests** hoặc **Smoke Test** lỗi thì dừng, không có file dmg.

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

- **Chống rung không chạy**: FFmpeg này không có vidstab. Nút Ổn định hình bị khoá trên macOS và có ghi lý do (`stabilize_service.available`).
- Tab Audio Processing của giao diện cũ: khung log cao 138 px thay vì 150 px, không ảnh hưởng chức năng.
- Chưa dùng VideoToolbox, nên xuất video bằng CPU.
- Chưa ký bằng tài khoản Apple Developer (99 USD/năm). Lần đầu mở, macOS sẽ chặn: vào System Settings > Privacy & Security > **Open Anyway**, hoặc chạy
  `xattr -dr com.apple.quarantine "/Applications/Mini LosslessCut.app"`.

## Còn phải làm

1. Một người có Mac mở app và thử: mở video, phát, cắt, crop, Render.
2. Thêm vidstab (tự build FFmpeg) để có Ổn định hình.
