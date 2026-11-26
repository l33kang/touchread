"""Main pipeline for Stage 2: Translation, TTS, and Interactive Reading.

Orchestrates the full pipeline from OCR output to translated audio.
"""
import json
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.stage2.normalize import normalize_text
from app.stage2.preprocess import (
    preprocess_document,
    ProcessedDocument,
    load_ocr_json,
    save_processed_document,
)
from app.stage2.sentences import prepare_for_tts, segment_sentences
from app.stage2.timing import estimate_timing, create_timing_map
from app.stage2.translate import translate_sentences, TranslationResult
from app.stage2.tts import (
    synthesize_speech,
    synthesize_long_form,
    TTSResult,
    TTSConfig,
    TTSEngine,
)

logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    """Configuration for the reading pipeline."""
    # Source document
    document_id: str
    source_language: str = "en"

    # Translation
    target_language: str = "kin"
    translation_model: str = "facebook/nllb-200-distilled-600M"
    translation_device: str = "auto"
    translation_cache_dir: Optional[str] = None

    # TTS
    tts_backend: str = "coqui"
    tts_model: str = "tts_models/multilingual/multi-dataset/xtts_v2"
    tts_speaker: Optional[str] = None
    tts_device: str = "auto"
    tts_output_dir: Optional[str] = None
    tts_max_sentence_length: int = 500

    # Output
    output_dir: Optional[str] = None
    save_intermediate: bool = True


@dataclass
class PipelineResult:
    """Result of the full pipeline execution."""
    document_id: str
    source_language: str
    target_language: str

    # Preprocessing
    processed_document: Optional["ProcessedDocument"] = None
    preprocessing_time_ms: int = 0

    # Translation
    translations: list[TranslationResult] = field(default_factory=list)
    translation_time_ms: int = 0

    # TTS
    tts_results: list[TTSResult] = field(default_factory=list)
    tts_time_ms: int = 0

    # Combined audio
    combined_audio_path: Optional[str] = None

    # Timing
    timing_map: list[dict] = field(default_factory=list)

    # Total
    total_time_ms: int = 0

    # Errors
    errors: list[str] = field(default_factory=list)


class ReadingPipeline:
    """Main pipeline for document translation and speech synthesis."""

    def __init__(self, config: PipelineConfig):
        self.config = config
        self._setup_output_dir()

    def _setup_output_dir(self) -> None:
        """Set up output directory."""
        if self.config.output_dir:
            self.output_dir = Path(self.config.output_dir)
        else:
            self.output_dir = Path.cwd() / "output" / self.config.document_id
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(
        self,
        ocr_json_path: str,
        target_language: Optional[str] = None,
    ) -> PipelineResult:
        """Run the full pipeline.

        Args:
            ocr_json_path: Path to Stage 1 OCR JSON output
            target_language: Override target language

        Returns:
            PipelineResult with all outputs
        """
        start_total = time.time()
        result = PipelineResult(
            document_id=self.config.document_id,
            source_language=self.config.source_language,
            target_language=target_language or self.config.target_language,
        )

        try:
            # Step 1: Preprocess document
            logger.info("Step 1: Preprocessing document...")
            start = time.time()
            result.processed_document = self._preprocess(ocr_json_path)
            result.preprocessing_time_ms = int((time.time() - start) * 1000)
            logger.info(f"Preprocessing done in {result.preprocessing_time_ms}ms")

            # Step 2: Extract sentences and translate
            logger.info("Step 2: Translating sentences...")
            start = time.time()
            result.translations = self._translate(result.processed_document)
            result.translation_time_ms = int((time.time() - start) * 1000)
            logger.info(f"Translation done in {result.translation_time_ms}ms")

            # Step 3: Synthesize speech
            logger.info("Step 3: Synthesizing speech...")
            start = time.time()
            result.tts_results = self._synthesize(result.translations)
            result.tts_time_ms = int((time.time() - start) * 1000)
            logger.info(f"TTS done in {result.tts_time_ms}ms")

            # Step 4: Combine audio
            logger.info("Step 4: Combining audio...")
            result.combined_audio_path = self._combine_audio(result.tts_results)

            # Step 5: Create timing map
            logger.info("Step 5: Creating timing map...")
            result.timing_map = self._create_timing_map(result.translations)

            # Save intermediate results
            if self.config.save_intermediate:
                self._save_intermediate(result)

        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
            result.errors.append(str(e))

        result.total_time_ms = int((time.time() - start_total) * 1000)
        logger.info(f"Pipeline completed in {result.total_time_ms}ms")

        return result

    def _preprocess(self, ocr_json_path: str) -> ProcessedDocument:
        """Preprocess OCR JSON into structured document."""
        ocr_data = load_ocr_json(ocr_json_path)

        # Save preprocessed document
        processed = preprocess_document(
            ocr_data=ocr_data,
            document_id=self.config.document_id,
            language=self.config.source_language,
        )

        if self.config.save_intermediate:
            save_processed_document(
                processed,
                str(self.output_dir / "processed_document.json"),
            )

        return processed

    def _translate(self, doc: ProcessedDocument) -> list[TranslationResult]:
        """Translate document sentences."""
        # Get all text
        full_text = doc.get_all_text()

        # Segment into sentences
        sentences = segment_sentences(full_text, self.config.source_language)

        # Prepare for TTS (merge short, split long)
        sentences = prepare_for_tts(
            sentences,
            self.config.source_language,
            max_sentence_length=self.config.tts_max_sentence_length,
        )

        # Translate
        translations = translate_sentences(
            sentences=sentences,
            source_lang=self.config.source_language,
            target_lang=self.config.target_language,
            model_name=self.config.translation_model,
            device=self.config.translation_device,
            cache_dir=self.config.translation_cache_dir,
        )

        return translations

    def _synthesize(self, translations: list[TranslationResult]) -> list[TTSResult]:
        """Synthesize speech for translated sentences."""
        tts_results = []

        # Create TTS engine
        tts_config = TTSConfig(
            backend=self.config.tts_backend,
            model_name=self.config.tts_model,
            speaker=self.config.tts_speaker,
            language=self.config.target_language,
            device=self.config.tts_device,
            output_dir=str(self.output_dir / "audio_segments"),
            max_sentence_length=self.config.tts_max_sentence_length,
        )
        engine = TTSEngine(tts_config)

        for trans in translations:
            if not trans.translated_text.strip():
                continue

            try:
                result = engine.synthesize(
                    text=trans.translated_text,
                    language=self.config.target_language,
                    speaker=self.config.tts_speaker,
                )
                tts_results.append(result)
            except Exception as e:
                logger.error(f"TTS failed for sentence: {e}")
                # Continue with other sentences

        return tts_results

    def _combine_audio(self, tts_results: list[TTSResult]) -> Optional[str]:
        """Combine individual audio segments into single file."""
        if not tts_results:
            return None

        output_path = str(self.output_dir / "combined_audio.wav")

        try:
            import soundfile as sf
            import numpy as np

            combined = []
            sample_rate = None

            for tts_result in tts_results:
                data, sr = sf.read(tts_result.audio_path)
                if sample_rate is None:
                    sample_rate = sr
                elif sr != sample_rate:
                    import librosa
                    data = librosa.resample(data, orig_sr=sr, target_sr=sample_rate)
                combined.append(data)

            if combined:
                final_audio = np.concatenate(combined)
                sf.write(output_path, final_audio, sample_rate)
                logger.info(f"Combined audio saved to {output_path}")
                return output_path

        except Exception as e:
            logger.error(f"Failed to combine audio: {e}")

        return None

    def _create_timing_map(self, translations: list[TranslationResult]) -> list[dict]:
        """Create timing map for synchronization."""
        translated_texts = [t.translated_text for t in translations]
        return create_timing_map(translated_texts, self.config.target_language)

    def _save_intermediate(self, result: PipelineResult) -> None:
        """Save intermediate results to disk."""
        # Save translations
        translations_data = [
            {
                "source_text": t.source_text,
                "translated_text": t.translated_text,
                "source_lang": t.source_lang,
                "target_lang": t.target_lang,
                "model": t.model_name,
                "latency_ms": t.latency_ms,
                "cached": t.cached,
            }
            for t in result.translations
        ]
        with open(self.output_dir / "translations.json", "w", encoding="utf-8") as f:
            json.dump(translations_data, f, indent=2, ensure_ascii=False)

        # Save TTS results
        tts_data = [
            {
                "audio_path": t.audio_path,
                "text": t.text,
                "language": t.language,
                "speaker": t.speaker,
                "duration_seconds": t.duration_seconds,
                "latency_ms": t.latency_ms,
                "backend": t.backend,
                "model": t.model_name,
            }
            for t in result.tts_results
        ]
        with open(self.output_dir / "tts_results.json", "w", encoding="utf-8") as f:
            json.dump(tts_data, f, indent=2, ensure_ascii=False)

        # Save timing map
        with open(self.output_dir / "timing_map.json", "w", encoding="utf-8") as f:
            json.dump(result.timing_map, f, indent=2, ensure_ascii=False)

        # Save pipeline summary
        summary = {
            "document_id": result.document_id,
            "source_language": result.source_language,
            "target_language": result.target_language,
            "preprocessing_time_ms": result.preprocessing_time_ms,
            "translation_time_ms": result.translation_time_ms,
            "tts_time_ms": result.tts_time_ms,
            "total_time_ms": result.total_time_ms,
            "sentence_count": len(result.translations),
            "audio_segment_count": len(result.tts_results),
            "combined_audio": result.combined_audio_path,
            "errors": result.errors,
        }
        with open(self.output_dir / "pipeline_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)


def run_pipeline(
    ocr_json_path: str,
    document_id: str,
    source_language: str = "en",
    target_language: str = "kin",
    output_dir: Optional[str] = None,
    **kwargs,
) -> PipelineResult:
    """Convenience function to run the full pipeline."""
    config = PipelineConfig(
        document_id=document_id,
        source_language=source_language,
        target_language=target_language,
        output_dir=output_dir,
        **kwargs,
    )
    pipeline = ReadingPipeline(config)
    return pipeline.run(ocr_json_path)