"""Sentence segmentation for Stage 2 pipeline.

Supports multiple languages with rule-based and ML-based approaches.
"""
import re
from dataclasses import dataclass
from typing import Optional

try:
    import nltk
    from nltk.tokenize import sent_tokenize
    NLTK_AVAILABLE = True
except ImportError:
    NLTK_AVAILABLE = False

try:
    from pysbd import Segmenter
    PYSBD_AVAILABLE = True
except ImportError:
    PYSBD_AVAILABLE = False


@dataclass
class Sentence:
    """A sentence with metadata."""
    text: str
    start_char: int
    end_char: int
    index: int
    language: str
    confidence: float = 1.0


# Language codes mapping
LANGUAGE_MAP = {
    "en": "english",
    "eng": "english",
    "kin": "kinyarwanda",
    "ara": "arabic",
    "ar": "arabic",
    "fr": "french",
    "es": "spanish",
    "de": "german",
    "pt": "portuguese",
    "it": "italian",
    "nl": "dutch",
    "ru": "russian",
    "zh": "chinese",
    "ja": "japanese",
    "ko": "korean",
}


# Abbreviations that should not end sentences
ENGLISH_ABBREVIATIONS = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st",
    "vs", "etc", "e.g", "i.e", "cf", "approx",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug",
    "sep", "sept", "oct", "nov", "dec",
    "mon", "tue", "wed", "thu", "fri", "sat", "sun",
    "am", "pm", "a.m", "p.m",
    "ph.d", "m.d", "b.a", "m.a", "b.s", "m.s",
    "inc", "ltd", "corp", "co", "llc",
    "gov", "rep", "sen", "rev", "hon",
    "vol", "no", "pp", "ch", "fig", "eq",
}

KINYARWANDA_ABBREVIATIONS = {
    "bwana", "umukuru", "dokoteri", "porofeseri",
    "nk", "by", "kuri", "cyangwa", "benshi",
}

ARABIC_ABBREVIATIONS = {
    "ص", "م", "هـ", "مـ", "ق", "صـ", "مـ",
    "د", "دكت", "أستاذ", "بروفسور",
}


def get_language_name(code: str) -> str:
    """Get NLTK language name from code."""
    return LANGUAGE_MAP.get(code.lower(), "english")


def _nltk_segment(text: str, language: str) -> list[str]:
    """Segment using NLTK."""
    if not NLTK_AVAILABLE:
        return []
    try:
        lang_name = get_language_name(language)
        return sent_tokenize(text, language=lang_name)
    except Exception:
        return []


def _pysbd_segment(text: str, language: str) -> list[str]:
    """Segment using pysbd (rule-based, works for many languages)."""
    if not PYSBD_AVAILABLE:
        return []
    try:
        lang_code = language.lower()[:2]
        segmenter = Segmenter(language=lang_code, clean=False)
        sentences = segmenter.segment(text)
        return [
            sentence.strip()
            for sentence in sentences
            if sentence.strip()
        ]
    except Exception:
        return []


def _regex_segment(text: str, language: str) -> list[str]:
    """Fallback regex-based segmentation."""
    lang = language.lower()
    if lang in ("zh", "ja", "ko"):
        # Asian sentence-ending punctuation:
        # 。 (U+3002), ！ (U+FF01), ？ (U+FF1F), … (U+2026)
        pattern = r"([.!?\u3002\uFF01\uFF1F\u2026]+)"
    elif lang in ("ar", "ara"):
        pattern = r"([.!?\u061F\u061B]+)"
    else:
        pattern = r"([.!?]+)"

    parts = re.split(pattern, text)
    sentences = []
    for i in range(0, len(parts) - 1, 2):
        sentence = parts[i]
        if i + 1 < len(parts):
            sentence += parts[i + 1]
        sentence = sentence.strip()
        if sentence:
            sentences.append(sentence)

    # Handle case where text doesn't end with punctuation
    if len(parts) % 2 == 1:
        last = parts[-1].strip()
        if last:
            sentences.append(last)

    return sentences


def _merge_dotted_abbreviation_fragments(
    sentences: list[str],
    language: str,
) -> list[str]:
    """Repair abbreviations split into multiple tokenizer sentences."""
    if language.lower() not in ("en", "eng"):
        return sentences

    result = []
    i = 0
    while i < len(sentences):
        current = sentences[i]

        # Example:
        # "Dr. Smith went to the U." + "S." + "He saw Mr. Jones."
        #
        # Merge the "U." + "S." fragments first.
        while (
            i + 1 < len(sentences)
            and re.search(r"\b[A-Za-z]\.$", current.strip())
            and re.fullmatch(r"[A-Za-z]\.", sentences[i + 1].strip())
        ):
            current = current.rstrip() + sentences[i + 1].strip()
            i += 1

        result.append(current)
        i += 1

    return result


def _fix_abbreviations(sentences: list[str], language: str) -> list[str]:
    """Merge sentences incorrectly split at abbreviations."""
    if not sentences:
        return sentences

    sentences = _merge_dotted_abbreviation_fragments(sentences, language)

    abbreviations = ENGLISH_ABBREVIATIONS
    if language.lower() in ("kin", "kinyarwanda"):
        abbreviations = KINYARWANDA_ABBREVIATIONS
    elif language.lower() in ("ar", "ara"):
        abbreviations = ARABIC_ABBREVIATIONS

    merged = []
    i = 0
    while i < len(sentences):
        current = sentences[i]
        # Check if current ends with an abbreviation
        words = current.strip().split()
        if words and i + 1 < len(sentences):
            last_word = words[-1].rstrip(".!?").lower()
            if last_word in abbreviations:
                # Merge with next sentence
                merged.append(current + " " + sentences[i + 1])
                i += 2
                continue
        merged.append(current)
        i += 1

    return merged


def segment_sentences(
    text: str,
    language: str = "en",
    method: str = "auto",
) -> list[str]:
    """Segment text into sentences.

    Args:
        text: Input text
        language: Language code (e.g., "en", "kin", "ara")
        method: Segmentation method - "auto", "nltk", "pysbd", "regex"

    Returns:
        List of sentence strings
    """
    if not text or not text.strip():
        return []

    # Clean text
    text = text.strip()

    # Try NLTK for languages where its sentence tokenizer is reliable.
    if method == "auto" and language.lower() not in ("ko", "zh", "ja"):
        sentences = _nltk_segment(text, language)
        if sentences:
            return _fix_abbreviations(sentences, language)

    if method == "nltk":
        sentences = _nltk_segment(text, language)
        if sentences:
            return _fix_abbreviations(sentences, language)

    if method == "auto" or method == "pysbd":
        sentences = _pysbd_segment(text, language)
        if sentences:
            return _fix_abbreviations(sentences, language)

    # Fallback to regex
    sentences = _regex_segment(text, language)
    return _fix_abbreviations(sentences, language)


def segment_sentences_with_offsets(
    text: str,
    language: str = "en",
    method: str = "auto",
) -> list[Sentence]:
    """Segment text into sentences with character offsets.

    Args:
        text: Input text
        language: Language code
        method: Segmentation method

    Returns:
        List of Sentence objects with start/end character positions
    """
    sentences_text = segment_sentences(text, language, method)
    sentences = []
    current_pos = 0

    for idx, sent_text in enumerate(sentences_text):
        # Find the sentence in the original text starting from current_pos
        start = text.find(sent_text, current_pos)
        if start == -1:
            # Fallback: approximate
            start = current_pos
        end = start + len(sent_text)

        sentences.append(Sentence(
            text=sent_text,
            start_char=start,
            end_char=end,
            index=idx,
            language=language,
        ))
        current_pos = end

    return sentences


def split_long_sentence(
    sentence: str,
    max_length: int = 500,
    language: str = "en",
) -> list[str]:
    """Split a sentence that's too long for TTS.

    Splits at conjunctions, commas, or other natural boundaries.
    """
    if len(sentence) <= max_length:
        return [sentence]

    # Try to split at conjunctions
    conjunctions = [
        ", and ", ", but ", ", or ", ", so ", ", yet ",
        "; ", ";", "، ", "、", "。",
    ]

    for conj in conjunctions:
        if conj in sentence:
            parts = sentence.split(conj)
            result = []
            for i, part in enumerate(parts):
                if i > 0:
                    part = conj.strip() + part
                if len(part) > max_length:
                    # Recursively split
                    result.extend(split_long_sentence(part, max_length, language))
                else:
                    result.append(part)
            return result

    # Fallback: split into chunks that are guaranteed to fit.
    result = []
    remaining = sentence.strip()
    while len(remaining) > max_length:
        split_point = remaining.rfind(" ", 0, max_length + 1)
        if split_point <= 0:
            split_point = max_length
        result.append(remaining[:split_point].strip())
        remaining = remaining[split_point:].strip()
    if remaining:
        result.append(remaining)
    return result


def merge_short_sentences(
    sentences: list[str],
    min_length: int = 10,
    max_length: int = 500,
) -> list[str]:
    """Merge very short sentences and split very long ones."""
    if not sentences:
        return []

    merged = []
    buffer = ""

    for sent in sentences:
        buffer += (" " if buffer else "") + sent

        if len(buffer) >= min_length:
            if len(buffer) > max_length:
                # Split long buffer
                parts = split_long_sentence(buffer, max_length)
                merged.extend(parts[:-1])
                buffer = parts[-1]
            else:
                merged.append(buffer)
                buffer = ""

    if buffer:
        if merged and len(buffer) < min_length:
            merged[-1] += " " + buffer
        else:
            merged.append(buffer)

    return merged


def prepare_for_tts(
    text: str,
    language: str = "en",
    max_sentence_length: int = 500,
    min_sentence_length: int = 10,
) -> list[str]:
    """Full pipeline to prepare text for TTS.

    Segments, cleans, merges short sentences, splits long ones.
    """
    from app.stage2.normalize import normalize_for_tts

    # Normalize
    text = normalize_for_tts(text, language)

    # Segment
    sentences = segment_sentences(text, language)

    # Merge short, split long
    sentences = merge_short_sentences(
        sentences,
        min_length=min_sentence_length,
        max_length=max_sentence_length,
    )

    return sentences