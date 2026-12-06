import re
import string
from pathlib import Path
from jiwer import cer, wer

data = Path("data")

def normalize(text):
    text = text.lower()
    text = re.sub(r"-\s*\n\s*", "", text)
    text = text.translate(str.maketrans("", "", string.punctuation + "«»…—–“”‘’"))
    return re.sub(r"\s+", " ", text).strip()

reference = normalize(
    (data / "ocr-page-163-reference.txt").read_text(encoding="utf-8")
)

versions = {
    "Original": "ocr-page-163-eng.txt",
    "Grayscale CLAHE": "ocr-page-163-grayscale.txt",
    "Adaptive threshold": "ocr-page-163-threshold.txt",
}

print("\nPAGE 163 PREPROCESSING COMPARISON")
print("=" * 65)
print(f"{'Version':<24}{'CER':>15}{'WER':>15}")

for name, filename in versions.items():
    prediction = normalize(
        (data / filename).read_text(encoding="utf-8")
    )

    print(f"{name:<24}{cer(reference, prediction):>14.4%}{wer(reference, prediction):>14.4%}")
