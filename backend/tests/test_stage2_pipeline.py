"""Tests for Stage 2 pipeline."""

import json
import tempfile
from pathlib import Path

from app.stage2.pipeline import (
    PipelineConfig,
    PipelineResult,
    ReadingPipeline,
)
from app.stage2.preprocess import preprocess_document, save_processed_document


def create_mock_ocr_json(tmp_path: Path) -> str:
    """Create a mock OCR JSON for testing."""
    ocr_data = {
        "schema_version": 1,
        "document_id": "test-doc-123",
        "languages": ["eng"],
        "pages": [
            {
                "page": 1,
                "width": 600,
                "height": 800,
                "dpi": 300,
                "image_path": "",
                "blocks": [
                    {
                        "id": "b1",
                        "type": "text",
                        "bbox": [50, 50, 550, 750],
                        "paragraphs": [
                            {
                                "id": "p1",
                                "lines": [
                                    {
                                        "id": "l1",
                                        "bbox": [50, 50, 550, 80],
                                        "words": [
                                            {"id": "w1", "text": "Chapter", "bbox": [50, 50, 120, 80], "conf": 95.0, "corrected": False},
                                            {"id": "w2", "text": "One", "bbox": [130, 50, 180, 80], "conf": 95.0, "corrected": False},
                                        ],
                                    },
                                    {
                                        "id": "l2",
                                        "bbox": [50, 100, 550, 130],
                                        "words": [
                                            {"id": "w3", "text": "This", "bbox": [50, 100, 100, 130], "conf": 90.0, "corrected": False},
                                            {"id": "w4", "text": "is", "bbox": [110, 100, 130, 130], "conf": 90.0, "corrected": False},
                                            {"id": "w5", "text": "a", "bbox": [140, 100, 150, 130], "conf": 90.0, "corrected": False},
                                            {"id": "w6", "text": "test.", "bbox": [160, 100, 220, 130], "conf": 90.0, "corrected": False},
                                        ],
                                    },
                                ],
                            },
                        ],
                    },
                ],
            },
        ],
    }

    json_path = tmp_path / "ocr_result.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(ocr_data, f)

    return str(json_path)


def test_pipeline_config():
    config = PipelineConfig(
        document_id="test-123",
        source_language="en",
        target_language="kin",
    )
    assert config.document_id == "test-123"
    assert config.source_language == "en"
    assert config.target_language == "kin"
    assert config.translation_model == "facebook/nllb-200-distilled-600M"
    assert config.tts_backend == "coqui"


def test_pipeline_result():
    result = PipelineResult(
        document_id="test-123",
        source_language="en",
        target_language="kin",
    )
    assert result.document_id == "test-123"
    assert result.source_language == "en"
    assert result.target_language == "kin"
    assert result.translations == []
    assert result.tts_results == []


def test_preprocess_document():
    """Test preprocessing with mock OCR data."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        ocr_path = create_mock_ocr_json(tmp_path)

        processed = preprocess_document(
            ocr_data=json.loads(Path(ocr_path).read_text()),
            document_id="test-doc-123",
            language="eng",
        )

        assert processed.document_id == "test-doc-123"
        assert processed.language == "eng"
        assert len(processed.sections) >= 1
        assert len(processed.elements) >= 1

        # Save and reload
        save_path = tmp_path / "processed.json"
        save_processed_document(processed, str(save_path))

        assert save_path.exists()


class TestReadingPipeline:
    """Integration tests for ReadingPipeline (require models)."""

    def test_pipeline_init(self):
        config = PipelineConfig(
            document_id="test-123",
            source_language="en",
            target_language="kin",
            output_dir="/tmp/pipeline_test",
        )
        pipeline = ReadingPipeline(config)
        assert pipeline.config.document_id == "test-123"
        assert pipeline.output_dir.exists()

    # Note: Full pipeline tests require translation and TTS models
    # Run as integration tests separately