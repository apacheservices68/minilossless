import os

# Base directory of the project
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))

# AI pipeline constants
AI_IMAGE_SIZE = 320

# Default path for models
FACE_MODEL_PATH = os.path.join(BASE_DIR, "assets", "models", "face_detector.tflite")
SELFIE_MODEL_PATH = os.path.join(BASE_DIR, "assets", "models", "selfie_segmenter.tflite")

# Font paths
DEFAULT_FONT_PATH = os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans-Bold.ttf")

# Default UI properties
DEFAULT_FONT_SIZE = 32
DEFAULT_OPACITY = 100
DEFAULT_ROTATION = 0
DEFAULT_FACE_BLUR_STRENGTH = 15
DEFAULT_BG_BLUR_STRENGTH = 101

# Layout dùng chung giữa các tab
class UI_LAYOUT:
    RIGHT_COLUMN_WIDTH = 440
    BUTTON_SIZE = (64, 32)  # mọi nút icon trong app cùng một cỡ

# Timeline hiển thị segment
class SEGMENT_TIMELINE:
    HEIGHT = 36
    BACKGROUND = "#1b1b1b"
    GAP_LINE = "#6a6a6a"
    CURSOR = "#ffffff"
    PENDING = "#4fc3f7"
    PENDING_ALPHA = 70
    EDGE_GRIP_PX = 5        # vùng bắt được mép khối
    DRAG_THRESHOLD_PX = 2   # rê ít hơn thì coi là bấm
    MIN_SEGMENT_SEC = 0.1
    ZOOM_STEP = 1.25        # mỗi nấc lăn chuột
    MIN_VIEW_MS = 1000      # zoom tối đa: cả chiều ngang là 1 giây
    PAN_STEP = 0.1          # mỗi nấc cuộn, theo phần của khung đang xem
    OVERVIEW_HEIGHT = 4     # thanh nhỏ báo đang xem đoạn nào khi zoom
    KEYFRAME = "#ffd54f"
    KEYFRAME_HEIGHT = 8
    KEYFRAME_MIN_SPACING_PX = 4  # dày hơn thì ẩn, zoom vào mới hiện
    TOOLTIP = "Wheel: zoom | Shift+Wheel: scroll | Drag block edges to adjust"
    TEXT = "#ffffff"
    COLORS = ("#9c4a26", "#b5842c", "#4f7a3a", "#2f6f8f", "#6d4a8c", "#8c3a55")

# Keyboard seeking
class KEYBOARD_SEEK:
    STEP_MS = 5_000
    KEY_BACKWARD = "Left"
    KEY_FORWARD = "Right"

# Keyboard volume
class KEYBOARD_VOLUME:
    STEP_PERCENT = 5
    KEY_UP = "Up"
    KEY_DOWN = "Down"

# FFmpeg constants
class VIDEO_CODECS:
    CPU_H264 = "libx264"
    NVENC_H264 = "h264_nvenc"
    NVENC_HEVC = "hevc_nvenc"
    QSV_H264 = "h264_qsv"
    AMF_H264 = "h264_amf"
    VAAPI_H264 = "h264_vaapi"
    AAC = "aac"
    PNG = "png"
    MJPEG = "mjpeg"
    COPY = "copy"

class IMAGE_FORMATS:
    IMAGE2 = "image2"

class HW_ACCELS:
    CUDA = "cuda"
    AUTO = "auto"

class FFMPEG_COMMANDS:
    INPUT = "-i"
    OVERWRITE_OUTPUT = "-y"
    SEEK = "-ss"
    TO = "-to"
    TT = "-t"
    VIDEO_FILTER = "-vf"
    AUDIO_FILTER = "-af"
    COPY_CODEC = "-c"
    VIDEO_CODEC = "-c:v"
    AUDIO_CODEC = "-c:a"
    PRESET = "-preset"
    AUDIO_BITRATE = "-b:a"
    VIDEO_BITRATE = "-b:v"
    CONSTANT_RATE_FACTOR = "-crf"
    PIXEL_FORMAT = "-pix_fmt"
    FRAMES_VIDEO = "-frames:v"
    QUALITY = "-q:v"
    MAP = "-map"
    METADATA = "-metadata"
    MAP_METADATA = "-map_metadata"
    FRAME_RATE = "-r"
    ## Add on 08232026 Additional FFmpeg flags
    RC_OPTION = "-rc:v"
    QP_OPTION = "-qp"
    CQ_OPTION = "-cq"
    G_OPTION = "-g"
    SCENECUT_OPTION = "-no-scenecut"
    MULTIPASS_OPTION = "-multipass"
    MAXRATE_OPTION = "-maxrate:v"
    BUFFSIZE_OPTION = "-bufsize:v"
    ## Add on 08242026
    VIDEO_FILTER_L = "-filter:v"
    CUDA_VIDEO_FILTER_L = "-vf"
    HARDWARE_ACCE = "-hwaccel"
    HARDWARE_OUTPUT_ACCE = "-hwaccel_output_format"
    HIGH_QUALITY_TUNE = "-tune"
    SPATIAL_AQ = "-spatial_aq"
    TEMPORAL_AQ = "-temporal_aq"
    MAX_MUTE_QUEUE = "-max_muxing_queue_size"
    RC_LOOKAHEAD = "-rc-lookahead" # CPU ONLY,
    FILTER_COMPLEX = "-filter_complex_script"
    VIDEO_TRACK_TIMESCALE = "-video_track_timescale"
    PROFILE = "-profile:v"
    ENC_TIMEBASE = "-enc_time_base"

class FFMPEG_FLAGS:
    AVOID_NEGATIVE_TS = "-avoid_negative_ts"
    FASTSTART = "+faststart"
    MAKE_ZERO = "make_zero"
    SET_PTS_TO_START = "setpts=PTS-STARTPTS"
    ASET_PTS_TO_START = "asetpts=PTS-STARTPTS"
    CONCAT = "concat"
    SAFE = "-safe"
    HIDE_BANNER = "-hide_banner"
    YES = "-y"
    COPY = "copy"
    FASTSTART = "+faststart"
    INFER_NO_SUBS = "infer_no_subs"
    
    # Flags cho SmartCut đồng bộ Timestamp/Stream
    START_TIME = "-ss"
    DURATION = "-t"
    VIDEO_TIMESCALE = "-video_track_timescale"
    MAP = "-map"
    MAP_METADATA = "-map_metadata"
    MOVFLAGS = "-movflags"
    DEFAULT_MODE = "-default_mode"
    IGNORE_UNKNOWN = "-ignore_unknown"
    FPS_MODE = "-fps_mode"

class PIXEL_FORMATS:
    YUV420P = "yuv420p"
    BGR24 = "bgr24"

class FFPROBE_FLAGS:
    HIDE_BANNER = "-hide_banner"
    SELECT_STREAMS_VIDEO = "-select_streams"
    SHOW_PACKETS = "-show_packets"
    SHOW_ENTRIES = "-show_entries"
    OF_JSON = "-of"

class AI_FACE_FLAGS:
    FACE_SHIFT_LEFT = 0.4 # Updated from 0.05 to 0.4 for better alignment with face detection bounding boxes
    FACE_SHIFT_UP = 0.20
    FACE_HEIGHT_ADJUST = 1.25
    FACE_WIDTH_ADJUST = 1.7 # Updated from 1.1 to 1.7 for better coverage of the face region
