from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soundfile as sf

from app.stage2 import tasks as translation_tasks


def test_generate_sentence_audio_task_creates_timed_audio(
    tmp_path, monkeypatch
):
    document_id = "test-sentence-audio"
    monkeypatch.setattr(translation_tasks, "DATA_DIR", tmp_path)

    monkeypatch.setattr(
        translation_tasks,
        "get_current_job",
        lambda: None,
    )
    monkeypatch.setattr(
        translation_tasks,
        "update_progress",
        lambda *args, **kwargs: None,
    )

    class FakeTTSEngine:
        def __init__(self, config):
            self.config = config

        def synthesize(
            self, text, language=None, speaker=None, filename=None
        ):
            audio_path = Path(self.config.output_dir) / filename
            audio_path.parent.mkdir(parents=True, exist_ok=True)

            samples = (
                np.ones(4, dtype="float32")
                if text == "First sentence."
                else np.ones(6, dtype="float32")
            )

            sf.write(audio_path, samples, 10)

            return SimpleNamespace(audio_path=str(audio_path))

    monkeypatch.setattr(
        translation_tasks,
        "TTSEngine",
        FakeTTSEngine,
    )

    result = translation_tasks.generate_sentence_audio_task(
        document_id=document_id,
        language="kin",
        sentences=[
            {"index": 0, "text": "First sentence."},
            {"index": 1, "text": "Second sentence."},
        ],
    )

    assert result["sync_enabled"] is True
    assert result["sample_rate"] == 10
    assert len(result["segments"]) == 2

    first, second = result["segments"]

    assert first == {"index": 0, "start": 0.0, "end": 0.4}
    assert second == {"index": 1, "start": 0.6, "end": 1.2}

    audio_path = (
        tmp_path
        / "stage2"
        / "audio"
        / document_id
        / result["audio_url"].split("/")[-1]
    )

    assert audio_path.is_file()

    audio, sample_rate = sf.read(audio_path)
    assert sample_rate == 10
    assert len(audio) == 12
    assert result["duration_seconds"] == 1.2


def test_generate_sentence_audio_task_skips_empty_audio(
    tmp_path, monkeypatch
):
    document_id = "test-empty-sentence-audio"
    monkeypatch.setattr(translation_tasks, "DATA_DIR", tmp_path)

    monkeypatch.setattr(
        translation_tasks, "get_current_job", lambda: None
    )
    monkeypatch.setattr(
        translation_tasks,
        "update_progress",
        lambda *args, **kwargs: None,
    )

    class FakeTTSEngine:
        def __init__(self, config):
            self.config = config

        def synthesize(
            self, text, language=None, speaker=None, filename=None
        ):
            audio_path = Path(self.config.output_dir) / filename

            samples = (
                np.ones(4, dtype="float32")
                if text == "First sentence."
                else np.array([], dtype="float32")
            )

            sf.write(audio_path, samples, 10)
            return SimpleNamespace(audio_path=str(audio_path))

    monkeypatch.setattr(
        translation_tasks, "TTSEngine", FakeTTSEngine
    )

    result = translation_tasks.generate_sentence_audio_task(
        document_id=document_id,
        language="kin",
        sentences=[
            {"index": 0, "text": "First sentence."},
            {"index": 1, "text": "Empty sentence."},
        ],
    )

    assert result["segments"] == [
        {"index": 0, "start": 0.0, "end": 0.4}
    ]
    assert result["duration_seconds"] == 0.4
