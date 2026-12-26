<!-- Author: Banh Vinh (@apacheservices68) -->
# Nghiên cứu: Mini LosslessCut cho Android

Ngày 26/12/2026. Mới là nghiên cứu, chưa có dòng code nào cho Android.

## Kết luận

- **Làm được, nhưng là một app mới viết bằng Kotlin.** Không chuyển được code PyQt6 hiện tại sang điện thoại.
- **Nên làm bản nhỏ trước**: cắt không nén lại, ghép, tắt tiếng, crop 9:16, thêm chữ. Đây là phần điện thoại làm tốt và người dùng cần nhất.
- **Dùng Media3 của Google thay cho FFmpeg** ở bản đầu: miễn phí, nhẹ, dùng chip mã hoá của máy.
- **Phát hành qua GitHub trước, Google Play sau**, vì Play bắt tài khoản cá nhân mới phải có 12 người thử trong 14 ngày.

## Vì sao không dùng lại code hiện tại

| Hướng | Đánh giá |
| --- | --- |
| Đóng gói PyQt6 cho Android | Không tìm thấy cách nào được hỗ trợ chính thức |
| Đổi sang PySide6 | Có công cụ `pyside6-android-deploy`, nhưng mediapipe, onnxruntime, OpenCV và faster-whisper bản Python phải tự biên dịch. Giao diện v2 cũng làm cho chuột và màn hình rộng. Rủi ro cao |
| Flutter | Giao diện nhanh, sau này có thể lên iPhone, nhưng phần video vẫn phải viết Kotlin riêng |
| **Kotlin + Jetpack Compose + Media3** | **Nên chọn.** Đúng công cụ của Android, app nhẹ, ít lớp trung gian |

Thứ dùng lại được: icon, ý tưởng và thứ tự xử lý, luật cắt theo keyframe, cấu trúc file `.json`, model ONNX/TFLite, bản dịch Việt - Anh.

## Media3 hay FFmpeg

| | Media3 Transformer | FFmpeg trên Android |
| --- | --- | --- |
| Bảo trì | Google, tài liệu hiện dùng bản 1.10.1 | FFmpegKit gốc đã ngừng; còn các bản do cộng đồng giữ |
| Cắt không nén | Có, khi không thêm hiệu ứng | Có, đầy đủ nhất |
| Cắt đúng khung hình | Có chế độ chỉ nén lại đoạn đầu tới keyframe kế tiếp, giống Smart Cut. **Vẫn ghi là thử nghiệm** | Phải tự viết như bản desktop |
| Crop, xoay, chữ, ảnh | Có sẵn, chạy bằng GPU | Có, nhưng chậm và tốn pin nếu mã hoá bằng CPU |
| Định dạng | Theo khả năng của từng máy; file MKV/AVI lạ có thể không mở được | Gần như mọi định dạng |
| Dung lượng app | Nhỏ | Tăng thêm khoảng vài chục MB (ước lượng) |
| Giấy phép | Apache 2.0 | LGPL, hoặc GPL nếu có x264 |

Đề xuất: bản đầu chỉ dùng Media3. Chỉ thêm FFmpeg nếu người dùng thật sự cần các định dạng lạ.

## Tính năng nào lên được điện thoại

| Tính năng desktop | Android | Cách làm |
| --- | --- | --- |
| Cắt lossless, nhiều đoạn | Dễ | Media3, hoặc MediaExtractor + MediaMuxer cắt ở keyframe |
| Smart Cut | Vừa | Trim optimization của Media3; tự lùi về nén lại khi máy không hỗ trợ |
| Ghép video | Vừa | Cùng định dạng thì nối thẳng, khác cỡ thì nén lại |
| Crop, xoay, đổi cỡ, tốc độ | Dễ | Hiệu ứng có sẵn của Media3 |
| Chữ, logo | Dễ | `OverlayEffect` |
| Tắt tiếng, đổi âm lượng | Dễ | Xử lý âm thanh của Media3 |
| Render gộp một lần | Vừa | Một `Composition` chứa mọi chỉnh sửa; xem trước bằng `CompositionPlayer` (thử nghiệm) |
| Phụ đề, keyframes | Vừa | Chữ và vị trí thay đổi theo thời gian, tự viết lớp vẽ |
| Blur mặt | Khó | ML Kit hoặc MediaPipe bản Android + shader làm mờ. Máy yếu sẽ chậm |
| Auto caption tiếng Việt | Khó | Model hiện tại khoảng 740 MB, quá nặng cho máy phổ thông. Cần model nhỏ hơn |
| Lọc ồn, chống rung, Loudness | Để sau | Media3 không có sẵn, cần FFmpeg hoặc thư viện khác |

## Kế hoạch chi tiết

Mỗi giai đoạn kết thúc bằng một file APK cài được. Máy thử: Samsung A26.

### Giai đoạn 0: nền móng
1. Dự án Kotlin + Compose, repo riêng, mã app, icon thích ứng (nền và hình tách lớp), giao diện tối theo màu v2.
2. Tiếng Việt và tiếng Anh, theo ngôn ngữ máy.
3. Build bằng dòng lệnh, giới hạn RAM và nhân cho Gradle. Test chạy trên máy tính, không cần máy ảo.

### Giai đoạn 1: mở và xem
4. Chọn video bằng Photo Picker, nhận video từ nút Chia sẻ của app khác, danh sách mở gần đây.
5. Phát, tạm dừng, tua từng khung, xem toàn màn hình, đúng chiều video dọc.
6. Đọc thông tin video: độ phân giải, fps, codec, HDR, bitrate, vị trí các keyframe.
7. Thanh thời gian: ảnh thu nhỏ, sóng âm, phóng to thu nhỏ bằng hai ngón.

### Giai đoạn 2: cắt không nén lại
8. Kéo hai đầu để chọn đoạn; thêm, sửa, xoá nhiều đoạn; hoàn tác và làm lại.
9. Xuất từng đoạn hoặc nối các đoạn, chép thẳng dữ liệu, giữ nguyên chất lượng, chiều xoay và HDR.
10. Báo rõ điểm cắt thật khi phải lùi về keyframe. Tuỳ chọn cắt đúng khung hình.
11. Xuất chạy nền có thông báo tiến độ và nút huỷ; kiểm tra chỗ trống trước; dọn file dở khi lỗi.
12. Lưu vào Thư viện, mở xem, chia sẻ. Không bao giờ sửa hay xoá video gốc.

### Giai đoạn 3: đo và thử trên máy thật
13. Bộ video thử: H.264, HEVC, HDR, quay chậm, dọc, dài trên 1 giờ, tải từ mạng xã hội, file hỏng.
14. So file trước và sau: độ dài, số khung hình, lệch tiếng.
15. Đo thời gian, RAM, pin, độ nóng. Thử lúc có cuộc gọi, tắt màn hình, gần hết bộ nhớ.
16. **Điểm dừng:** xem kết quả rồi quyết định có làm tiếp, và có cần FFmpeg không.

### Giai đoạn 4: chỉnh sửa cơ bản
17. Ghép nhiều video, sắp xếp thứ tự; khác cỡ thì chọn viền mờ hoặc viền đen.
18. Crop theo tỉ lệ 9:16, 1:1, 4:5, 16:9; xoay, lật, đổi cỡ, tốc độ.
19. Tắt tiếng một đoạn hoặc cả video, đổi âm lượng, thay nhạc.
20. Chữ và logo: kéo thả, xoay, phóng to bằng hai ngón, màu, viền, độ mờ.
21. Xem trước toàn bộ chỉnh sửa; xuất gộp nén một lần; mẫu TikTok/Reels, YouTube, Zalo.
22. Tự lưu dự án, mở lại sửa tiếp.

### Giai đoạn 5: tính năng nâng cao
23. Phụ đề: gõ tay, mở file `.srt`, kiểu chữ, tô màu từng chữ.
24. Keyframes cho chữ và ảnh.
25. Blur mặt tự động; đo trên A26 trước khi quyết định đưa vào.
26. Smart Mute; phụ đề tự động nếu tìm được model đủ nhẹ.

### Giai đoạn 6: phát hành
27. Khoá ký app: tạo một lần, cất hai nơi. Mất khoá là không cập nhật được bản APK đã phát.
28. GitHub Actions build APK, trang tải, hướng dẫn cài, báo có bản mới.
29. Google Play: chính sách quyền riêng tư, ảnh giới thiệu, 12 người thử trong 14 ngày.

### Rủi ro lớn nhất

| Rủi ro | Cách xử lý |
| --- | --- |
| Mỗi hãng máy có bộ mã hoá khác nhau | Kiểm tra khả năng máy trước khi xuất, có đường lùi |
| Cắt đúng khung hình của Media3 còn là thử nghiệm | Mặc định cắt ở keyframe, chế độ đúng khung là tuỳ chọn |
| File MKV/AVI lạ không mở được | Báo rõ; xét FFmpeg ở điểm dừng của giai đoạn 3 |
| Xem trước nhiều lớp bị giật trên máy yếu | Xem trước ở độ phân giải thấp, xuất ở độ phân giải thật |

## Điều kiện kỹ thuật

- Hỗ trợ dự kiến từ **Android 8 (API 26)**, target **Android 16 (API 36)**.
- Chọn video bằng Photo Picker, nên không phải xin quyền đọc bộ nhớ. Kết quả lưu qua MediaStore.
- Xuất video chạy trong foreground service có thông báo tiến độ, để không bị hệ thống tắt.
- Thư viện `.so` phải hỗ trợ trang nhớ 16 KB. Media3 dùng bộ giải mã của máy nên ít vướng; FFmpeg thì phải chọn bản đã sửa.
- Cần để build: Android Studio (có kèm JDK) và SDK. Nên có một điện thoại thật để thử, vì máy ảo không phản ánh đúng chip mã hoá.

## Phát hành

| | GitHub (file APK) | Google Play |
| --- | --- | --- |
| Phí | Không | 25 USD, một lần |
| Điều kiện | Từ 30/09/2026 Google bắt đầu đòi xác minh nhà phát triển ở Brazil, Indonesia, Singapore, Thái Lan; toàn cầu dự kiến 2027 | Tài khoản cá nhân tạo sau 13/11/2023: thử kín với ít nhất 12 người, liên tục 14 ngày |
| Target | Không bắt buộc | API 36 cho app mới và bản cập nhật, từ 31/08/2026 |
| Ghi chú | App chưa xác minh vẫn cài được theo quy trình nâng cao có cảnh báo. Có kiểu tài khoản miễn phí cho tối đa 20 thiết bị | Phải có chính sách quyền riêng tư |

## Cần quyết định trước khi viết code

1. Tên và mã app (mã này không đổi được sau khi lên Play), ví dụ `io.github.apacheservices68.minilossless`.
2. Repo riêng hay chung. Đề xuất repo riêng, vì CI và ngôn ngữ khác hẳn.

## Nguồn

- [Media3: tạo app chỉnh video cơ bản](https://developer.android.com/media/implement/editing-app)
- [Media3 Transformer: tốc độ, transmux, trim optimization (03/2025)](https://android-developers.googleblog.com/2025/03/media-processing-performance-jetpack-media3-transformer.html)
- [Media3 1.9.0: CompositionPlayer](https://android-developers.googleblog.com/2025/12/media3-190-whats-new.html)
- [MediaMuxer](https://developer.android.com/reference/android/media/MediaMuxer)
- [FFmpegKit đã ngừng](https://raw.githubusercontent.com/arthenica/ffmpeg-kit/main/README.md)
- [pyside6-android-deploy](https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-android-deploy.html)
- [Google Play: target API](https://support.google.com/googleplay/android-developer/answer/11926878?hl=en)
- [Google Play: 12 người thử trong 14 ngày](https://support.google.com/googleplay/android-developer/answer/14151465?hl=en)
- [Xác minh nhà phát triển Android](https://developer.android.com/developer-verification)
