import json
from types import SimpleNamespace

from app.stage2 import tasks as translation_tasks


def test_translate_document_task_saves_result_and_updates_progress(
    tmp_path, monkeypatch
):
    document_id = "test-translation-document"

    data_dir = tmp_path / "data"
    results_dir = data_dir / "results"
    results_dir.mkdir(parents=True)

    ocr_path = results_dir / f"{document_id}.json"
    ocr_path.write_text("{}", encoding="utf-8")

    translations_dir = data_dir / "stage2" / "translations"
    cache_dir = data_dir / "stage2" / "cache" / "translations"

    monkeypatch.setattr(
        translation_tasks, "RESULTS_DIR", results_dir
    )
    monkeypatch.setattr(
        translation_tasks, "TRANSLATIONS_DIR", translations_dir
    )
    monkeypatch.setattr(
        translation_tasks, "CACHE_DIR", cache_dir
    )

    monkeypatch.setattr(
        translation_tasks,
        "load_ocr_json",
        lambda path: {"pages": []},
    )

    fake_document = SimpleNamespace(
        get_sentences=lambda: [
            "Hello world.",
            "How are you?",
            "Good morning.",
        ]
    )

    monkeypatch.setattr(
        translation_tasks,
        "preprocess_document",
        lambda *args, **kwargs: fake_document,
    )

    class FakeTranslator:
        def __init__(self):
            self.config = SimpleNamespace(batch_size=2)
            self.loaded = False
            self.batches = []

        def _load_model(self):
            self.loaded = True

        def translate_batch(
            self, sentences, source_lang, target_lang
        ):
            self.batches.append(list(sentences))

            return [
                SimpleNamespace(
                    source_text=sentence,
                    translated_text=f"Translated: {sentence}",
                    source_lang=source_lang,
                    target_lang=target_lang,
                    latency_ms=10,
                    cached=False,
                )
                for sentence in sentences
            ]

    fake_translator = FakeTranslator()

    monkeypatch.setattr(
        translation_tasks,
        "get_translator",
        lambda: fake_translator,
    )

    fake_job = SimpleNamespace(
        meta={},
        save_meta=lambda: None,
    )

    monkeypatch.setattr(
        translation_tasks,
        "get_current_job",
        lambda: fake_job,
    )

    result = translation_tasks.translate_document_task(
        document_id,
        "eng",
        "kin",
    )

    assert fake_translator.loaded is True
    assert fake_translator.batches == [
        ["Hello world.", "How are you?"],
        ["Good morning."],
    ]

    assert result["status"] == "completed"
    assert result["sentence_count"] == 3

    result_path = (
        translations_dir
        / f"{document_id}_eng_kin.json"
    )

    assert result_path.is_file()

    saved = json.loads(result_path.read_text(encoding="utf-8"))

    assert saved["document_id"] == document_id
    assert saved["source_language"] == "eng"
    assert saved["target_language"] == "kin"
    assert saved["sentence_count"] == 3
    assert len(saved["sentences"]) == 3
    assert "Translated: Hello world." in saved["translated_text"]

    assert fake_job.meta["stage"] == "completed"
    assert fake_job.meta["progress"] == 100
    assert fake_job.meta["sentences_done"] == 3
    assert fake_job.meta["total_sentences"] == 3


def test_get_translator_reuses_instance(monkeypatch):
    translation_tasks._translators.clear()

    created = []

    class FakeTranslator:
        def __init__(self, config):
            self.config = config
            created.append(self)

    monkeypatch.setattr(
        translation_tasks,
        "Translator",
        FakeTranslator,
    )

    monkeypatch.setenv(
        "STAGE2_TRANSLATION_MODEL",
        "test-model",
    )
    monkeypatch.setenv(
        "STAGE2_TRANSLATION_DEVICE",
        "cpu",
    )

    first = translation_tasks.get_translator()
    second = translation_tasks.get_translator()

    assert first is second
    assert len(created) == 1

    translation_tasks._translators.clear()
