import importlib.util
import sys
from pathlib import Path


adapter_path = (
    Path(__file__).resolve().parent
    / "backend"
    / "app"
    / "stage2"
    / "mbaza_tts.py"
)
spec = importlib.util.spec_from_file_location("mbaza_tts_adapter", adapter_path)
if spec is None or spec.loader is None:
    raise ImportError(f"Could not load Mbaza adapter from {adapter_path}")
adapter_module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = adapter_module
spec.loader.exec_module(adapter_module)
MbazaTTS = adapter_module.MbazaTTS

engine = MbazaTTS()
result = engine.synthesize(
    "Urakoze cyane.",
    lang="kin",
)
print("Generation:", result.generation_seconds)
print("Duration:", result.duration_seconds)
print("Sample rate:", result.sample_rate)
print("Bytes:", len(result.audio_bytes))

output_path = Path("mbaza-adapter-test.wav")
output_path.write_bytes(result.audio_bytes)
print(f"Saved: {output_path}")
