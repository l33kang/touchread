import json
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from rq.exceptions import NoSuchJobError
from rq.job import Job

from app.queue import ml_queue, tts_queue, redis_connection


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


class TTSSentence(BaseModel):
    index: int
    text: str


class TTSRequest(BaseModel):
    document_id: str
    language: str
    text: str
    sentences: list[TTSSentence] | None = None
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


@router.post("/tts", status_code=202)
def generate_audio(request: TTSRequest):
    document_id = validate_document_id(request.document_id)
    language = validate_language(request.language)

    if not request.text or not request.text.strip():
        raise HTTPException(
            status_code=422,
            detail="Text cannot be empty.",
        )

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
            detail="Arabic MMS requires an explicitly configured model.",
        )

    if request.sentences is not None:
        sentences = [
            {"index": sentence.index, "text": sentence.text.strip()}
            for sentence in request.sentences
            if sentence.text and sentence.text.strip()
        ]

        if not sentences:
            raise HTTPException(
                status_code=422,
                detail="At least one non-empty sentence is required.",
            )

        task_name = "app.stage2.tasks.generate_sentence_audio_task"
        task_args = (
            document_id,
            language,
            sentences,
            request.speaker,
            backend,
            configured_model,
        )
    else:
        task_name = "app.stage2.tasks.generate_audio_task"
        task_args = (
            document_id,
            language,
            request.text.strip(),
            request.speaker,
            backend,
            configured_model,
        )

    job = tts_queue.enqueue(
        task_name,
        *task_args,
        job_timeout=1800,
        result_ttl=86400,
    )

    return {
        "document_id": document_id,
        "job_id": job.id,
        "status": "queued",
        "message": "Audio generation has been queued.",
    }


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
