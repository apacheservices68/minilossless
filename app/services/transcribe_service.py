# Author: Banh Vinh (@apacheservices68)
"""Auto caption: speech in a video to timed subtitle lines with faster-whisper (PhoWhisper). No Qt in this module."""
import os

from app.core import user_cache
from app.core.i18n import _
from app.services.subtitle_service import MIN_DURATION, SubtitleLine, SubtitleWord

MODEL_NAME = "phowhisper-medium-int8"  # 12092026 vinai/PhoWhisper-medium converted by scripts/convert_phowhisper.sh
MODEL_FILES = ("model.bin", "config.json", "tokenizer.json")
LANGUAGE = "vi"  # PhoWhisper is trained for Vietnamese only
MAX_LINE_CHARS = 32  # short lines read well on a portrait video
MAX_LINE_SECONDS = 4.0
MAX_WORD_GAP = 0.7  # a longer silence starts a new line
SENTENCE_END = (".", "?", "!", "…")


class TranscribeCancelled(Exception):
    pass


def models_dir() -> str:
    return os.path.join(user_cache.cache_dir(), "models")


def default_model_dir() -> str:
    return os.path.join(models_dir(), MODEL_NAME)


def is_model_ready(path: str = "") -> bool:
    path = path or default_model_dir()
    return all(os.path.isfile(os.path.join(path, name)) for name in MODEL_FILES)


def group_words(words: list, max_chars: int = MAX_LINE_CHARS, max_seconds: float = MAX_LINE_SECONDS,
                max_gap: float = MAX_WORD_GAP) -> list:
    """
    Words (SubtitleWord) to subtitle lines. A line ends at a sentence end, a long silence, or when the next word
    would make it too long or too slow to read. Every line keeps its own word times for the word highlight.
    """
    lines, current = [], []

    def flush():
        if current:
            start = current[0].start
            end = max(current[-1].end, start + MIN_DURATION)
            text = " ".join(word.text for word in current)
            lines.append(SubtitleLine(start, end, text, tuple(current)))
            current.clear()

    for word in words:
        text = word.text.strip()
        if not text:
            continue
        word = SubtitleWord(word.start, max(word.end, word.start), text)
        if current:
            chars = len(" ".join(item.text for item in current)) + 1 + len(text)
            if (chars > max_chars or word.end - current[0].start > max_seconds
                    or word.start - current[-1].end > max_gap or current[-1].text.endswith(SENTENCE_END)):
                flush()
        current.append(word)
    flush()
    return _without_overlaps(lines)


def _without_overlaps(lines: list) -> list:
    """A line never runs into the next one (the end is cut back to the next start)."""
    result = []
    for index, line in enumerate(lines):
        if index + 1 < len(lines) and line.end > lines[index + 1].start:
            line.end = max(line.start + MIN_DURATION, lines[index + 1].start)
        result.append(line)
    return result


def _cuda_available() -> bool:
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def _collect_words(video_path, model_path, device, on_progress, is_cancelled) -> list:
    from faster_whisper import WhisperModel  # heavy import: only when Auto caption is used

    compute_type = "int8_float16" if device == "cuda" else "int8"
    model = WhisperModel(model_path, device=device, compute_type=compute_type,
                         cpu_threads=min(8, os.cpu_count() or 4))
    segments, info = model.transcribe(
        video_path, language=LANGUAGE, word_timestamps=True, beam_size=5,
        condition_on_previous_text=False, vad_filter=True, vad_parameters={"min_silence_duration_ms": 300})
    words = []
    for segment in segments:
        if is_cancelled():
            raise TranscribeCancelled()
        for word in segment.words or []:
            words.append(SubtitleWord(float(word.start), float(word.end), word.word))
        if info.duration > 0:
            on_progress(min(99, int(segment.end / info.duration * 100)))
    return words


def transcribe(video_path: str, model_path: str = "", on_progress=lambda percent: None, on_log=lambda text: None,
               is_cancelled=lambda: False) -> list:
    """Subtitle lines (with word times) for the speech in a video. The GPU is tried first, then the CPU."""
    model_path = model_path or default_model_dir()
    if not is_model_ready(model_path):
        raise FileNotFoundError(_("The speech model is missing: {path}").format(path=model_path))
    devices = ["cuda", "cpu"] if _cuda_available() else ["cpu"]
    for index, device in enumerate(devices):
        on_log(_("Recognizing speech on: {device}").format(device=device.upper()))
        try:
            words = _collect_words(video_path, model_path, device, on_progress, is_cancelled)
            break
        except TranscribeCancelled:
            raise
        except Exception as error:
            if index + 1 >= len(devices):
                raise
            on_log(_("The GPU failed ({error}), trying the CPU instead...").format(error=error))
    return group_words(words)
