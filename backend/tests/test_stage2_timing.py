"""Tests for Stage 2 timing estimation."""

from app.stage2.timing import (
    estimate_timing,
    estimate_timing_per_sentence,
    estimate_total_timing,
    create_timing_map,
    format_duration,
    calculate_optimal_chunk_size,
    get_wpm,
    get_cps,
    count_words,
    count_chars,
)


def test_get_wpm():
    assert get_wpm("en") == 150
    assert get_wpm("kin") == 130
    assert get_wpm("ara") == 140
    assert get_wpm("en", rate=200) == 200


def test_get_cps():
    assert get_cps("en") == 15
    assert get_cps("zh") == 8


def test_count_words_english():
    assert count_words("Hello world", "en") == 2
    assert count_words("  Multiple   spaces  ", "en") == 2


def test_count_words_cjk():
    # For CJK, counts characters
    assert count_words("你好世界", "zh") == 4
    assert count_words("こんにちは", "ja") == 5


def test_count_chars():
    assert count_chars("Hello world") == 10
    assert count_chars("  Hello  world  ") == 10


def test_estimate_timing_english():
    text = "Hello world. This is a test sentence."
    estimate = estimate_timing(text, "en")
    assert estimate.language == "en"
    assert estimate.word_count == 8
    assert estimate.estimated_seconds > 0
    assert estimate.estimated_ms == int(estimate.estimated_seconds * 1000)


def test_estimate_timing_with_custom_wpm():
    text = "Hello world."
    estimate = estimate_timing(text, "en", wpm=300)
    assert estimate.wpm == 300
    assert estimate.estimated_seconds < 1.0


def test_estimate_timing_chinese():
    text = "你好世界。这是测试。"
    estimate = estimate_timing(text, "zh")
    assert estimate.language == "zh"
    assert estimate.estimated_seconds > 0


def test_estimate_timing_per_sentence():
    sentences = ["Hello.", "How are you?", "I am fine."]
    estimates = estimate_timing_per_sentence(sentences, "en")
    assert len(estimates) == 3
    assert all(e.estimated_seconds > 0 for e in estimates)


def test_estimate_total_timing():
    sentences = ["Hello.", "How are you?", "I am fine."]
    estimate = estimate_total_timing(sentences, "en")
    assert estimate.estimated_seconds > 0
    # Should include inter-sentence pauses
    single = estimate_timing("Hello. How are you? I am fine.", "en")
    assert estimate.estimated_seconds >= single.estimated_seconds


def test_create_timing_map():
    sentences = ["Hello.", "How are you?", "I am fine."]
    timing_map = create_timing_map(sentences, "en")
    assert len(timing_map) == 3
    assert timing_map[0]["sentence_index"] == 0
    assert timing_map[0]["start_ms"] == 0
    assert timing_map[0]["text"] == "Hello."
    assert timing_map[1]["start_ms"] > timing_map[0]["end_ms"]


def test_format_duration():
    assert format_duration(30) == "30.000s"
    assert format_duration(90) == "1m 30s"
    assert format_duration(3661) == "1h 1m 1s"


def test_calculate_optimal_chunk_size():
    # English: ~150 wpm, ~6 chars/word = ~900 chars/min = 15 chars/sec
    size = calculate_optimal_chunk_size(30, "en")  # 30 seconds
    assert size > 0

    # Chinese: ~8 chars/sec
    size_zh = calculate_optimal_chunk_size(30, "zh")
    assert size_zh > 0
    assert size_zh < size  # Chinese fewer chars per second