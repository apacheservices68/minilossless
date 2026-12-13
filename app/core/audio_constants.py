# Author: Banh Vinh (@apacheservices68)
'''Manages configuration constants for the Audio Processing Tab.'''
import os

from app.core.constants import BASE_DIR

# VAD (Voice Activity Detection) AI Model Constants
THRESHOLD_MIN = 0.0
THRESHOLD_MAX = 1.0
THRESHOLD_DEFAULT = 0.2

DURATION_MIN = 0.0
DURATION_MAX = 10.0
DURATION_DEFAULT = 0.25

PADDING_MIN = 0.0
PADDING_MAX = 5.0
PADDING_DEFAULT = 0.2

VAD_SAMPLE_RATE = 16000
VAD_WINDOW_SIZE = 512 # samples, equivalent to 32ms at 16kHz

# YAMNet (AudioSet classifier) is used to tell speech apart from laughter, screams and moans
YAMNET_MODEL_PATH = os.path.join(BASE_DIR, "assets", "models", "yamnet.tflite")
YAMNET_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/audio_classifier/yamnet/float32/1/yamnet.tflite"
YAMNET_FRAME_SECONDS = 0.975  # Length of one YAMNet frame
YAMNET_HOP_SECONDS = 0.25  # The clip is classified at this stride (several shifted passes)
SOUND_GRID_SECONDS = 0.05  # Resolution used to cut speech intervals
YAMNET_SPEECH_SCORE = 0.5  # A YAMNet frame at or above this Speech score counts as speech for the whisper option

# AudioSet labels of human sounds that are not speech
NON_SPEECH_LABELS = (
    "Laughter", "Baby laughter", "Giggle", "Snicker", "Belly laugh", "Chuckle, chortle",
    "Screaming", "Shout", "Yell", "Bellow", "Whoop", "Battle cry",
    "Moan", "Groan", "Grunt", "Whimper", "Crying, sobbing", "Wail, moan",
    "Sigh", "Gasp", "Breathing", "Panting",
)

# Resource Management
MAX_BEEP_FILE_SIZE_MB = 1.0

# Paths and Remote URLs
VAD_MODEL_PATH = os.path.join(BASE_DIR, "assets", "models", "silero_vad.onnx")
DEFAULT_BEEP_PATH = os.path.join(BASE_DIR, "assets", "audio", "beep_default.wav")

# Fallback download links
VAD_MODEL_URL = "https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx"
BEEP_AUDIO_URL = "https://raw.githubusercontent.com/microsoft/Windows-driver-samples/main/audio/sysvad/APO/ApoTest/beep.wav"

# FFmpeg Command Templates and Filters
# These will be defined later as the implementation progresses
FFMPEG_EXTRACT_AUDIO_TEMPLATE = '''ffmpeg -i "{input_file}" -vn -ar 16000 -ac 1 "{output_file}"'''

FFMPEG_MUTED_FILTER_STRING = "volume=0"
VOLUME_MUTE_FILTER_TEMPLATE = "volume=enable=\'between(t,{start},{end})\':volume=0"

