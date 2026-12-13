<!-- Author: Banh Vinh (@apacheservices68) -->
# Bộ test

## Cách chạy

```bash
./run_tests.sh                                      # tất cả (Windows: run_tests.bat)
PYTHONPATH=. pytest -v tests/test_fps_service.py    # một file
```

Chạy hết mất khoảng 70 giây. CI cũng chạy toàn bộ test này trên Linux và Windows trước khi build.

## Gồm những phần nào

Số liệu ngày 13/12/2026, bản 1.0.41. Tên file bỏ tiền tố `test_` và đuôi `.py`, nằm trong `tests/`.

| Phần | Số test | Kiểm tra gì | File |
|---|---|---|---|
| Phụ đề và Auto caption | 101 | Đọc/ghi SRT, burn phụ đề, nhận giọng nói, tải model, kiểu chữ, tab Subtitle | `subtitle_service`, `transcribe_service`, `subtitle_tab`, `text_style`, `model_download`, `subtitle_worker` |
| Keyframe | 78 | Tính chuyển động, vẽ, xuất video, tab Keyframe | `keyframe_service`, `keyframe_tab`, `keyframe_export_worker`, `keyframe_renderer`, `keyframe_loader` |
| Cắt, ghép, tốc độ, FFmpeg | 79 | Lệnh FFmpeg, tốc độ, cắt nhiều đoạn, FPS, track, kích thước video, chụp ảnh | `speed`, `periodic_cut`, `ffmpeg_integration`, `ffmpeg_config`, `merge_service`, `track_metadata_service`, `track_selection`, `display_size`, `fps_service`, `snapshot_service`, `ffmpeg_service` |
| Chống crash và đơ app | 54 | Đóng app khi đang xuất, nạp lại video sau xử lý, nạp trình phát theo tab, log chẩn đoán | `cancel_jobs`, `reload_processed_video`, `lazy_players`, `safe_media_player`, `diagnostics` |
| Windows và hệ thống | 49 | Đường dẫn có dấu, giải mã trên Windows, xem AV1, dịch ngôn ngữ, xoá file gốc, cấu hình | `windows_support`, `platform_setup_decoding`, `preview`, `i18n`, `original_file_service`, `config_manager`, `asset_manager` |
| Watermark và AI | 37 | Chèn chữ/ảnh, kéo chỉnh ảnh, nhận diện và làm mờ | `image_overlay`, `add_text_overlay`, `ai_processors`, `ai_detectors`, `overlay_renderer` |
| Timeline và thước đo | 26 | Chia đoạn cắt, thước crop | `segment_timeline`, `ruler`, `segment_manager_widget` |
| Âm thanh | 20 | Sửa âm thanh, timeline âm thanh, âm lượng | `audio_fix`, `audio_timeline`, `volume`, `keyboard_volume` |
| **Tổng** | **444** | | |

## Khi thêm test

- Gộp các ca của cùng một thao tác vào một test, không tách mỗi chi tiết thành một test.
- Trong test gộp, `monkeypatch` của ca trước còn hiệu lực ở ca sau: gọi `monkeypatch.undo()` khi ca sau cần giá trị thật.
- Giữ riêng test cho lệnh FFmpeg, cho lỗi từng xảy ra (đơ app, mất video khi cắt, phụ đề) và cho phần chạy trên Windows.

Bản đóng gói còn được kiểm bằng `app/smoke_test.py` trên CI (`minilossless --smoke-test report.txt`).
