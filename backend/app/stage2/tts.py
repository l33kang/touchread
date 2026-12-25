"""Text-to-Speech synthesis for Stage 2 pipeline.

Supports multiple TTS backends with a unified interface.
"""
import importlib.util
import logging
import os
import tempfile
import time
import types
import typing
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

logger = logging.getLogger(__name__)

# Optional imports
try:
    import torch
    import torchaudio
    TORCH_AUDIO_AVAILABLE = True
except ImportError:
    TORCH_AUDIO_AVAILABLE = False

COQUI_TTS_AVAILABLE = importlib.util.find_spec("TTS") is not None

try:
    from bark import generate_audio, SAMPLE_RATE as BARK_SAMPLE_RATE
    BARK_AVAILABLE = True
except ImportError:
    BARK_AVAILABLE = False

try:
    import silero
    SILERO_AVAILABLE = True
except ImportError:
    SILERO_AVAILABLE = False

try:
    import transformers
    MMS_AVAILABLE = True
except ImportError:
    MMS_AVAILABLE = False

def _apply_xtts_compatibility() -> None:
    """Apply compatibility fixes required by XTTS v2 on Python 3.12."""
    if not COQUI_TTS_AVAILABLE or not TORCH_AUDIO_AVAILABLE:
        return

    import coqpit.coqpit as coqpit_module

    # Coqpit 0.0.17 compatibility with Python 3.12 union types.
    coqpit_module.is_union = (
        lambda t: typing.get_origin(t) in (typing.Union, types.UnionType)
    )

    if not getattr(coqpit_module._deserialize, "_xtts_compatibility_applied", False):
        # Coqpit 0.0.17 can pass typing objects into issubclass()
        # during XTTS configuration deserialization.
        original_deserialize = coqpit_module._deserialize

        def safe_deserialize(value, field_type):
            if not isinstance(field_type, type):
                if typing.get_origin(field_type) is not None:
                    origin = typing.get_origin(field_type)
                    if origin is list:
                        return coqpit_module._deserialize_list(value, field_type)
                    if origin is dict:
                        return coqpit_module._deserialize_dict(value)
                    if origin in (typing.Union, types.UnionType):
                        return coqpit_module._deserialize_union(value, field_type)
            return original_deserialize(value, field_type)

        safe_deserialize._xtts_compatibility_applied = True
        coqpit_module._deserialize = safe_deserialize

    # Allow XTTS configuration classes to be loaded by newer PyTorch
    # safe deserialization rules.
    from TTS.tts.configs.xtts_config import XttsConfig
    from TTS.tts.models.xtts import XttsAudioConfig, XttsArgs
    from TTS.config.shared_configs import BaseDatasetConfig

    torch.serialization.add_safe_globals([
        XttsConfig,
        XttsAudioConfig,
        BaseDatasetConfig,
        XttsArgs,
    ])


@dataclass
class TTSResult:
    """Result of TTS synthesis."""
    audio_path: str
    text: str
    language: str
    speaker: Optional[str]
    sample_rate: int
    duration_seconds: float
    latency_ms: int
    backend: str
    model_name: str


@dataclass
class TTSConfig:
    """Configuration for TTS synthesis."""
    backend: str = "coqui"  # "coqui", "bark", "silero", "mms", "auto"
    model_name: str = "tts_models/multilingual/multi-dataset/xtts_v2"
    speaker: Optional[str] = None
    language: str = "en"
    device: str = "auto"
    sample_rate: int = 22050
    output_dir: Optional[str] = None
    speed: float = 1.0
    split_sentences: bool = True
    max_sentence_length: int = 500


class TTSEngine:
    """Unified TTS engine supporting multiple backends."""

    def __init__(self, config: Optional[TTSConfig] = None):
        self.config = config or TTSConfig()
        self._model = None
        self._device = None
        self._mms_processor = None
        self._output_dir = Path(self.config.output_dir) if self.config.output_dir else None

        if self._output_dir:
            self._output_dir.mkdir(parents=True, exist_ok=True)

    def _get_device(self) -> str:
        """Determine compute device."""
        if self.config.device != "auto":
            return self.config.device

        if TORCH_AUDIO_AVAILABLE and torch.cuda.is_available():
            return "cuda"
        elif TORCH_AUDIO_AVAILABLE and hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        return "cpu"

    def _load_coqui(self) -> None:
        """Load Coqui TTS model."""
        if not COQUI_TTS_AVAILABLE:
            raise RuntimeError("Coqui TTS not installed. Install with: pip install coqui-tts")

        try:
            from TTS.api import TTS
        except Exception as exc:
            raise RuntimeError(f"Coqui TTS could not be loaded: {exc}") from exc

        _apply_xtts_compatibility()

        self._device = self._get_device()
        logger.info(f"Loading Coqui TTS model: {self.config.model_name} on {self._device}")

        self._model = TTS(self.config.model_name).to(self._device)

        # Log available speakers for XTTS
        if hasattr(self._model, "speakers") and self._model.speakers:
            logger.info(f"Available speakers: {self._model.speakers[:10]}...")

    def _load_bark(self) -> None:
        """Load Bark model."""
        if not BARK_AVAILABLE:
            raise RuntimeError("Bark not installed. Install with: pip install bark")

        self._device = self._get_device()
        logger.info(f"Loading Bark on {self._device}")

        # Bark loads lazily on first generation
        os.environ["SUNO_OFFLOAD_CPU"] = "true" if self._device == "cpu" else "false"

    def _load_silero(self) -> None:
        """Load Silero model."""
        if not SILERO_AVAILABLE:
            raise RuntimeError("Silero not installed. Install with: pip install silero")

        self._device = self._get_device()
        logger.info(f"Loading Silero on {self._device}")

        self._model, _ = torch.hub.load(
            repo_or_dir="snakers4/silero-models",
            model="silero_tts",
            language=self.config.language,
            speaker=self.config.speaker or "v3_en",
        )
        self._model.to(self._device)

    def _load_mms(self) -> None:
        """Load a Hugging Face MMS VITS model."""
        if not MMS_AVAILABLE:
            raise RuntimeError("MMS TTS requires the transformers package.")

        import torch

        # MMS checkpoints may use the legacy torch.nn.utils.weight_norm
        # representation. Temporarily hide the newer parametrizations API
        # while Transformers loads the legacy checkpoint, then restore it.
        original_weight_norm = getattr(
            torch.nn.utils.parametrizations,
            "weight_norm",
            None,
        )
        weight_norm_removed = False
        try:
            if original_weight_norm is not None:
                delattr(torch.nn.utils.parametrizations, "weight_norm")
                weight_norm_removed = True

            from transformers import AutoProcessor, VitsModel

            model_name = self.config.model_name
            if not model_name or model_name == TTSConfig().model_name:
                if self.config.language in ("kin",):
                    model_name = "facebook/mms-tts-kin"
                elif self.config.language in ("eng", "en"):
                    model_name = "facebook/mms-tts-eng"
                else:
                    raise ValueError(
                        f"Specify an MMS model_name for language {self.config.language!r}."
                    )

            self._device = self._get_device()
            self._mms_processor = AutoProcessor.from_pretrained(model_name)
            self._model = VitsModel.from_pretrained(model_name).to(self._device)
            self.config.model_name = model_name
            self.config.sample_rate = self._model.config.sampling_rate
            logger.info(
                "MMS TTS loaded: model=%s device=%s sample_rate=%s",
                model_name,
                self._device,
                self.config.sample_rate,
            )
        finally:
            if weight_norm_removed:
                torch.nn.utils.parametrizations.weight_norm = original_weight_norm

    def _ensure_model(self) -> None:
        """Load model if not already loaded."""
        if self._model is not None:
            return

        backend = self.config.backend.lower()
        if backend == "auto":
            # Try backends in order of preference
            if COQUI_TTS_AVAILABLE:
                backend = "coqui"
            elif BARK_AVAILABLE:
                backend = "bark"
            elif SILERO_AVAILABLE:
                backend = "silero"
            else:
                raise RuntimeError(
                    "No TTS backend available. Install coqui-tts, bark, silero, "
                    "or transformers for MMS."
                )

        self.config.backend = backend

        if backend == "coqui":
            self._load_coqui()
        elif backend == "bark":
            self._load_bark()
        elif backend == "silero":
            self._load_silero()
        elif backend == "mms":
            self._load_mms()
        else:
            raise ValueError(f"Unknown TTS backend: {backend}")

    def _get_output_path(self, prefix: str = "tts") -> str:
        """Generate output file path."""
        if self._output_dir:
            import uuid
            return str(self._output_dir / f"{prefix}_{uuid.uuid4().hex[:8]}.wav")
        else:
            fd, path = tempfile.mkstemp(suffix=".wav", prefix=f"{prefix}_")
            os.close(fd)
            return path

    def synthesize(
        self,
        text: str,
        language: Optional[str] = None,
        speaker: Optional[str] = None,
        speed: Optional[float] = None,
        filename: Optional[str] = None,
    ) -> TTSResult:
        """Synthesize speech from text."""
        if not text or not text.strip():
            raise ValueError("Empty text provided for TTS")

        self._ensure_model()

        lang = language or self.config.language
        spk = speaker or self.config.speaker
        spd = speed if speed is not None else self.config.speed

        if filename is None:
            output_path = self._get_output_path()
        else:
            if Path(filename).name != filename or "/" in filename or "\\" in filename:
                raise ValueError("filename must be a file name, not a path")
            output_dir = self._output_dir or Path.cwd()
            output_path = str(output_dir / filename)
        start = time.time()

        backend = self.config.backend.lower()

        if backend == "coqui":
            result = self._synthesize_coqui(text, lang, spk, output_path, spd)
        elif backend == "bark":
            result = self._synthesize_bark(text, lang, spk, output_path, spd)
        elif backend == "silero":
            result = self._synthesize_silero(text, lang, spk, output_path, spd)
        elif backend == "mms":
            self._synthesize_mms(text, output_path)
        else:
            raise ValueError(f"Unknown backend: {backend}")

        latency = int((time.time() - start) * 1000)

        # Get duration
        duration = self._get_audio_duration(output_path)

        return TTSResult(
            audio_path=output_path,
            text=text,
            language=lang,
            speaker=spk,
            sample_rate=self.config.sample_rate,
            duration_seconds=duration,
            latency_ms=latency,
            backend=backend,
            model_name=self.config.model_name,
        )

    def _synthesize_coqui(
        self,
        text: str,
        language: str,
        speaker: Optional[str],
        output_path: str,
        speed: float,
    ) -> None:
        """Synthesize using Coqui TTS."""
        # Handle sentence splitting for long texts
        if self.config.split_sentences and len(text) > self.config.max_sentence_length:
            from app.stage2.sentences import prepare_for_tts
            sentences = prepare_for_tts(text, language, self.config.max_sentence_length)
            text = " ".join(sentences)

        # XTTS v2 and similar models
        if hasattr(self._model, "tts_to_file"):
            self._model.tts_to_file(
                text=text,
                file_path=output_path,
                speaker=speaker,
                language=language,
                speed=speed,
            )
        else:
            # Generic TTS models
            wav = self._model.tts(
                text=text,
                speaker=speaker,
                language=language,
                speed=speed,
            )
            import soundfile as sf
            sf.write(output_path, wav, self.config.sample_rate)

    def _synthesize_bark(
        self,
        text: str,
        language: str,
        speaker: Optional[str],
        output_path: str,
        speed: float,
    ) -> None:
        """Synthesize using Bark."""
        # Bark uses voice presets
        voice_preset = speaker or "v2/en_speaker_6"

        # Generate audio
        audio_array = generate_audio(
            text,
            history_prompt=voice_preset,
        )

        # Save
        import soundfile as sf
        sf.write(output_path, audio_array, BARK_SAMPLE_RATE)

        # Resample if needed
        if BARK_SAMPLE_RATE != self.config.sample_rate:
            import librosa
            y, sr = librosa.load(output_path, sr=BARK_SAMPLE_RATE)
            y_resampled = librosa.resample(y, orig_sr=sr, target_sr=self.config.sample_rate)
            sf.write(output_path, y_resampled, self.config.sample_rate)

    def _synthesize_silero(
        self,
        text: str,
        language: str,
        speaker: Optional[str],
        output_path: str,
        speed: float,
    ) -> None:
        """Synthesize using Silero."""
        spk = speaker or "v3_en"

        audio = self._model.apply_tts(
            texts=[text],
            speaker=spk,
            sample_rate=self.config.sample_rate,
            put_accent=True,
            put_yo=True,
        )

        import soundfile as sf
        sf.write(output_path, audio[0].numpy(), self.config.sample_rate)

    def _synthesize_mms(self, text: str, output_path: str) -> None:
        """Synthesize using Hugging Face MMS VITS."""
        import soundfile as sf
        import torch

        if self._model is None or self._mms_processor is None:
            raise RuntimeError("MMS model is not loaded.")

        inputs = self._mms_processor(text=text, return_tensors="pt")
        inputs = {key: value.to(self._device) for key, value in inputs.items()}
        with torch.no_grad():
            output = self._model(**inputs)
        waveform = output.waveform[0].detach().cpu().float().numpy()
        sf.write(output_path, waveform, self.config.sample_rate)

    def _get_audio_duration(self, audio_path: str) -> float:
        """Get audio duration in seconds."""
        try:
            import soundfile as sf
            info = sf.info(audio_path)
            return info.duration
        except Exception:
            # Fallback: estimate from file size
            size = os.path.getsize(audio_path)
            # Rough estimate for 16-bit mono WAV
            return size / (self.config.sample_rate * 2)

    def synthesize_batch(
        self,
        texts: list[str],
        language: Optional[str] = None,
        speaker: Optional[str] = None,
    ) -> list[TTSResult]:
        """Synthesize multiple texts."""
        return [self.synthesize(t, language, speaker) for t in texts]

    def synthesize_sentences(
        self,
        sentences: list[str],
        language: Optional[str] = None,
        speaker: Optional[str] = None,
        output_dir: Optional[str] = None,
    ) -> list[TTSResult]:
        """Synthesize each sentence to a separate file."""
        if output_dir:
            out_dir = Path(output_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
        else:
            out_dir = self._output_dir or Path(tempfile.gettempdir())

        results = []
        for i, sent in enumerate(sentences):
            if not sent.strip():
                continue

            # Custom output path for each sentence
            old_output_dir = self._output_dir
            self._output_dir = out_dir

            result = self.synthesize(sent, language, speaker)
            results.append(result)

            self._output_dir = old_output_dir

        return results


def synthesize_speech(
    text: str,
    language: str = "en",
    backend: str = "coqui",
    model_name: str = "tts_models/multilingual/multi-dataset/xtts_v2",
    speaker: Optional[str] = None,
    output_path: Optional[str] = None,
    device: str = "auto",
) -> TTSResult:
    """Convenience function for single TTS synthesis."""
    config = TTSConfig(
        backend=backend,
        model_name=model_name,
        speaker=speaker,
        language=language,
        device=device,
        output_dir=str(Path(output_path).parent) if output_path else None,
    )
    engine = TTSEngine(config)
    result = engine.synthesize(text, language, speaker)

    # Move to desired output path if specified
    if output_path and result.audio_path != output_path:
        import shutil
        shutil.move(result.audio_path, output_path)
        result.audio_path = output_path

    return result


def synthesize_long_form(
    text: str,
    language: str = "en",
    backend: str = "coqui",
    model_name: str = "tts_models/multilingual/multi-dataset/xtts_v2",
    speaker: Optional[str] = None,
    output_path: str = "output.wav",
    device: str = "auto",
    max_sentence_length: int = 500,
) -> TTSResult:
    """Synthesize long-form text with sentence-level chunking."""
    from app.stage2.sentences import prepare_for_tts

    config = TTSConfig(
        backend=backend,
        model_name=model_name,
        speaker=speaker,
        language=language,
        device=device,
        split_sentences=True,
        max_sentence_length=max_sentence_length,
    )
    engine = TTSEngine(config)

    # Prepare sentences
    sentences = prepare_for_tts(text, language, max_sentence_length)

    # Synthesize each sentence
    audio_segments = []
    for sent in sentences:
        result = engine.synthesize(sent, language, speaker)
        audio_segments.append(result.audio_path)

    # Concatenate audio files
    import soundfile as sf
    import numpy as np

    combined_audio = []
    sample_rate = None

    for seg_path in audio_segments:
        data, sr = sf.read(seg_path)
        if sample_rate is None:
            sample_rate = sr
        elif sr != sample_rate:
            import librosa
            data = librosa.resample(data, orig_sr=sr, target_sr=sample_rate)
        combined_audio.append(data)

    if combined_audio:
        final_audio = np.concatenate(combined_audio)
        sf.write(output_path, final_audio, sample_rate)
        duration = len(final_audio) / sample_rate
    else:
        duration = 0.0

    return TTSResult(
        audio_path=output_path,
        text=text,
        language=language,
        speaker=speaker,
        sample_rate=sample_rate or config.sample_rate,
        duration_seconds=duration,
        latency_ms=0,
        backend=backend,
        model_name=model_name,
    )


def list_available_voices(backend: str = "coqui", model_name: str = "") -> list[str]:
    """List available voices/speakers for a backend."""
    if backend == "coqui" and COQUI_TTS_AVAILABLE:
        try:
            from TTS.api import TTS
            _apply_xtts_compatibility()
            tts = TTS(model_name or "tts_models/multilingual/multi-dataset/xtts_v2")
            if hasattr(tts, "speakers"):
                return tts.speakers or []
        except Exception:
            logger.exception("Failed to load Coqui voices")
            return []
    elif backend == "silero" and SILERO_AVAILABLE:
        return ["v3_en", "v3_en_indic", "v4_en", "v3_de", "v3_fr", "v3_es", "v3_ru"]
    elif backend == "bark" and BARK_AVAILABLE:
        return [
            "v2/en_speaker_0", "v2/en_speaker_1", "v2/en_speaker_2",
            "v2/en_speaker_3", "v2/en_speaker_4", "v2/en_speaker_5",
            "v2/en_speaker_6", "v2/en_speaker_7", "v2/en_speaker_8",
            "v2/en_speaker_9",
        ]
    return []


def get_tts_backend_status() -> dict:
    """Get status of available TTS backends."""
    return {
        "coqui": COQUI_TTS_AVAILABLE,
        "bark": BARK_AVAILABLE,
        "silero": SILERO_AVAILABLE,
        "mms": MMS_AVAILABLE,
        "torch_audio": TORCH_AUDIO_AVAILABLE,
    }