# Author: Banh Vinh (@apacheservices68)
import os


def N_(message):
    """12052026 Marks text for translation; i18n.py imports this module, so it cannot be imported here."""
    return message

# Base directory of the project
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))

# AI pipeline constants
AI_IMAGE_SIZE = 320
# 14122026 Face detection: letterboxed square input, lower threshold, hold last boxes when a face drops out
AI_FACE_DETECT_SIZE = 640
AI_FACE_MIN_CONFIDENCE = 0.3
AI_FACE_HOLD_FRAMES = 8
# 14122026 When the face is lost (head bowed, cut by the frame edge) the box follows the image motion for up to this many frames
AI_FACE_TRACK_HOLD_FRAMES = 45
# 14122026 YuNet (OpenCV) as a second detector: finds profile and distant faces BlazeFace misses
# 12222026 478 points of a face: the tilt of the blurred area and the ears it has to cover
FACE_LANDMARKER_PATH = os.path.join(BASE_DIR, "assets", "models", "face_landmarker.task")
FACE_LANDMARKER_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task"
YUNET_MODEL_PATH = os.path.join(BASE_DIR, "assets", "models", "face_detection_yunet.onnx")
YUNET_MODEL_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
# 12232026 The face models converted for onnxruntime, shipped with the app (assets/face_onnx/README.md)
ONNX_FACE_DIR = os.path.join(BASE_DIR, "assets", "face_onnx")
AI_YUNET_SCALE = 0.5
AI_YUNET_MIN_CONFIDENCE = 0.4
# 14122026 Face box levels: a strong box is always kept; a fair one only when the frame has no strong box;
# a weaker one only when it continues a face track that was solid in several recent frames
AI_BLAZE_STRONG_SCORE = 0.75
AI_BLAZE_FAIR_SCORE = 0.6  # 14122026 Counts only when the frame has no strong box
AI_YUNET_STRONG_SCORE = 0.85  # 14122026 Was 0.7: a flower pattern scores 0.7 to 0.8
AI_TRACK_MIN_TRUST = 3.0  # 14122026 Solid frames a face track needs before weak boxes may continue it
AI_TRACK_MAX_TRUST = 30.0
AI_TRACK_WEAK_COST = 0.1  # trust a weak frame costs; a solid frame adds 1
AI_TRACK_MISSED_FRAMES = 15  # a track with no box for this many frames is forgotten
AI_PAIR_STRONG_SUM = 1.3  # 14122026 Both models see a box and the scores add up to this: strong
AI_PAIR_MIN_SUM = 1.0  # 14122026 Both models see a box: their scores must add up to this to trust it
# 14122026 Small faces (patterns on bedsheets, flowers) must be very confident: no confirmation shortcut
AI_SMALL_FACE_RATIO = 0.08
AI_SMALL_FACE_MIN_SCORE = 0.75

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

# Layout shared between tabs
class UI_LAYOUT:
    RIGHT_COLUMN_WIDTH = 440
    BUTTON_SIZE = (64, 32)  # every icon button in the app has the same size
    # 14122026 Window height at which the log console keeps at least MIN_LOG_HEIGHT pixels in every tab
    WINDOW_HEIGHT = 970
    MIN_LOG_HEIGHT = 150

# Timeline showing the segments
class SEGMENT_TIMELINE:
    HEIGHT = 36
    BACKGROUND = "#1b1b1b"
    GAP_LINE = "#6a6a6a"
    CURSOR = "#ffffff"
    PENDING = "#4fc3f7"
    PENDING_ALPHA = 70
    EDGE_GRIP_PX = 5        # area where a block edge can be grabbed
    DRAG_THRESHOLD_PX = 2   # dragging less than this counts as a click
    MIN_SEGMENT_SEC = 0.1
    ZOOM_STEP = 1.25        # per mouse wheel notch
    MIN_VIEW_MS = 1000      # maximum zoom: the full width is 1 second
    PAN_STEP = 0.1          # per scroll notch, as a fraction of the visible range
    OVERVIEW_HEIGHT = 4     # small bar showing which part is visible when zoomed
    KEYFRAME = "#ffd54f"
    KEYFRAME_HEIGHT = 8
    KEYFRAME_MIN_SPACING_PX = 4  # hidden when denser than this, zoom in to see them
    TOOLTIP = N_("Wheel: zoom | Shift+Wheel: scroll | Drag block edges to adjust")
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
    
    # SmartCut flags for timestamp/stream synchronization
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
    FACE_SHIFT_LEFT = 0.175 # 14122026 Was 0.4; now half of the extra width so the padding is the same on both sides
    FACE_SHIFT_UP = 0.20
    FACE_HEIGHT_ADJUST = 1.25
    FACE_WIDTH_ADJUST = 1.35 # 14122026 Was 1.7; the box was much wider than the face on both sides
