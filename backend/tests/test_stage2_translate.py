"""Tests for Stage 2 translation."""

from app.stage2.translate import (
    TranslationConfig,
    Translator,
    NLLB_LANG_CODES,
    M2M100_LANG_CODES,
    estimate_translation_quality,
)


def test_nllb_lang_codes():
    assert NLLB_LANG_CODES["en"] == "eng_Latn"
    assert NLLB_LANG_CODES["kin"] == "kin_Latn"
    assert NLLB_LANG_CODES["ara"] == "arb_Arab"


def test_m2m100_lang_codes():
    assert M2M100_LANG_CODES["en"] == "en"
    assert M2M100_LANG_CODES["fr"] == "fr"
    # Kinyarwanda not in M2M100
    assert "kin" not in M2M100_LANG_CODES


def test_translation_config_defaults():
    config = TranslationConfig()
    assert config.model_name == "facebook/nllb-200-distilled-600M"
    assert config.device == "auto"
    assert config.batch_size == 8
    assert config.max_length == 512
    assert config.use_cache is True


def test_translation_config_custom():
    config = TranslationConfig(
        model_name="custom/model",
        device="cpu",
        batch_size=16,
        cache_dir="/tmp/cache",
    )
    assert config.model_name == "custom/model"
    assert config.device == "cpu"
    assert config.batch_size == 16
    assert config.cache_dir == "/tmp/cache"


def test_estimate_translation_quality_same_length():
    source = "Hello world"
    translation = "Bonjour monde"
    quality = estimate_translation_quality(source, translation, "en", "fr")
    assert 0 <= quality <= 1


def test_estimate_translation_quality_empty():
    assert estimate_translation_quality("", "test", "en", "fr") == 0.0
    assert estimate_translation_quality("test", "", "en", "fr") == 0.0


def test_estimate_translation_quality_kinyarwanda():
    # English to Kinyarwanda - expect low word overlap
    source = "Hello world"
    translation = "Muraho isi"
    quality = estimate_translation_quality(source, translation, "en", "kin")
    assert 0 <= quality <= 1


def test_estimate_translation_quality_untranslated():
    # If translation equals source (untranslated)
    source = "Hello world"
    translation = "Hello world"
    quality = estimate_translation_quality(source, translation, "en", "fr")
    # Should be lower quality due to high overlap
    assert quality < 0.8


class TestTranslator:
    """Integration tests for Translator (require model download)."""

    def test_translator_init(self):
        config = TranslationConfig(
            model_name="facebook/nllb-200-distilled-600M",
            device="cpu",
            use_cache=False,
        )
        translator = Translator(config)
        assert translator.config.model_name == "facebook/nllb-200-distilled-600M"

    # Note: Actual translation tests would require downloading models
    # and are better run as integration tests separately