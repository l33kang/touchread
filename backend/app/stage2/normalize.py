"""Text normalization for Stage 2 pipeline.

Handles Unicode normalization, whitespace cleanup, quote normalization,
and language-specific text preparation for translation and TTS.
"""
import re
import unicodedata
from typing import Optional


# Common unicode normalization forms
NFC = "NFC"
NFD = "NFD"
NFKC = "NFKC"
NFKD = "NFKD"


# Quote normalization maps
SINGLE_QUOTES = {
    "\u2018": "'",  # left single quotation mark
    "\u2019": "'",  # right single quotation mark
    "\u201a": "'",  # single low-9 quotation mark
    "\u201b": "'",  # single high-reversed-9 quotation mark
    "\u2032": "'",  # prime
    "\u2035": "'",  # reversed prime
    "`": "'",       # grave accent
    "\u00b4": "'",  # acute accent
}

DOUBLE_QUOTES = {
    "\u201c": '"',  # left double quotation mark
    "\u201d": '"',  # right double quotation mark
    "\u201e": '"',  # double low-9 quotation mark
    "\u201f": '"',  # double high-reversed-9 quotation mark
    "\u2033": '"',  # double prime
    "\u2036": '"',  # reversed double prime
    "\u00ab": '"',  # left-pointing double angle quotation mark
    "\u00bb": '"',  # right-pointing double angle quotation mark
}


DASHES = {
    "\u2013": "-",  # en dash
    "\u2014": "-",  # em dash
    "\u2015": "-",  # horizontal bar
    "\u2212": "-",  # minus sign
    "\ufe58": "-",  # small em dash
    "\ufe63": "-",  # small hyphen-minus
    "\uff0d": "-",  # fullwidth hyphen-minus
}

ELLIPSIS = {
    "\u2026": "...",  # horizontal ellipsis
    "\u22ef": "...",  # midline horizontal ellipsis
    "\ufe19": "...",  # vertical ellipsis
}

SPACES = {
    "\u00a0": " ",  # no-break space
    "\u1680": " ",  # ogham space mark
    "\u2000": " ",  # en quad
    "\u2001": " ",  # em quad
    "\u2002": " ",  # en space
    "\u2003": " ",  # em space
    "\u2004": " ",  # three-per-em space
    "\u2005": " ",  # four-per-em space
    "\u2006": " ",  # six-per-em space
    "\u2007": " ",  # figure space
    "\u2008": " ",  # punctuation space
    "\u2009": " ",  # thin space
    "\u200a": " ",  # hair space
    "\u202f": " ",  # narrow no-break space
    "\u205f": " ",  # medium mathematical space
    "\u3000": " ",  # ideographic space
    "\ufeff": "",   # zero width no-break space (BOM)
}


def normalize_unicode(text: str, form: str = NFKC) -> str:
    """Apply Unicode normalization."""
    return unicodedata.normalize(form, text)


def normalize_quotes(text: str) -> str:
    """Normalize curly/smart quotes to straight ASCII quotes."""
    for curly, straight in {**SINGLE_QUOTES, **DOUBLE_QUOTES}.items():
        text = text.replace(curly, straight)
    return text


def normalize_dashes(text: str) -> str:
    """Normalize various dash characters to ASCII hyphen."""
    for dash, hyphen in DASHES.items():
        text = text.replace(dash, hyphen)
    return text


def normalize_ellipsis(text: str) -> str:
    """Normalize ellipsis characters to three dots."""
    for ellipsis, dots in ELLIPSIS.items():
        text = text.replace(ellipsis, dots)
    return text


def normalize_spaces(text: str) -> str:
    """Normalize various space characters to regular space."""
    for space, regular in SPACES.items():
        text = text.replace(space, regular)
    # Collapse multiple spaces
    text = re.sub(r"[ \t]+", " ", text)
    return text


def normalize_linebreaks(text: str) -> str:
    """Normalize line endings to \\n and collapse excessive blank lines."""
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse 3+ newlines to 2 (paragraph break)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def strip_control_chars(text: str) -> str:
    """Remove Unicode control characters except tab and newline."""
    # Keep \t (0x09), \n (0x0a), \r (0x0d) - though \r is normalized
    return "".join(
        ch for ch in text
        if unicodedata.category(ch)[0] != "C" or ch in "\t\n"
    )


def repair_linebreak_hyphenation(text: str) -> str:
    """Repair words split by PDF line wrapping.

    Example:
        "Basa- ngamo" -> "Basangamo"
        "umusa- ruro" -> "umusaruro"
        "kuha- gera" -> "kuhagera"
    The repair is limited to a hyphen followed by whitespace and a
    lowercase letter, which avoids changing normal hyphenated words.
    """
    return re.sub(
        r"(?<=[A-Za-zÀ-ÿ])-[ \t\r\n]+(?=[a-zà-ÿ])",
        "",
        text,
    )


def remove_document_page_markers(text: str) -> str:
    """Remove document/page markers produced by PDF extraction.

    Examples:
        "Document 53 hashushanyijeho..." -> "hashushanyijeho..."
        "Document 118 Barangije..." -> "Barangije..."
    """
    return re.sub(
        r"^\s*Document\s+\d+\s*[-:]*\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )


def remove_leading_format_markers(text: str) -> str:
    """Remove non-spoken formatting markers at the beginning of lines."""
    text = re.sub(r"(?m)^[ \t]*\*[ \t]+", "", text)
    text = re.sub(r"(?m)^[ \t]*[\"“][ \t]+", "", text)
    return text


def normalize_for_tts(text: str, language: str = "en") -> str:
    """Normalize text specifically for TTS synthesis.

    Expands abbreviations, handles numbers, normalizes punctuation
    for more natural speech output.
    """
    # Basic Unicode and whitespace normalization
    text = normalize_unicode(text, NFKC)
    text = repair_linebreak_hyphenation(text)
    text = remove_document_page_markers(text)
    text = remove_leading_format_markers(text)
    text = strip_control_chars(text)
    text = normalize_spaces(text)
    text = normalize_linebreaks(text)
    text = normalize_quotes(text)
    text = normalize_dashes(text)
    text = normalize_ellipsis(text)

    # Language-specific expansions
    if language.startswith("en"):
        text = expand_english_abbreviations(text)
        text = normalize_english_numbers(text)
    elif language.startswith("kin"):
        text = expand_kinyarwanda_abbreviations(text)
    elif language.startswith("ar") or language.startswith("ara"):
        text = normalize_arabic_text(text)

    # Final cleanup
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def expand_english_abbreviations(text: str) -> str:
    """Expand common English abbreviations for TTS."""
    abbreviations = {
        r"\bMr\.(?=\s|$)": "Mister",
        r"\bMrs\.(?=\s|$)": "Missus",
        r"\bMs\.(?=\s|$)": "Miss",
        r"\bDr\.(?=\s|$)": "Doctor",
        r"\bProf\.(?=\s|$)": "Professor",
        r"\bSr\.(?=\s|$)": "Senior",
        r"\bJr\.(?=\s|$)": "Junior",
        r"\bSt\.(?=\s|$)": "Saint",
        r"\bvs\.(?=\s|$)": "versus",
        r"\betc\.(?=\s|$)": "etcetera",
        r"\be\.g\.(?=\s|$)": "for example",
        r"\bi\.e\.(?=\s|$)": "that is",
        r"\bcf\.(?=\s|$)": "compare",
        r"\bapprox\.(?=\s|$)": "approximately",
        r"\bJan\.(?=\s|$)": "January",
        r"\bFeb\.(?=\s|$)": "February",
        r"\bMar\.(?=\s|$)": "March",
        r"\bApr\.(?=\s|$)": "April",
        r"\bJun\.(?=\s|$)": "June",
        r"\bJul\.(?=\s|$)": "July",
        r"\bAug\.(?=\s|$)": "August",
        r"\bSep\.(?=\s|$)": "September",
        r"\bSept\.(?=\s|$)": "September",
        r"\bOct\.(?=\s|$)": "October",
        r"\bNov\.(?=\s|$)": "November",
        r"\bDec\.(?=\s|$)": "December",
        r"\bMon\.(?=\s|$)": "Monday",
        r"\bTue\.(?=\s|$)": "Tuesday",
        r"\bWed\.(?=\s|$)": "Wednesday",
        r"\bThu\.(?=\s|$)": "Thursday",
        r"\bFri\.(?=\s|$)": "Friday",
        r"\bSat\.(?=\s|$)": "Saturday",
        r"\bSun\.(?=\s|$)": "Sunday",
        r"\bam\b": "A M",
        r"\bpm\b": "P M",
        r"\ba\.m\.(?=\s|$)": "A M",
        r"\bp\.m\.(?=\s|$)": "P M",
        r"\bAM\b": "A M",
        r"\bPM\b": "P M",
        r"\bU\.S\.(?=\s|$)": "U S",
        r"\bU\.K\.(?=\s|$)": "U K",
        r"\bU\.N\.(?=\s|$)": "U N",
        r"\bPh\.D\.(?=\s|$)": "Ph D",
        r"\bM\.D\.(?=\s|$)": "M D",
        r"\bB\.A\.(?=\s|$)": "B A",
        r"\bM\.A\.(?=\s|$)": "M A",
        r"\bB\.S\.(?=\s|$)": "B S",
        r"\bM\.S\.(?=\s|$)": "M S",
    }

    for pattern, replacement in abbreviations.items():
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    return text


def normalize_english_numbers(text: str) -> str:
    """Normalize numbers for English TTS (basic version)."""
    # This is a simplified version - a full implementation would use
    # a library like num2words
    return text


def expand_kinyarwanda_abbreviations(text: str) -> str:
    """Expand common Kinyarwanda abbreviations."""
    abbreviations = {
        r"\bBwana\b": "Bwana",
        r"\bUmukuru\b": "Umukuru",
        r"\bDr\.\b": "Dokoteri",
        r"\bProf\.\b": "Porofeseri",
    }
    for pattern, replacement in abbreviations.items():
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def normalize_arabic_text(text: str) -> str:
    """Normalize Arabic text for TTS."""
    # Normalize Arabic-Indic digits to Western digits
    arabic_digits = {
        "\u0660": "0", "\u0661": "1", "\u0662": "2", "\u0663": "3",
        "\u0664": "4", "\u0665": "5", "\u0666": "6", "\u0667": "7",
        "\u0668": "8", "\u0669": "9",
        "\u06f0": "0", "\u06f1": "1", "\u06f2": "2", "\u06f3": "3",
        "\u06f4": "4", "\u06f5": "5", "\u06f6": "6", "\u06f7": "7",
        "\u06f8": "8", "\u06f9": "9",
    }
    for ad, wd in arabic_digits.items():
        text = text.replace(ad, wd)

    # Normalize Arabic punctuation
    text = text.replace("\u061b", ";")  # Arabic semicolon
    text = text.replace("\u061f", "?")  # Arabic question mark
    text = text.replace("\u060c", ",")  # Arabic comma

    return text


def normalize_for_translation(text: str, source_lang: str = "en") -> str:
    """Normalize text for machine translation.

    More conservative than TTS normalization - preserves structure
    that MT models expect.
    """
    text = normalize_unicode(text, NFKC)
    text = strip_control_chars(text)
    text = normalize_spaces(text)
    text = normalize_linebreaks(text)
    # Keep quotes and dashes as-is for translation models
    return text.strip()


def clean_ocr_artifacts(text: str) -> str:
    """Clean common OCR artifacts from extracted text."""
    # A bar before lowercase letters is usually a lowercase i ("|s" -> "is").
    text = re.sub(r"(?<!\w)\|(?=[a-z])", "i", text)
    # Remove isolated single characters that are likely OCR noise
    text = re.sub(r"\b[A-Za-z]\b(?!\w)", "", text)
    # Fix common OCR character substitutions.
    # Digits inside words are interpreted as letter substitutions.
    text = re.sub(r"(?<=\w)1(?=\w)", "i", text)
    text = re.sub(r"(?<=\w)3(?=\w)", "e", text)
    text = re.sub(r"(?<=\w)0(?=\w)", "o", text)
    # A leading 1 before a single letter is usually a lowercase i ("1s" -> "is").
    text = re.sub(r"(?<!\w)1(?=[a-z]\b)", "i", text)
    # Standalone OCR symbols.
    text = re.sub(r"(?<!\w)\|(?!\w)", "I", text)
    text = re.sub(r"\b0\b", "O", text)
    # Remove excessive punctuation repetition
    text = re.sub(r"([.!?])\1{2,}", r"\1\1", text)
    # Clean up spacing around punctuation
    text = re.sub(r"\s+([.!?,:;])", r"\1", text)
    text = re.sub(r"([.!?,:;])(\w)", r"\1 \2", text)
    return text.strip()


def normalize_text(
    text: str,
    target: str = "general",
    language: str = "en",
) -> str:
    """Main normalization function.

    Args:
        text: Input text to normalize
        target: Target use case - "general", "tts", "translation", "ocr"
        language: Language code (e.g., "en", "kin", "ara")

    Returns:
        Normalized text string
    """
    if target == "tts":
        return normalize_for_tts(text, language)
    elif target == "translation":
        return normalize_for_translation(text, language)
    elif target == "ocr":
        text = clean_ocr_artifacts(text)
        return normalize_for_translation(text, language)
    else:
        # General normalization
        text = normalize_unicode(text, NFKC)
        text = strip_control_chars(text)
        text = normalize_spaces(text)
        text = normalize_linebreaks(text)
        text = normalize_quotes(text)
        text = normalize_dashes(text)
        text = normalize_ellipsis(text)
        return text.strip()