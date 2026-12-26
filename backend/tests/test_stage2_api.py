import importlib
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from rq.exceptions import NoSuchJobError


stage2_api = importlib.import_module("app.stage2.router")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(stage2_api, "RESULTS_DIR", tmp_path)

    app = FastAPI()
    app.include_router(stage2_api.router)

    return TestClient(app)


def test_translate_document_queues_job(client, tmp_path, monkeypatch):
    document_id = str(uuid4())
    (tmp_path / f"{document_id}.json").write_text("{}", encoding="utf-8")

    enqueued = {}
    stored = {}

    monkeypatch.setattr(
        stage2_api.redis_connection,
        "get",
        lambda key: None,
    )
    monkeypatch.setattr(
        stage2_api.redis_connection,
        "set",
        lambda key, value: stored.update({key: value}),
    )

    def fake_enqueue(*args, **kwargs):
        enqueued["args"] = args
        enqueued["kwargs"] = kwargs
        return SimpleNamespace(id="fake-translation-job")

    monkeypatch.setattr(stage2_api.ml_queue, "enqueue", fake_enqueue)

    response = client.post(
        "/api/stage2/translate",
        json={
            "document_id": document_id,
            "source_language": "eng",
            "target_language": "kin",
        },
    )

    assert response.status_code == 202
    data = response.json()
    assert data["document_id"] == document_id
    assert data["job_id"] == "fake-translation-job"
    assert data["status"] == "queued"
    assert data["message"] == "Translation has been queued."
    assert enqueued["args"] == (
        "app.stage2.tasks.translate_document_task",
        document_id,
        "eng",
        "kin",
    )
    assert enqueued["kwargs"] == {
        "job_timeout": 1800,
        "result_ttl": 86400,
    }
    assert stored == {
        f"translation:{document_id}:eng:kin:job_id": "fake-translation-job"
    }


def test_translate_rejects_invalid_document_id(client):
    response = client.post(
        "/api/stage2/translate",
        json={
            "document_id": "not-a-uuid",
            "source_language": "eng",
            "target_language": "kin",
        },
    )

    assert response.status_code == 400


def test_translate_rejects_unsupported_language(client):
    response = client.post(
        "/api/stage2/translate",
        json={
            "document_id": str(uuid4()),
            "source_language": "fra",
            "target_language": "kin",
        },
    )

    assert response.status_code == 422
    assert "Unsupported language" in response.json()["detail"]


def test_translate_returns_404_when_ocr_result_is_missing(client):
    response = client.post(
        "/api/stage2/translate",
        json={
            "document_id": str(uuid4()),
            "source_language": "eng",
            "target_language": "kin",
        },
    )

    assert response.status_code == 404


def test_translate_rejects_same_source_and_target_language(client):
    response = client.post(
        "/api/stage2/translate",
        json={
            "document_id": str(uuid4()),
            "source_language": "ara",
            "target_language": "ara",
        },
    )

    assert response.status_code == 422
    assert "must be different" in response.json()["detail"]


def test_translate_reuses_existing_active_job(
    client, tmp_path, monkeypatch
):
    document_id = str(uuid4())
    (tmp_path / f"{document_id}.json").write_text("{}", encoding="utf-8")

    monkeypatch.setattr(
        stage2_api.redis_connection,
        "get",
        lambda key: b"existing-translation-job",
    )
    monkeypatch.setattr(
        stage2_api.Job,
        "fetch",
        lambda *args, **kwargs: SimpleNamespace(
            id="existing-translation-job",
            get_status=lambda: SimpleNamespace(value="started"),
        ),
    )
    monkeypatch.setattr(
        stage2_api.ml_queue,
        "enqueue",
        lambda *args, **kwargs: pytest.fail(
            "An active translation job should be reused."
        ),
    )

    response = client.post(
        "/api/stage2/translate",
        json={
            "document_id": document_id,
            "source_language": "eng",
            "target_language": "kin",
        },
    )

    assert response.status_code == 202
    data = response.json()
    assert data["job_id"] == "existing-translation-job"
    assert data["status"] == "started"
    assert data["message"] == "Translation is already in progress."


def test_translate_requeues_when_stored_job_is_missing(
    client, tmp_path, monkeypatch
):
    document_id = str(uuid4())
    (tmp_path / f"{document_id}.json").write_text(
        "{}", encoding="utf-8"
    )
    enqueued = []

    monkeypatch.setattr(
        stage2_api.redis_connection,
        "get",
        lambda key: b"expired-job-id",
    )

    def missing_job(*args, **kwargs):
        raise NoSuchJobError("Job not found")

    monkeypatch.setattr(stage2_api.Job, "fetch", missing_job)

    def fake_enqueue(*args, **kwargs):
        enqueued.append((args, kwargs))
        return SimpleNamespace(id="replacement-job")

    monkeypatch.setattr(stage2_api.ml_queue, "enqueue", fake_enqueue)
    monkeypatch.setattr(
        stage2_api.redis_connection,
        "set",
        lambda *args, **kwargs: None,
    )

    response = client.post(
        "/api/stage2/translate",
        json={
            "document_id": document_id,
            "source_language": "eng",
            "target_language": "kin",
        },
    )

    assert response.status_code == 202
    assert response.json()["job_id"] == "replacement-job"
    assert len(enqueued) == 1

def test_tts_queues_job_and_audio_file_serving(
    client, tmp_path, monkeypatch
):
    document_id = str(uuid4())
    audio_root = tmp_path / "audio"
    monkeypatch.setattr(stage2_api, "AUDIO_DIR", audio_root)
    monkeypatch.delenv("STAGE2_TTS_BACKEND", raising=False)
    monkeypatch.delenv("STAGE2_TTS_MODEL", raising=False)

    enqueued = {}

    def fake_enqueue(*args, **kwargs):
        enqueued["args"] = args
        enqueued["kwargs"] = kwargs
        return SimpleNamespace(id="fake-tts-job")

    monkeypatch.setattr(stage2_api.tts_queue, "enqueue", fake_enqueue)

    response = client.post(
        "/api/stage2/tts",
        json={
            "document_id": document_id,
            "language": "kin",
            "text": "Muraho isi.",
        },
    )

    assert response.status_code == 202
    data = response.json()
    assert data["document_id"] == document_id
    assert data["job_id"] == "fake-tts-job"
    assert data["status"] == "queued"
    assert data["message"] == "Audio generation has been queued."
    assert enqueued["args"] == (
        "app.stage2.tasks.generate_audio_task",
        document_id,
        "kin",
        "Muraho isi.",
        None,
        "mms",
        "",
    )
    assert enqueued["kwargs"] == {
        "job_timeout": 1800,
        "result_ttl": 86400,
    }

    audio_path = audio_root / document_id / "speech_test.wav"
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    audio_path.write_bytes(b"RIFF" + b"\x00" * 40)

    audio_response = client.get(
        f"/api/stage2/audio/{document_id}/speech_test.wav"
    )
    assert audio_response.status_code == 200
    assert audio_response.headers["content-type"] == "audio/wav"
    assert audio_response.content.startswith(b"RIFF")


def test_tts_rejects_empty_text(client):
    response = client.post(
        "/api/stage2/tts",
        json={
            "document_id": str(uuid4()),
            "language": "eng",
            "text": "   ",
        },
    )

    assert response.status_code == 422


def test_tts_requires_explicit_arabic_mms_model(
    client, monkeypatch
):
    monkeypatch.setenv("STAGE2_TTS_BACKEND", "mms")
    monkeypatch.delenv("STAGE2_TTS_MODEL", raising=False)

    response = client.post(
        "/api/stage2/tts",
        json={
            "document_id": str(uuid4()),
            "language": "ara",
            "text": "مرحبا",
        },
    )

    assert response.status_code == 422
    assert "Arabic MMS requires" in response.json()["detail"]


def test_audio_route_rejects_path_traversal(client):
    response = client.get(
        f"/api/stage2/audio/{uuid4()}/../secret.wav"
    )

    assert response.status_code in (400, 404)


def test_tts_queues_sentence_audio_task(client, monkeypatch):
    document_id = str(uuid4())
    enqueued = {}

    def fake_enqueue(*args, **kwargs):
        enqueued["args"] = args
        enqueued["kwargs"] = kwargs
        return SimpleNamespace(id="sentence-tts-job")

    monkeypatch.setattr(
        stage2_api.tts_queue,
        "enqueue",
        fake_enqueue,
    )
    monkeypatch.delenv("STAGE2_TTS_BACKEND", raising=False)
    monkeypatch.delenv("STAGE2_TTS_MODEL", raising=False)

    response = client.post(
        "/api/stage2/tts",
        json={
            "document_id": document_id,
            "language": "kin",
            "text": "First. Second.",
            "sentences": [
                {"index": 0, "text": "First."},
                {"index": 1, "text": "Second."},
            ],
        },
    )

    assert response.status_code == 202
    assert response.json()["job_id"] == "sentence-tts-job"

    assert enqueued["args"] == (
        "app.stage2.tasks.generate_sentence_audio_task",
        document_id,
        "kin",
        [
            {"index": 0, "text": "First."},
            {"index": 1, "text": "Second."},
        ],
        None,
        "mms",
        "",
    )

    assert enqueued["kwargs"] == {
        "job_timeout": 1800,
        "result_ttl": 86400,
    }
