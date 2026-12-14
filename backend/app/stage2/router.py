import json
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from rq.exceptions import NoSuchJobError
from rq.job import Job

from app.queue import ml_queue, redis_connection
from app.stage2.tts import synthesize_speech


router = APIRouter(prefix="/api/stage2", tags=["stage2"])

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
RESULTS_DIR = DATA_DIR / "results"
AUDIO_DIR = DATA_DIR / "stage2" / "audio"

SUPPORTED_LANGUAGES = {"eng", "kin", "ara"}
SUPPORTED_TTS_BACKENDS = {"mms", "coqui", "bark", "silero"}


class TranslationRequest(BaseModel):
    document_id: str
    source_language: str = "eng"
    target_language: str = "kin"


class TTSRequest(BaseModel):
    document_id: str
    language: str
    text: str
    speaker: str | None = None
    backend: str | None = None
    model_name: str | None = None


def validate_document_id(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid document ID.")


def validate_language(value: str) -> str:
    language = value.strip().lower()
    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported language '{language}'. Use eng, kin, or ara.",
        )
    return language


@router.post("/translate", status_code=202)
def translate_document(request: TranslationRequest):
    document_id = validate_document_id(request.document_id)
    source_language = validate_language(request.source_language)
    target_language = validate_language(request.target_language)

    if source_language == target_language:
        raise HTTPException(
            status_code=422,
            detail="Source and target languages must be different.",
        )

    ocr_path = RESULTS_DIR / f"{document_id}.json"

    if not ocr_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Structured OCR result was not found for this document.",
        )

    redis_key = (
        f"translation:{document_id}:"
        f"{source_language}:{target_language}:job_id"
    )
    existing_job_id = redis_connection.get(redis_key)
    if existing_job_id:
        existing_job_id = existing_job_id.decode("utf-8")
        try:
            existing_job = Job.fetch(
                existing_job_id,
                connection=redis_connection,
            )
        except NoSuchJobError:
            existing_job = None

        if existing_job and existing_job.get_status().value in [
            "queued",
            "started",
            "deferred",
            "scheduled",
        ]:
            return {
                "document_id": document_id,
                "job_id": existing_job.id,
                "status": existing_job.get_status().value,
                "message": "Translation is already in progress.",
            }

    job = ml_queue.enqueue(
        "app.stage2.tasks.translate_document_task",
        document_id,
        source_language,
        target_language,
        job_timeout=1800,
        result_ttl=86400,
    )
    redis_connection.set(redis_key, job.id)
    return {
        "document_id": document_id,
        "job_id": job.id,
        "status": "queued",
        "message": "Translation has been queued.",
    }


@router.post("/tts")
def generate_audio(request: TTSRequest):
    document_id = validate_document_id(request.document_id)
    language = validate_language(request.language)

    if not request.text or not request.text.strip():
        raise HTTPException(status_code=422, detail="Text cannot be empty.")

    backend = (
        request.backend
        or os.getenv("STAGE2_TTS_BACKEND", "mms")
    ).strip().lower()

    if backend not in SUPPORTED_TTS_BACKENDS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported TTS backend '{backend}'.",
        )

    configured_model = (
        request.model_name
        or os.getenv("STAGE2_TTS_MODEL", "")
    ).strip()

    if backend == "mms" and language == "ara" and not configured_model:
        raise HTTPException(
            status_code=422,
            detail=(
                "Arabic MMS requires an explicitly configured model. "
                "Set STAGE2_TTS_MODEL or provide model_name after verifying "
                "the Arabic model."
            ),
        )

    if backend == "coqui":
        model_name = (
            configured_model
            or "tts_models/multilingual/multi-dataset/xtts_v2"
        )
    else:
        # An empty model name lets the existing MMS loader select its
        # built-in English or Kinyarwanda model mapping.
        model_name = configured_model

    device = os.getenv("STAGE2_TTS_DEVICE", "auto")

    output_dir = AUDIO_DIR / document_id
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"speech_{uuid.uuid4().hex}.wav"
    output_path = output_dir / filename

    try:
        result = synthesize_speech(
            text=request.text.strip(),
            language=language,
            backend=backend,
            model_name=model_name,
            speaker=request.speaker,
            output_path=str(output_path),
            device=device,
        )

        if not output_path.is_file():
            raise RuntimeError("TTS completed without creating the audio file.")

        return {
            "document_id": document_id,
            "language": language,
            "text": result.text,
            "audio_url": (
                f"/api/stage2/audio/{document_id}/{filename}"
            ),
            "duration_seconds": result.duration_seconds,
            "sample_rate": result.sample_rate,
            "latency_ms": result.latency_ms,
            "backend": result.backend,
            "model_name": result.model_name,
            "speaker": result.speaker,
        }

    except Exception as exc:
        # Remove an incomplete output file if synthesis failed.
        if output_path.exists():
            output_path.unlink()

        raise HTTPException(
            status_code=500,
            detail=f"Speech generation failed: {type(exc).__name__}: {exc}",
        ) from exc


@router.get("/translations/{document_id}")
def get_translation(
    document_id: str,
    source_language: str = "eng",
    target_language: str = "kin",
):
    document_id = validate_document_id(document_id)
    source_language = validate_language(source_language)
    target_language = validate_language(target_language)

    if source_language == target_language:
        raise HTTPException(
            status_code=422,
            detail="Source and target languages must be different.",
        )

    translation_path = (
        DATA_DIR
        / "stage2"
        / "translations"
        / f"{document_id}_{source_language}_{target_language}.json"
    )

    if not translation_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Translation result was not found for this document.",
        )

    try:
        with translation_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Translation result contains invalid JSON.",
        ) from exc


@router.get("/audio/{document_id}/{filename}")
def get_audio(document_id: str, filename: str):
    document_id = validate_document_id(document_id)

    # Only serve generated WAV filenames, never arbitrary filesystem paths.
    if (
        Path(filename).name != filename
        or not filename.startswith("speech_")
        or not filename.endswith(".wav")
    ):
        raise HTTPException(status_code=400, detail="Invalid audio filename.")

    document_audio_dir = (AUDIO_DIR / document_id).resolve()
    audio_path = (document_audio_dir / filename).resolve()

    if audio_path.parent != document_audio_dir:
        raise HTTPException(status_code=400, detail="Invalid audio path.")

    if not audio_path.is_file():
        raise HTTPException(status_code=404, detail="Audio file not found.")

    return FileResponse(
        path=audio_path,
        media_type="audio/wav",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
