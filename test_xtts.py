import types
import typing
import torch
import coqpit.coqpit as c

c.is_union = lambda t: typing.get_origin(t) in (typing.Union, types.UnionType)

from TTS.tts.configs.xtts_config import XttsConfig
from TTS.tts.models.xtts import XttsAudioConfig, XttsArgs
from TTS.config.shared_configs import BaseDatasetConfig

torch.serialization.add_safe_globals([
    XttsConfig,
    XttsAudioConfig,
    BaseDatasetConfig,
    XttsArgs,
])

from TTS.api import TTS

print("Loading XTTS...")
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")

print("Synthesizing...")
tts.tts_to_file(
    text="Hello, this is a test of the readablePDF accessible reading system.",
    speaker="Ana Florence",
    language="en",
    file_path="/tmp/xtts-cache-test.wav",
)

print("AUDIO GENERATION: OK")
