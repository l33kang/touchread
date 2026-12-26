
"""Background translation tasks for the Stage 2 ML worker."""

import json
import logging
import os
import time
import uuid
import tempfile

import numpy as np
import soundfile as sf
from pathlib import Path

from rq import get_current_job

from app.stage2.preprocess import load_ocr_json, preprocess_document
from app.stage2.translate import Translator, TranslationConfig
from app.stage2.tts import TTSConfig, TTSEngine, synthesize_speech

logger = logging.getLogger(__name__)

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
RESULTS_DIR = DATA_DIR / "results"
TRANSLATIONS_DIR = DATA_DIR / "stage2" / "translations"
CACHE_DIR = DATA_DIR / "stage2" / "cache" / "translations"

# Reuse one translator per configuration in the SimpleWorker process.
_translators = {}


def get_translator():
    """Return a reusable translator for the configured model."""

    model_name = os.getenv(
        "STAGE2_TRANSLATION_MODEL",
        "facebook/nllb-200-distilled-600M",
    )
    device = os.getenv("STAGE2_TRANSLATION_DEVICE", "auto")
    batch_size = int(os.getenv("STAGE2_TRANSLATION_BATCH_SIZE", "4"))
    beam_size = int(os.getenv("STAGE2_TRANSLATION_BEAM_SIZE", "2"))

    key = (model_name, device, batch_size, beam_size)

    if key not in _translators:
        config = TranslationConfig(
            model_name=model_name,
            device=device,
            batch_size=batch_size,
            beam_size=beam_size,
            cache_dir=str(CACHE_DIR),
            use_cache=True,
        )
        _translators[key] = Translator(config)

    return _translators[key]


def update_progress(job, **values):
    """Save progress information in RQ job metadata."""

    if job is None:
        return

    job.meta.update(values)
    job.save_meta()


def translate_document_task(
    document_id: str,
    source_language: str,
    target_language: str,
) -> dict:
    """Translate a document in the background ML worker."""

    job = get_current_job()

    model_name = os.getenv(
        "STAGE2_TRANSLATION_MODEL",
        "facebook/nllb-200-distilled-600M",
    )

    result_path = (
        TRANSLATIONS_DIR
        / f"{document_id}_{source_language}_{target_language}.json"
    )

    TRANSLATIONS_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    update_progress(
        job,
        stage="preparing",
        progress=0,
        sentences_done=0,
        total_sentences=0,
    )

    ocr_path = RESULTS_DIR / f"{document_id}.json"

    if not ocr_path.is_file():
        raise FileNotFoundError(
            f"OCR result not found for document {document_id}"
        )

    logger.info("Preparing translation for document %s", document_id)

    ocr_data = load_ocr_json(str(ocr_path))

    processed_document = preprocess_document(
        ocr_data,
        document_id=document_id,
        language=source_language,
    )

    source_sentences = processed_document.get_sentences()

    if not source_sentences:
        raise ValueError("No readable text was found in this document.")

    total = len(source_sentences)
    translator = get_translator()

    # Load the model once and measure loading separately.
    load_start = time.perf_counter()
    translator._load_model()
    model_load_seconds = time.perf_counter() - load_start

    logger.info(
        "Translation model ready; load time: %.2f seconds",
        model_load_seconds,
    )

    update_progress(
        job,
        stage="translating",
        progress=0,
        sentences_done=0,
        total_sentences=total,
        model_load_seconds=round(model_load_seconds, 2),
    )

    batch_size = translator.config.batch_size
    sentence_pairs = []
    inference_start = time.perf_counter()

    for start in range(0, total, batch_size):
        batch = source_sentences[start:start + batch_size]

        results = translator.translate_batch(
            batch,
            source_lang=source_language,
            target_lang=target_language,
        )

        for result in results:
            sentence_pairs.append({
                "index": len(sentence_pairs) + 1,
                "source_text": result.source_text,
                "translated_text": result.translated_text,
                "source_language": result.source_lang,
                "target_language": result.target_lang,
                "latency_ms": result.latency_ms,
                "cached": result.cached,
            })

        completed = len(sentence_pairs)

        update_progress(
            job,
            stage="translating",
            progress=round(completed / total * 100),
            sentences_done=completed,
            total_sentences=total,
        )

    inference_seconds = time.perf_counter() - inference_start

    translated_text = "\n\n".join(
        item["translated_text"] for item in sentence_pairs
    )

    if not translated_text.strip():
        raise RuntimeError(
            "The translation model returned no translated text."
        )

    result = {
        "document_id": document_id,
        "source_language": source_language,
        "target_language": target_language,
        "model": model_name,
        "sentence_count": len(sentence_pairs),
        "translated_text": translated_text,
        "sentences": sentence_pairs,
        "model_load_seconds": round(model_load_seconds, 2),
        "inference_seconds": round(inference_seconds, 2),
    }

    # Write atomically so incomplete JSON is never exposed.
    temporary_path = result_path.with_suffix(".tmp")

    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)

    temporary_path.replace(result_path)

    update_progress(
        job,
        stage="completed",
        progress=100,
        sentences_done=total,
        total_sentences=total,
    )

    logger.info(
        "Translation completed for %s: %d sentences in %.2f seconds",
        document_id,
        total,
        inference_seconds,
    )

    return {
        "document_id": document_id,
        "status": "completed",
        "result_path": str(result_path),
        "sentence_count": total,
        "model_load_seconds": round(model_load_seconds, 2),
        "inference_seconds": round(inference_seconds, 2),
    }

def generate_audio_task(
    document_id: str,
    language: str,
    text: str,
    speaker: str | None = None,
    backend: str | None = None,
    model_name: str | None = None,
) -> dict:
    """Generate speech in the dedicated TTS worker."""

    job = get_current_job()

    backend = (
        backend
        or os.getenv("STAGE2_TTS_BACKEND", "mms")
    ).strip().lower()

    model_name = (
        model_name
        or os.getenv("STAGE2_TTS_MODEL", "")
    ).strip()

    device = os.getenv("STAGE2_TTS_DEVICE", "auto")

    output_dir = DATA_DIR / "stage2" / "audio" / document_id
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"speech_{uuid.uuid4().hex}.wav"
    output_path = output_dir / filename

    update_progress(
        job,
        stage="generating_audio",
        progress=0,
    )

    result = synthesize_speech(
        text=text.strip(),
        language=language,
        backend=backend,
        model_name=model_name,
        speaker=speaker,
        output_path=str(output_path),
        device=device,
    )

    if not output_path.is_file():
        raise RuntimeError("TTS completed without creating the audio file.")

    update_progress(
        job,
        stage="completed",
        progress=100,
    )

    return {
        "document_id": document_id,
        "language": language,
        "text": result.text,
        "audio_url": f"/api/stage2/audio/{document_id}/{filename}",
        "duration_seconds": result.duration_seconds,
        "sample_rate": result.sample_rate,
        "latency_ms": result.latency_ms,
        "backend": result.backend,
        "model_name": result.model_name,
        "speaker": result.speaker,
    }


def generate_sentence_audio_task(
    document_id: str,
    language: str,
    sentences: list[dict],
    speaker: str | None = None,
    backend: str | None = None,
    model_name: str | None = None,
) -> dict:
    """Generate one audio track with sentence-level timing metadata."""

    job = get_current_job()

    backend = (
        backend or os.getenv("STAGE2_TTS_BACKEND", "mms")
    ).strip().lower()

    model_name = (
        model_name or os.getenv("STAGE2_TTS_MODEL", "")
    ).strip()

    device = os.getenv("STAGE2_TTS_DEVICE", "auto")

    valid_sentences = [
        {"index": int(item["index"]), "text": item["text"].strip()}
        for item in sentences
        if item.get("text") and item["text"].strip()
    ]

    if not valid_sentences:
        raise ValueError("No valid sentences provided for TTS.")

    output_dir = DATA_DIR / "stage2" / "audio" / document_id
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"speech_{uuid.uuid4().hex}.wav"
    output_path = output_dir / filename

    segments = []
    audio_parts = []
    sample_rate = None
    cursor = 0
    silence_frames = 0

    update_progress(job, stage="generating_sentences", progress=0)

    with tempfile.TemporaryDirectory(dir=output_dir) as temp_dir:
        config = TTSConfig(
            backend=backend,
            model_name=model_name,
            speaker=speaker,
            language=language,
            device=device,
            output_dir=temp_dir,
        )
        engine = TTSEngine(config)

        for position, sentence in enumerate(valid_sentences):
            result = engine.synthesize(
                sentence["text"],
                language=language,
                speaker=speaker,
                filename=f"sentence_{position}.wav",
            )

            audio, current_rate = sf.read(
                result.audio_path,
                dtype="float32",
                always_2d=True,
            )

            if sample_rate is None:
                sample_rate = current_rate
                silence_frames = int(sample_rate * 0.2)
            elif current_rate != sample_rate:
                raise RuntimeError("Sentence audio sample rates do not match.")

            if audio.shape[0] == 0:
                continue

            if segments:
                audio_parts.append(
                    np.zeros((silence_frames, audio.shape[1]), dtype="float32")
                )
                cursor += silence_frames

            start = cursor / sample_rate
            audio_parts.append(audio)
            cursor += audio.shape[0]
            end = cursor / sample_rate

            segments.append({
                "index": sentence["index"],
                "start": round(start, 4),
                "end": round(end, 4),
            })

            progress = int((position + 1) / len(valid_sentences) * 95)
            update_progress(
                job,
                stage="generating_sentences",
                progress=progress,
                sentences_done=position + 1,
                total_sentences=len(valid_sentences),
            )

    if not audio_parts or sample_rate is None:
        raise RuntimeError("TTS did not generate any sentence audio.")

    combined_audio = np.concatenate(audio_parts, axis=0)
    sf.write(output_path, combined_audio, sample_rate)

    if not output_path.is_file():
        raise RuntimeError("Combined audio file was not created.")

    duration = len(combined_audio) / sample_rate

    update_progress(job, stage="completed", progress=100)

    return {
        "document_id": document_id,
        "language": language,
        "audio_url": f"/api/stage2/audio/{document_id}/{filename}",
        "duration_seconds": round(duration, 3),
        "sample_rate": sample_rate,
        "backend": backend,
        "model_name": model_name,
        "speaker": speaker,
        "segments": segments,
        "sync_enabled": True,
    }
