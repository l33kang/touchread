"""Tests for Stage 2 TTS."""

import sys
import types

from app.stage2 import tts as tts_module
from app.stage2.tts import (
    TTSConfig,
    TTSEngine,
    get_tts_backend_status,
    list_available_voices,
)


def test_tts_config_defaults():
    config = TTSConfig()
    assert config.backend == "coqui"
    assert config.model_name == "tts_models/multilingual/multi-dataset/xtts_v2"
    assert config.language == "en"
    assert config.device == "auto"
    assert config.sample_rate == 22050
    assert config.split_sentences is True


def test_tts_config_custom():
    config = TTSConfig(
        backend="bark",
        model_name="custom/model",
        speaker="v2/en_speaker_0",
        language="en",
        output_dir="/tmp/tts",
    )
    assert config.backend == "bark"
    assert config.speaker == "v2/en_speaker_0"
    assert config.output_dir == "/tmp/tts"


def test_get_tts_backend_status():
    status = get_tts_backend_status()
    assert "coqui" in status
    assert "bark" in status
    assert "silero" in status
    assert "mms" in status
    assert "torch_audio" in status
    # Values are booleans
    assert all(isinstance(v, bool) for v in status.values())


def test_list_available_voices_coqui(monkeypatch):
    class FakeTTS:
        def __init__(self, model_name):
            self.model_name = model_name
            self.speakers = ["speaker_1", "speaker_2"]

    tts_package = types.ModuleType("TTS")
    tts_package.__path__ = []
    tts_api = types.ModuleType("TTS.api")
    tts_api.TTS = FakeTTS
    monkeypatch.setitem(sys.modules, "TTS", tts_package)
    monkeypatch.setitem(sys.modules, "TTS.api", tts_api)
    monkeypatch.setattr(tts_module, "COQUI_TTS_AVAILABLE", True)
    monkeypatch.setattr(tts_module, "_apply_xtts_compatibility", lambda: None)
    voices = list_available_voices("coqui")
    assert voices == ["speaker_1", "speaker_2"]


def test_list_available_voices_bark():
    voices = list_available_voices("bark")
    assert isinstance(voices, list)
    if voices:
        assert all(v.startswith("v2/") for v in voices)


def test_list_available_voices_silero():
    voices = list_available_voices("silero")
    assert isinstance(voices, list)
    if voices:
        assert "v3_en" in voices or "v4_en" in voices


class TestTTSEngine:
    """Integration tests for TTSEngine (require model download)."""

    def test_engine_init(self):
        config = TTSConfig(
            backend="coqui",
            device="cpu",
            output_dir="/tmp/tts_test",
        )
        engine = TTSEngine(config)
        assert engine.config.backend == "coqui"
        assert engine._model is None  # Lazy loading

    # Note: Actual synthesis tests require downloading models
    # and are better run as integration tests separately