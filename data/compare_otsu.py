import re
import string
from pathlib import Path
from jiwer import cer, wer

def normalize(text):
    text = text.lower()
    text = re.sub(r"-\s*\n\s*", "", text)
    text = text.translate(
        str.maketrans("", "", string.punctuation + "«»…—–“”‘’")
    )
    return re.sub(r"\s+", " ", text).strip()

reference = normalize(
    Path("data/ocr-page-163-reference.txt").read_text(encoding="utf-8")
)

files = {
    "Original": "data/ocr-page-163-eng.txt",
    "Adaptive threshold": "data/ocr-page-163-threshold.txt",
    "Otsu threshold": "data/ocr-page-163-otsu.txt",
}

print("\nPAGE 163 COMPARISON")
print("=" * 60)

for name, filename in files.items():
    prediction = normalize(
        Path(filename).read_text(encoding="utf-8")
    )

    print(
        f"{name:<24} "
        f"CER: {cer(reference, prediction):.4%} | "
        f"WER: {wer(reference, prediction):.4%}"
    )
