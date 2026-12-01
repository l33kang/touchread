"""Translation module for Stage 2 pipeline.

Supports multiple translation backends (HuggingFace, etc.) with
caching, batching, and quality estimation.
"""
import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Optional imports
try:
    import torch
    from transformers import (
        AutoTokenizer,
        AutoModelForSeq2SeqLM,
        pipeline as hf_pipeline,
    )
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False

try:
    from transformers import M2M100ForConditionalGeneration, M2M100Tokenizer
    M2M100_AVAILABLE = True
except ImportError:
    M2M100_AVAILABLE = False


@dataclass
class TranslationResult:
    """Result of a translation operation."""
    source_text: str
    translated_text: str
    source_lang: str
    target_lang: str
    model_name: str
    confidence: float = 1.0
    latency_ms: int = 0
    cached: bool = False


@dataclass
class TranslationConfig:
    """Configuration for translation."""
    model_name: str = "facebook/nllb-200-distilled-600M"
    device: str = "auto"  # "auto", "cpu", "cuda", "mps"
    batch_size: int = 8
    max_length: int = 512
    beam_size: int = 4
    temperature: float = 0.0
    cache_dir: Optional[str] = None
    use_cache: bool = True


# Language code mappings for different models
NLLB_LANG_CODES = {
    "en": "eng_Latn",
    "eng": "eng_Latn",
    "kin": "kin_Latn",
    "ara": "arb_Arab",
    "ar": "arb_Arab",
    "fr": "fra_Latn",
    "es": "spa_Latn",
    "de": "deu_Latn",
    "pt": "por_Latn",
    "it": "ita_Latn",
    "nl": "nld_Latn",
    "ru": "rus_Cyrl",
    "zh": "zho_Hans",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "sw": "swh_Latn",
    "am": "amh_Ethi",
    "rw": "kin_Latn",
}

M2M100_LANG_CODES = {
    "en": "en",
    "eng": "en",
    "fr": "fr",
    "es": "es",
    "de": "de",
    "pt": "pt",
    "it": "it",
    "nl": "nl",
    "ru": "ru",
    "zh": "zh",
    "ja": "ja",
    "ko": "ko",
    "ar": "ar",
    # Note: Kinyarwanda not in M2M100
}


class TranslationCache:
    """Simple file-based translation cache."""

    def __init__(self, cache_dir: str):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._memory_cache: dict[str, str] = {}
        self._load_memory_cache()

    def _load_memory_cache(self) -> None:
        """Load recent cache entries into memory."""
        # Could load from disk here for persistence
        pass

    def _get_key(self, text: str, source_lang: str, target_lang: str, model: str) -> str:
        """Generate cache key."""
        content = f"{model}|{source_lang}|{target_lang}|{text}"
        return hashlib.sha256(content.encode()).hexdigest()[:32]

    def get(self, text: str, source_lang: str, target_lang: str, model: str) -> Optional[str]:
        """Get cached translation."""
        key = self._get_key(text, source_lang, target_lang, model)

        # Check memory first
        if key in self._memory_cache:
            return self._memory_cache[key]

        # Check disk
        cache_file = self.cache_dir / f"{key}.json"
        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                result = data.get("translated_text")
                if result:
                    self._memory_cache[key] = result
                return result
            except Exception:
                pass

        return None

    def set(self, text: str, source_lang: str, target_lang: str, model: str, translation: str) -> None:
        """Cache a translation."""
        key = self._get_key(text, source_lang, target_lang, model)
        self._memory_cache[key] = translation

        cache_file = self.cache_dir / f"{key}.json"
        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump({
                    "source_text": text,
                    "translated_text": translation,
                    "source_lang": source_lang,
                    "target_lang": target_lang,
                    "model": model,
                    "timestamp": time.time(),
                }, f, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Failed to write translation cache: {e}")


class Translator:
    """Translation engine with support for multiple models."""

    def __init__(self, config: Optional[TranslationConfig] = None):
        self.config = config or TranslationConfig()
        self._model = None
        self._tokenizer = None
        self._pipeline = None
        self._cache = None

        if self.config.use_cache and self.config.cache_dir:
            self._cache = TranslationCache(self.config.cache_dir)

    def _load_model(self) -> None:
        """Load the translation model lazily."""
        if self._pipeline is not None:
            return

        if not HF_AVAILABLE:
            raise RuntimeError("transformers not installed. Install with: pip install transformers torch")

        model_name = self.config.model_name
        logger.info(f"Loading translation model: {model_name}")

        # Determine device
        device = self.config.device
        if device == "auto":
            if torch.cuda.is_available():
                device = "cuda"
            elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                device = "mps"
            else:
                device = "cpu"

        # Load tokenizer and model
        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        self._model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(device)

        # Create pipeline
        self._pipeline = hf_pipeline(
            "translation",
            model=self._model,
            tokenizer=self._tokenizer,
            device=0 if device == "cuda" else -1,
        )

        logger.info(f"Model loaded on {device}")

    def _get_lang_code(self, lang: str) -> str:
        """Get model-specific language code."""
        model_name = self.config.model_name.lower()
        if "nllb" in model_name:
            return NLLB_LANG_CODES.get(lang.lower(), lang)
        elif "m2m100" in model_name:
            return M2M100_LANG_CODES.get(lang.lower(), lang)
        return lang

    def translate(
        self,
        text: str,
        source_lang: str = "en",
        target_lang: str = "kin",
    ) -> TranslationResult:
        """Translate a single text."""
        if not text or not text.strip():
            return TranslationResult(
                source_text=text,
                translated_text="",
                source_lang=source_lang,
                target_lang=target_lang,
                model_name=self.config.model_name,
            )

        # Check cache
        if self._cache:
            cached = self._cache.get(text, source_lang, target_lang, self.config.model_name)
            if cached is not None:
                return TranslationResult(
                    source_text=text,
                    translated_text=cached,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    model_name=self.config.model_name,
                    cached=True,
                )

        # Load model if needed
        self._load_model()

        # Prepare language codes
        src_code = self._get_lang_code(source_lang)
        tgt_code = self._get_lang_code(target_lang)

        # For NLLB, we need to set src_lang on tokenizer
        if "nllb" in self.config.model_name.lower():
            self._tokenizer.src_lang = src_code
            forced_bos_token_id = self._tokenizer.convert_tokens_to_ids(tgt_code)

            start = time.time()
            outputs = self._model.generate(
                **self._tokenizer(text, return_tensors="pt").to(self._model.device),
                forced_bos_token_id=forced_bos_token_id,
                max_length=self.config.max_length,
                num_beams=self.config.beam_size,
                temperature=self.config.temperature,
            )
            latency = int((time.time() - start) * 1000)
            translated = self._tokenizer.batch_decode(outputs, skip_special_tokens=True)[0]

        else:
            # Standard pipeline
            start = time.time()
            result = self._pipeline(
                text,
                src_lang=src_code,
                tgt_lang=tgt_code,
                max_length=self.config.max_length,
                num_beams=self.config.beam_size,
            )
            latency = int((time.time() - start) * 1000)
            translated = result[0]["translation_text"]

        # Cache result
        if self._cache:
            self._cache.set(text, source_lang, target_lang, self.config.model_name, translated)

        return TranslationResult(
            source_text=text,
            translated_text=translated,
            source_lang=source_lang,
            target_lang=target_lang,
            model_name=self.config.model_name,
            latency_ms=latency,
        )

    def translate_batch(
        self,
        texts: list[str],
        source_lang: str = "en",
        target_lang: str = "kin",
    ) -> list[TranslationResult]:
        """Translate multiple texts in batch."""
        if not texts:
            return []

        # Check cache for each
        results = []
        to_translate = []
        to_translate_indices = []

        for i, text in enumerate(texts):
            if self._cache and text.strip():
                cached = self._cache.get(text, source_lang, target_lang, self.config.model_name)
                if cached is not None:
                    results.append(TranslationResult(
                        source_text=text,
                        translated_text=cached,
                        source_lang=source_lang,
                        target_lang=target_lang,
                        model_name=self.config.model_name,
                        cached=True,
                    ))
                    continue

            to_translate.append(text)
            to_translate_indices.append(i)

        if not to_translate:
            return results

        # Load model
        self._load_model()

        # Batch translate
        src_code = self._get_lang_code(source_lang)
        tgt_code = self._get_lang_code(target_lang)

        if "nllb" in self.config.model_name.lower():
            self._tokenizer.src_lang = src_code
            forced_bos_token_id = self._tokenizer.convert_tokens_to_ids(tgt_code)

            inputs = self._tokenizer(
                to_translate,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=self.config.max_length,
            ).to(self._model.device)

            start = time.time()
            outputs = self._model.generate(
                **inputs,
                forced_bos_token_id=forced_bos_token_id,
                max_length=self.config.max_length,
                num_beams=self.config.beam_size,
                temperature=self.config.temperature,
            )
            latency = int((time.time() - start) * 1000)
            translations = self._tokenizer.batch_decode(outputs, skip_special_tokens=True)
        else:
            start = time.time()
            pipe_results = self._pipeline(
                to_translate,
                src_lang=src_code,
                tgt_lang=tgt_code,
                max_length=self.config.max_length,
                num_beams=self.config.beam_size,
                batch_size=self.config.batch_size,
            )
            latency = int((time.time() - start) * 1000)
            translations = [r["translation_text"] for r in pipe_results]

        # Build results
        final_results = [None] * len(texts)
        for idx, trans in zip(to_translate_indices, translations):
            final_results[idx] = TranslationResult(
                source_text=texts[idx],
                translated_text=trans,
                source_lang=source_lang,
                target_lang=target_lang,
                model_name=self.config.model_name,
                latency_ms=latency // len(to_translate) if to_translate else 0,
            )

            # Cache
            if self._cache:
                self._cache.set(texts[idx], source_lang, target_lang, self.config.model_name, trans)

        # Fill in cached results
        for i, res in enumerate(final_results):
            if res is None:
                # Should not happen, but handle gracefully
                final_results[i] = TranslationResult(
                    source_text=texts[i],
                    translated_text="",
                    source_lang=source_lang,
                    target_lang=target_lang,
                    model_name=self.config.model_name,
                )

        return final_results


def translate_text(
    text: str,
    source_lang: str = "en",
    target_lang: str = "kin",
    model_name: str = "facebook/nllb-200-distilled-600M",
    device: str = "auto",
    cache_dir: Optional[str] = None,
) -> TranslationResult:
    """Convenience function for single translation."""
    config = TranslationConfig(
        model_name=model_name,
        device=device,
        cache_dir=cache_dir,
    )
    translator = Translator(config)
    return translator.translate(text, source_lang, target_lang)


def translate_sentences(
    sentences: list[str],
    source_lang: str = "en",
    target_lang: str = "kin",
    model_name: str = "facebook/nllb-200-distilled-600M",
    device: str = "auto",
    cache_dir: Optional[str] = None,
    batch_size: int = 8,
) -> list[TranslationResult]:
    """Translate a list of sentences."""
    config = TranslationConfig(
        model_name=model_name,
        device=device,
        cache_dir=cache_dir,
        batch_size=batch_size,
    )
    translator = Translator(config)
    return translator.translate_batch(sentences, source_lang, target_lang)


def estimate_translation_quality(
    source: str,
    translation: str,
    source_lang: str = "en",
    target_lang: str = "kin",
) -> float:
    """Estimate translation quality (0-1).

    Uses heuristic measures - for production, use COMET or similar.
    """
    if not source or not translation:
        return 0.0

    # Length ratio check
    src_words = len(source.split())
    tgt_words = len(translation.split())
    if src_words == 0:
        return 0.0

    ratio = tgt_words / src_words
    # Typical ratio range 0.5-2.0
    length_score = 1.0 - min(abs(ratio - 1.0), 1.0)

    # Check for untranslated words (same in source and target)
    src_set = set(source.lower().split())
    tgt_set = set(translation.lower().split())
    overlap = len(src_set & tgt_set) / max(len(src_set), 1)
    # Exact source/translation match across different languages is
    # strong evidence that the text was not translated.
    if (
        source_lang.lower() != target_lang.lower()
        and source.strip().casefold() == translation.strip().casefold()
    ):
        overlap_score = 0.0
    # High overlap might indicate untranslated text (for related languages)
    # But for distant languages, low overlap is expected
    elif target_lang in ("kin", "rw") and source_lang == "en":
        # English-Kinyarwanda: expect low overlap
        overlap_score = 1.0 - min(overlap * 2, 1.0)
    else:
        overlap_score = 1.0 - min(overlap, 0.5)

    # Combine scores
    quality = 0.6 * length_score + 0.4 * overlap_score
    return max(0.0, min(1.0, quality))