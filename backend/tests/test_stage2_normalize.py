"""Tests for Stage 2 text normalization."""

from app.stage2.normalize import (
    normalize_unicode,
    normalize_quotes,
    normalize_dashes,
    normalize_ellipsis,
    normalize_spaces,
    normalize_linebreaks,
    strip_control_chars,
    normalize_for_tts,
    remove_document_page_markers,
    remove_leading_format_markers,
    normalize_for_translation,
    clean_ocr_artifacts,
    normalize_text,
)


def test_normalize_unicode():
    # Test NFC normalization
    text = "cafe\u0301"  # cafe + combining acute
    assert normalize_unicode(text, "NFC") == "café"

    # Test NFD normalization
    text = "café"
    assert normalize_unicode(text, "NFD") == "cafe\u0301"


def test_normalize_quotes():
    text = "\u201cHello\u201d and \u2018world\u2019"
    result = normalize_quotes(text)
    assert result == '"Hello" and \'world\''


def test_normalize_dashes():
    text = "one\u2013two\u2014three\u2212four"
    result = normalize_dashes(text)
    assert result == "one-two-three-four"


def test_normalize_ellipsis():
    text = "Hello\u2026 world"
    result = normalize_ellipsis(text)
    assert result == "Hello... world"


def test_normalize_spaces():
    text = "Hello\u00a0\u2002\u2003world"
    result = normalize_spaces(text)
    assert result == "Hello world"

    # Multiple spaces collapsed
    text = "Hello    world"
    result = normalize_spaces(text)
    assert result == "Hello world"


def test_normalize_linebreaks():
    text = "Line 1\r\nLine 2\rLine 3\n\n\nLine 4"
    result = normalize_linebreaks(text)
    assert result == "Line 1\nLine 2\nLine 3\n\nLine 4"


def test_strip_control_chars():
    text = "Hello\x00\x01\x02world"
    result = strip_control_chars(text)
    assert result == "Helloworld"

    # Tab and newline preserved
    text = "Hello\t\nworld"
    result = strip_control_chars(text)
    assert result == "Hello\t\nworld"


def test_normalize_for_tts_english():
    text = "Dr. Smith went to the U.S. at 5 p.m."
    result = normalize_for_tts(text, "en")
    assert "Doctor" in result
    assert "U S" in result
    assert "P M" in result


def test_repair_linebreak_hyphenation():
    text = "Basa- ngamo umusa- ruro kuha-\ngera."
    result = normalize_for_tts(text, language="kin")
    assert "Basangamo" in result
    assert "umusaruro" in result
    assert "kuhagera" in result
    assert "Basa- ngamo" not in result
    assert "kuha-\ngera" not in result


def test_normalize_for_tts_removes_document_page_markers():
    first = normalize_for_tts(
        "Document 53 hashushanyijeho...",
        language="kin",
    )
    second = normalize_for_tts(
        "Document 118 Barangije...",
        language="kin",
    )

    assert first == "hashushanyijeho..."
    assert second == "Barangije..."


def test_remove_document_page_markers():
    assert (
        remove_document_page_markers(
            "Document 53 hashushanyijeho utubara."
        )
        == "hashushanyijeho utubara."
    )
    assert (
        remove_document_page_markers(
            "Document 118 Barangije kunywa ikawa."
        )
        == "Barangije kunywa ikawa."
    )


def test_remove_leading_format_markers():
    text = (
        "* Kwa Zikuriza ni nkaho baraye bicaye.\n"
        "\" Umbabarire, sinakubajije."
    )
    result = remove_leading_format_markers(text)
    assert result == (
        "Kwa Zikuriza ni nkaho baraye bicaye.\n"
        "Umbabarire, sinakubajije."
    )


def test_normalize_for_tts_arabic():
    text = "مرحبا\u061b كيف\u061f أنت\u060c بخير\u066f"
    result = normalize_for_tts(text, "ara")
    assert "؛" not in result  # Arabic semicolon normalized
    assert "؟" not in result  # Arabic question mark normalized
    assert "،" not in result  # Arabic comma normalized


def test_normalize_for_translation():
    text = "  Hello   world  \n\n\n  "
    result = normalize_for_translation(text, "en")
    assert result == "Hello world"


def test_clean_ocr_artifacts():
    text = "Th1s 1s | OCR t3xt with 0 errors"
    result = clean_ocr_artifacts(text)
    assert "This is I OCR text with O errors" in result


def test_normalize_text_general():
    text = "  Hello\u2014world\u2026  "
    result = normalize_text(text, target="general")
    assert result == "Hello-world..."


def test_normalize_text_tts():
    text = "Dr. Smith"
    result = normalize_text(text, target="tts", language="en")
    assert "Doctor" in result


def test_normalize_text_translation():
    text = "  Hello   world  "
    result = normalize_text(text, target="translation")
    assert result == "Hello world"


def test_normalize_text_ocr():
    text = "Th1s |s OCR"
    result = normalize_text(text, target="ocr")
    assert "This is OCR" in result