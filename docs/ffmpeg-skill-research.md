# Nghiên cứu: kajisho5/ffmpeg-skill (use-cases và kỹ thuật FFmpeg)

Nguồn: https://github.com/kajisho5/ffmpeg-skill (MIT, ghi nhận ngày 14/12/2026).
Đây là bộ công cụ FFmpeg cho AI agent (Python stdlib), không phải thư viện để nhúng vào app.
Dùng file này làm kho ý tưởng khi cập nhật stack. Mục "Đã áp dụng" cho biết phần nào đã vào app.

## Đã áp dụng vào app
| Ý tưởng | Nơi trong app |
|---|---|
| Không để ffmpeg/ffprobe kế thừa stdin (tránh treo bản Windows không console) | `stdin=subprocess.DEVNULL` ở mọi lệnh gọi |
| Exit code 0 chưa phải thành công: quét stderr tìm input bị cắt cụt (`premature EOF`, `Truncating packet`) | `app/core/output_check.py` |
| Đọc lại file đầu ra bằng ffprobe: có stream video, có audio khi nguồn có, độ dài không ngắn hơn dự kiến | `app/core/output_check.py`, gọi từ `cut_video` và `merge_videos` |

Đã có sẵn trong app, không cần làm: smart cut (encode GOP đầu, copy phần còn lại), `-ss/-to` trước `-i`.
Đã xét và bỏ: giữ edit list MP4 (smart cut đã giải quyết), chapters (app không dùng), loudnorm async (app không dùng loudnorm), màu logo RGB cho watermark (bỏ qua theo quyết định của chủ dự án).

## Kỹ thuật FFmpeg đáng nhớ
- **Cắt copy:** bắt đầu ở keyframe trước điểm cắt; lệch quá 0.25 s thì nên báo. MP4/MOV có thể giữ edit list để hình bắt đầu đúng điểm cắt, người xem dùng player bỏ qua edit list sẽ thấy phần pre-roll. Phương án khác: `-avoid_negative_ts make_zero`.
- **Cắt chính xác:** `--accurate` encode lại cả đoạn; `--smart` chỉ encode GOP hai đầu.
- **Nối bằng copy:** chỉ khi tham số codec giống nhau. AAC nối nhiều clip có thể lệch dần khoảng 32 ms mỗi chỗ nối; họ từ chối khi lệch trên 50 ms. GOP mở (HEVC iPhone) luôn phải encode lại.
- **VFR:** lấy mẫu timing gói tin ở 5 vị trí; nếu không đều thì encode lại với filter `fps` (chỉ `-fps_mode cfr` thì frame có thể trễ tới 2 frame).
- **Xoay 90/270 độ:** width/height lưu trữ bị đổi chỗ; toạ độ crop theo khung đã xoay.
- **Dò input hỏng:** ffmpeg có thể báo `premature EOF` nhưng thoát mã 0.
- **Map stream:** giữ video là stream 0; mỗi track audio riêng cần một `-map 0:a:N` không qua filter.
- **loudnorm:** làm lại timestamp; thêm `aresample=async=1:min_hard_comp=0.01`, nếu không audio có thể sớm tới khoảng 85 ms.
- **Màu:** nguồn BT.601 re-encode thì đổi ma trận sang BT.709; logo PNG dùng `scale=out_color_matrix=bt709:out_range=tv`. HDR giữ nguyên tag, không ép sang SDR trừ khi người dùng yêu cầu.
- **yuv420p:** chiều rộng/cao phải chẵn.
- **NVENC:** chỉ bật khi người dùng yêu cầu và `ffmpeg -encoders` có `h264_nvenc`/`hevc_nvenc`. Nhanh 2 đến 7 lần nhưng file lớn hơn 1.1 đến 2.9 lần ở cùng chất lượng.
- **Ngưỡng kiểm tra họ dùng:** độ dài lệch trên 40 ms thì cảnh báo; lệch A/V sau khi nối trên 5 ms thì cảnh báo; khung đen trên 10% thời lượng thì WARN, 95% trở lên thì FAIL; hình đứng im lâu hơn max(3 s, 30% thời lượng) thì WARN.
- **Preset mạng xã hội (x264, yuv420p, 30 fps, faststart):** YouTube 1920x1080 CRF 18 profile high AAC 192k; Reels/TikTok/Shorts 1080x1920 CRF 20 AAC 128k (giới hạn 90 s, 600 s, 180 s); Facebook 1920x1080 CRF 21; X 1280x720 CRF 22 (tối đa 140 s). Safe zone dọc: trên 12.5 đến 15%, dưới 22%, phải 15 đến 17%.

## Use-cases (docs/use-cases của repo)

| Use-case | Nội dung | Độ hợp với app | Việc cần |
|---|---|---|---|
| **cut-down** | Cắt khoảng lặng có "time map" (giờ gốc sang giờ sau cắt); chừa lề 0.12 s mỗi đầu; ngưỡng tự chỉnh theo mức âm của track (mặc định -35 dB không tìm được gì ở phòng yên); kiểm tra điểm cắt trong vòng 10 dB quanh ngưỡng; bỏ từ đệm theo timing từng từ; chọn highlight; proxy 640 px để duyệt danh sách cắt trước khi render | Cao: app đã có VAD | Dùng VAD hiện có, thêm lề, time map, proxy |
| **platforms** | Một master xuất sang nhiều nền tảng; chuẩn hoá loudness -14 LUFS (video), -16 (podcast), -23 (EBU R128), true peak <= -1 dBTP; xuất nhiều phiên bản loudness từ một master | Trung bình đến cao | Nút chuẩn hoá âm lượng ở tab audio (`loudnorm` hai lượt); preset xuất theo nền tảng |
| **phone-clip** | Ổn định hình (vid.stab hai lượt, zoom 5% để giấu viền); tăng sáng clip tối rồi khử nhiễu sau (tăng sáng cũng làm nhiễu tăng); làm sạch giọng nói; dưới khoảng -40 LUFS là tiếng phòng, tăng âm chỉ tăng nhiễu | Cao cho video điện thoại | Kiểm tra FFmpeg đi kèm có `vidstab` (`ffmpeg -filters`) |
| **vertical-short** | Ngang sang dọc 9:16: crop theo vị trí ngang, hoặc nền mờ/pad để giữ toàn khung; slide trên, người nói dưới; caption đốt sau khi bố cục đã chốt; kiểm tra safe zone | Trung bình: app đã có crop | Thêm chế độ pad nền mờ |
| **audiogram** | Podcast thành video: sóng âm trên ảnh nền, tiêu đề, caption; loudness -16 LUFS | Trung bình, hợp hướng multimedia | `showwaves` hoặc `avectorscope` + overlay |
| **two-cameras** | Căn hai camera bằng tương quan chéo âm thanh, độ tin cậy dưới 0.3 là đáng ngờ; quay trên 10 phút thì hai máy trôi nhau (cần sửa drift); danh sách chuyển camera; bố cục cạnh nhau | Thấp đến trung bình, tính năng lớn | Cần numpy/scipy (đã có) cho cross-correlation |

Lưu ý chung từ các use-case: chạy `probe` trước (VFR, HDR, xoay) rồi chuẩn hoá trước khi nối hoặc overlay; render dài cần timeout lớn (mặc định của họ là 1800 s mỗi lệnh ffmpeg); caption luôn đốt sau cùng, sau khi đã fit về kích thước giao.

## Thứ tự gợi ý khi làm tính năng mới
1. Cắt khoảng lặng (VAD có sẵn, ít rủi ro).
2. Chuẩn hoá loudness (`loudnorm` hai lượt, chỉ re-encode audio, video copy).
3. Ổn định hình (kiểm tra `vidstab` có trong bản FFmpeg đóng gói trước).
4. Pad nền mờ cho 9:16.
5. Audiogram, đồng bộ nhiều camera (lớn, để sau).
