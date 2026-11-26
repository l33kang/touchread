"""Timing estimation for TTS synthesis.

Estimates speech duration from text for synchronization and UI purposes.
"""
import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class TimingEstimate:
    """Timing estimate for a text segment."""
    text: str
    char_count: int
    word_count: int
    estimated_seconds: float
    estimated_ms: int
    language: str
    wpm: float  # words per minute
    cps: float  # characters per second


# Default speaking rates (words per minute)
DEFAULT_WPM = {
    "en": 150,
    "eng": 150,
    "kin": 130,  # Kinyarwanda typically slower
    "ara": 140,  # Arabic
    "ar": 140,
    "fr": 160,
    "es": 170,
    "de": 140,
    "pt": 150,
    "it": 150,
    "nl": 150,
    "ru": 130,
    "zh": 200,  # Chinese characters per minute
    "ja": 300,  # Japanese morae per minute
    "ko": 250,
}

# Characters per second estimates
DEFAULT_CPS = {
    "en": 15,
    "eng": 15,
    "kin": 12,
    "ara": 13,
    "ar": 13,
    "fr": 16,
    "es": 18,
    "de": 14,
    "pt": 15,
    "it": 15,
    "nl": 15,
    "ru": 13,
    "zh": 8,   # Chinese characters
    "ja": 12,  # Japanese
    "ko": 10,
}

# Pause durations (seconds)
PAUSE_COMMA = 0.15
PAUSE_SEMICOLON = 0.25
PAUSE_COLON = 0.2
PAUSE_PERIOD = 0.4
PAUSE_QUESTION = 0.4
PAUSE_EXCLAMATION = 0.35
PAUSE_ELLIPSIS = 0.6
PAUSE_PARAGRAPH = 0.8


def get_wpm(language: str, rate: Optional[float] = None) -> float:
    """Get words per minute for a language."""
    if rate is not None:
        return rate
    return DEFAULT_WPM.get(language.lower(), 150)


def get_cps(language: str) -> float:
    """Get characters per second for a language."""
    return DEFAULT_CPS.get(language.lower(), 15)


def count_words(text: str, language: str = "en") -> int:
    """Count words in text."""
    if language.lower() in ("zh", "ja", "ko"):
        # For CJK, count characters as "words" for estimation
        return len(re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", text))
    # Standard word count
    return len(text.split())


def count_chars(text: str) -> int:
    """Count characters (excluding whitespace)."""
    return len(re.sub(r"\s+", "", text))


def estimate_from_words(word_count: int, wpm: float) -> float:
    """Estimate seconds from word count and WPM."""
    return (word_count / wpm) * 60


def estimate_from_chars(char_count: int, cps: float) -> float:
    """Estimate seconds from character count and CPS."""
    return char_count / cps


def estimate_pauses(text: str) -> float:
    """Estimate pause time from punctuation."""
    pause_time = 0.0

    # Count punctuation marks
    pause_time += text.count(",") * PAUSE_COMMA
    pause_time += text.count(";") * PAUSE_SEMICOLON
    pause_time += text.count(":") * PAUSE_COLON
    pause_time += text.count(".") * PAUSE_PERIOD
    pause_time += text.count("?") * PAUSE_QUESTION
    pause_time += text.count("!") * PAUSE_EXCLAMATION
    pause_time += text.count("...") * PAUSE_ELLIPSIS
    pause_time += text.count("\u2026") * PAUSE_ELLIPSIS  # Unicode ellipsis
    pause_time += text.count("\n\n") * PAUSE_PARAGRAPH

    return pause_time


def estimate_timing(
    text: str,
    language: str = "en",
    wpm: Optional[float] = None,
    include_pauses: bool = True,
) -> TimingEstimate:
    """Estimate speech timing for text.

    Args:
        text: Input text
        language: Language code
        wpm: Override words per minute (None = use default for language)
        include_pauses: Whether to add pause estimates

    Returns:
        TimingEstimate with duration estimates
    """
    lang = language.lower()
    actual_wpm = get_wpm(lang, wpm)
    actual_cps = get_cps(lang)

    word_count = count_words(text, lang)
    char_count = count_chars(text)

    # Base estimate from words (more accurate for most languages)
    word_estimate = estimate_from_words(word_count, actual_wpm)
    # Cross-check with characters
    char_estimate = estimate_from_chars(char_count, actual_cps)

    # Use word-based for alphabetic, char-based for CJK
    if lang in ("zh", "ja", "ko"):
        base_seconds = char_estimate
    else:
        base_seconds = word_estimate

    # Add pauses
    pause_seconds = estimate_pauses(text) if include_pauses else 0.0

    total_seconds = base_seconds + pause_seconds

    return TimingEstimate(
        text=text[:100] + ("..." if len(text) > 100 else ""),
        char_count=char_count,
        word_count=word_count,
        estimated_seconds=total_seconds,
        estimated_ms=int(total_seconds * 1000),
        language=language,
        wpm=actual_wpm,
        cps=actual_cps,
    )


def estimate_timing_per_sentence(
    sentences: list[str],
    language: str = "en",
    wpm: Optional[float] = None,
) -> list[TimingEstimate]:
    """Estimate timing for each sentence individually."""
    return [estimate_timing(s, language, wpm) for s in sentences]


def estimate_total_timing(
    sentences: list[str],
    language: str = "en",
    wpm: Optional[float] = None,
    inter_sentence_pause: float = 0.2,
) -> TimingEstimate:
    """Estimate total timing for a list of sentences."""
    total_text = " ".join(sentences)
    estimate = estimate_timing(total_text, language, wpm)

    # Add inter-sentence pauses
    if len(sentences) > 1:
        estimate.estimated_seconds += (len(sentences) - 1) * inter_sentence_pause
        estimate.estimated_ms = int(estimate.estimated_seconds * 1000)

    return estimate


def create_timing_map(
    sentences: list[str],
    language: str = "en",
    wpm: Optional[float] = None,
) -> list[dict]:
    """Create a timing map for synchronization.

    Returns list of dicts with:
    - sentence_index
    - text
    - start_ms
    - end_ms
    - duration_ms
    """
    estimates = estimate_timing_per_sentence(sentences, language, wpm)
    timing_map = []
    current_ms = 0

    for i, est in enumerate(estimates):
        timing_map.append({
            "sentence_index": i,
            "text": sentences[i],
            "start_ms": current_ms,
            "end_ms": current_ms + est.estimated_ms,
            "duration_ms": est.estimated_ms,
            "word_count": est.word_count,
        })
        current_ms += est.estimated_ms
        # Add small inter-sentence gap
        current_ms += 200

    return timing_map


def format_duration(seconds: float) -> str:
    """Format duration as human-readable string."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)

    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}.{ms:03d}s"


def calculate_optimal_chunk_size(
    max_duration_seconds: float,
    language: str = "en",
    wpm: Optional[float] = None,
) -> int:
    """Calculate optimal character count for a chunk of target duration."""
    lang = language.lower()
    actual_wpm = get_wpm(lang, wpm)
    actual_cps = get_cps(lang)

    if lang in ("zh", "ja", "ko"):
        return int(max_duration_seconds * actual_cps)
    else:
        words = max_duration_seconds * actual_wpm / 60
        # Average word length ~5 chars + space
        return int(words * 6)