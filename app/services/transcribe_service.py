# Author: Banh Vinh (@apacheservices68)
"""Auto caption: speech in a video to timed subtitle lines with faster-whisper (PhoWhisper). No Qt in this module."""
import os

from app.core import problems, user_cache
from app.core.i18n import _
from app.services.subtitle_service import MIN_DURATION, SubtitleLine, SubtitleWord

MODEL_NAME = "phowhisper-medium-int8"  # 12092026 vinai/PhoWhisper-medium converted by scripts/convert_phowhisper.sh
MODEL_FILES = ("model.bin", "config.json", "tokenizer.json")
LANGUAGE = "vi"  # PhoWhisper is trained for Vietnamese only
MAX_LINE_CHARS = 32  # short lines read well on a portrait video
MAX_LINE_SECONDS = 4.0
MAX_WORD_GAP = 0.7  # a longer silence starts a new line
SENTENCE_END = (".", "?", "!", "…")
SAMPLE_RATE = 16000
FRAME_SECONDS = 0.02
SPEECH_BRIDGE = 0.2  # a silence shorter than this does not split a stretch of speech
MIN_SPEECH = 0.06  # a louder blip shorter than this is noise
MIN_WORD = 0.06
MAX_WORDS_PER_SECOND = 8.0  # Vietnamese speech is about 4-6 syllables a second; more is the model making words up
NO_SPEECH_PROB = 0.6  # Whisper's own thresholds for "this segment is not speech"
LOW_LOGPROB = -1.0


class TranscribeCancelled(Exception):
    pass


def no_speech_message() -> str:
    return _("No speech was found in this video.")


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
    return _without_overlaps([line for line in lines if not _too_fast(line)])


def _too_fast(line: SubtitleLine) -> bool:
    """12092026 A line with more words than anyone can say in its time is a hallucination (often at the very end)."""
    return len(line.words) / max(line.end - line.start, MIN_DURATION) > MAX_WORDS_PER_SECOND


def _without_overlaps(lines: list) -> list:
    """A line never runs into the next one (the end is cut back to the next start)."""
    result = []
    for index, line in enumerate(lines):
        if index + 1 < len(lines) and line.end > lines[index + 1].start:
            line.end = max(line.start + MIN_DURATION, lines[index + 1].start)
        result.append(line)
    return result


def speech_spans(audio, sample_rate: int = SAMPLE_RATE) -> list:
    """
    12092026 Where there is sound, as [(start, end)] in seconds, from the loudness of the audio. Whisper's word times
    often run into the silence around a word, so they are trimmed to these spans afterwards.
    """
    import numpy as np

    frame = max(1, int(sample_rate * FRAME_SECONDS))
    count = len(audio) // frame
    if count < 2:
        return []
    levels = np.sqrt(np.mean(np.square(audio[:count * frame].reshape(count, frame)), axis=1))
    loud = float(np.percentile(levels, 99))
    quiet = float(np.percentile(levels, 25))
    if loud <= 0:
        return []
    active = levels > max(loud * 0.06, quiet * 3.0)
    spans, start = [], None
    for index, flag in enumerate(list(active) + [False]):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            spans.append([start * FRAME_SECONDS, index * FRAME_SECONDS])
            start = None
    merged = []
    for span in spans:
        if merged and span[0] - merged[-1][1] < SPEECH_BRIDGE:
            merged[-1][1] = span[1]
        else:
            merged.append(span)
    return [(a, b) for a, b in merged if b - a >= MIN_SPEECH]


def trim_words(words: list, spans: list) -> list:
    """
    12092026 Pull each word's start and end into the sound it overlaps, so a word does not start in the silence
    before it or stay lit through the silence after it. A word that touches no sound is left as it is.
    """
    result, previous_end = [], 0.0
    for word in words:
        inside = [(max(a, word.start), min(b, word.end)) for a, b in spans if a < word.end and b > word.start]
        start, end = (inside[0][0], inside[-1][1]) if inside else (word.start, word.end)
        start = max(start, previous_end) if previous_end <= end else start
        end = max(end, start + MIN_WORD)
        result.append(SubtitleWord(start, end, word.text))
        previous_end = end
    return result


def _cuda_available() -> bool:
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception as error:  # a missing driver or library: the CPU does it
        problems.note("No GPU for speech", error)
        return False


def _collect_words(video_path, model_path, device, on_progress, is_cancelled, hint="") -> list:
    from faster_whisper import WhisperModel  # heavy import: only when Auto caption is used

    compute_type = "int8_float16" if device == "cuda" else "int8"
    model = WhisperModel(model_path, device=device, compute_type=compute_type,
                         cpu_threads=min(8, os.cpu_count() or 4))
    from faster_whisper.audio import decode_audio

    audio = decode_audio(video_path, sampling_rate=SAMPLE_RATE)
    segments, info = model.transcribe(
        audio, language=LANGUAGE, word_timestamps=True, beam_size=5,
        condition_on_previous_text=False, hotwords=hint.strip() or None, vad_filter=True, vad_parameters={"min_silence_duration_ms": 300})
    words = []
    for segment in segments:
        if is_cancelled():
            raise TranscribeCancelled()
        if segment.no_speech_prob > NO_SPEECH_PROB and segment.avg_logprob < LOW_LOGPROB:
            continue  # the model itself doubts there is speech here
        for word in segment.words or []:
            words.append(SubtitleWord(float(word.start), float(word.end), word.word))
        if info.duration > 0:
            on_progress(min(99, int(segment.end / info.duration * 100)))
    return trim_words(words, speech_spans(audio))


def transcribe(video_path: str, model_path: str = "", on_progress=lambda percent: None, on_log=lambda text: None,
               is_cancelled=lambda: False, hint: str = "") -> list:
    """
    Subtitle lines (with word times) for the speech in a video. The GPU is tried first, then the CPU.
    `hint` is optional text (names, rare words) that helps the model spell them right.
    """
    model_path = model_path or default_model_dir()
    if not is_model_ready(model_path):
        raise FileNotFoundError(_("The speech model is missing: {path}").format(path=model_path))
    devices = ["cuda", "cpu"] if _cuda_available() else ["cpu"]
    for index, device in enumerate(devices):
        on_log(_("Recognizing speech on: {device}").format(device=device.upper()))
        try:
            words = _collect_words(video_path, model_path, device, on_progress, is_cancelled, hint)
            break
        except TranscribeCancelled:
            raise
        except Exception as error:
            if index + 1 >= len(devices):
                raise
            on_log(_("The GPU failed ({error}), trying the CPU instead...").format(error=error))
    return group_words(words)
