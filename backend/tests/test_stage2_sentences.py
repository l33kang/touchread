"""Tests for Stage 2 sentence segmentation."""

from app.stage2.sentences import (
    segment_sentences,
    segment_sentences_with_offsets,
    split_long_sentence,
    merge_short_sentences,
    prepare_for_tts,
)


def test_segment_sentences_english():
    text = "Hello world. How are you? I'm fine!"
    sentences = segment_sentences(text, "en")
    assert sentences == ["Hello world.", "How are you?", "I'm fine!"]


def test_segment_sentences_multiple_spaces():
    text = "Hello.  World.   Test."
    sentences = segment_sentences(text, "en")
    assert len(sentences) == 3


def test_segment_sentences_abbreviations():
    text = "Dr. Smith went to the U.S. He saw Mr. Jones."
    sentences = segment_sentences(text, "en")
    # Should not split at Dr., U.S., Mr.
    assert len(sentences) == 2
    assert "Dr. Smith went to the U.S." in sentences[0]


def test_segment_sentences_korean():
    text = "안녕하세요. 반갑습니다!"
    sentences = segment_sentences(text, "ko")
    assert len(sentences) == 2


def test_segment_sentences_chinese():
    text = "你好。世界！"
    sentences = segment_sentences(text, "zh")
    assert len(sentences) == 2


def test_segment_sentences_arabic():
    text = "مرحبا. كيف حالك؟"
    sentences = segment_sentences(text, "ar")
    assert len(sentences) == 2


def test_segment_sentences_empty():
    assert segment_sentences("", "en") == []
    assert segment_sentences("   ", "en") == []


def test_segment_sentences_with_offsets():
    text = "Hello world. How are you?"
    sentences = segment_sentences_with_offsets(text, "en")
    assert len(sentences) == 2
    assert sentences[0].start_char == 0
    assert sentences[0].end_char == len("Hello world.")
    assert sentences[1].start_char == len("Hello world. ")
    assert sentences[1].text == "How are you?"


def test_split_long_sentence():
    long_sentence = "This is a very long sentence that needs to be split because it exceeds the maximum length allowed for TTS synthesis and we want to make sure it works correctly."
    parts = split_long_sentence(long_sentence, max_length=50)
    assert len(parts) > 1
    assert all(len(p) <= 50 for p in parts)


def test_split_long_sentence_at_conjunction():
    text = "I went to the store, and I bought some apples, but they were rotten."
    parts = split_long_sentence(text, max_length=30)
    assert len(parts) > 1


def test_merge_short_sentences():
    sentences = ["Hi.", "Hello.", "How are you doing today?"]
    merged = merge_short_sentences(sentences, min_length=10)
    # "Hi. Hello." should be merged
    assert len(merged) == 2
    assert "Hi. Hello." in merged[0]


def test_merge_short_sentences_with_long():
    sentences = ["Hi.", "This is a very long sentence that exceeds the maximum length.", "Bye."]
    merged = merge_short_sentences(sentences, min_length=10, max_length=50)
    # Long sentence should be split, short ones merged
    assert len(merged) >= 2


def test_prepare_for_tts():
    text = "Dr. Smith went to the U.S. He said hello. How are you?"
    sentences = prepare_for_tts(text, "en", max_sentence_length=100)
    assert len(sentences) >= 2
    # Abbreviations expanded
    assert any("Doctor" in s for s in sentences)


def test_prepare_for_tts_long_text():
    text = "This is a test. " * 50  # Long text
    sentences = prepare_for_tts(text, "en", max_sentence_length=200)
    assert len(sentences) > 1
    # All sentences should be reasonable length
    assert all(len(s) <= 200 for s in sentences)