import re
import string
from pathlib import Path
from jiwer import cer, wer

DATA = Path("data")
PAGES = [54, 55, 119, 163, 197]

def normalize(text):
    text = text.lower()
    text = re.sub(r"-\s*\n\s*", "", text)
    text = text.translate(
        str.maketrans("", "", string.punctuation + "«»…—–“”‘’")
    )
    return re.sub(r"\s+", " ", text).strip()

experiments = {
    "Original": "eng",
    "Adaptive threshold": "threshold",
}

results = {}

for name, suffix in experiments.items():
    references = []
    predictions = []

    print(f"\n{name}")
    print("=" * 60)
    print(f"{'Page':<12}{'CER':>15}{'WER':>15}")

    for page in PAGES:
        reference = normalize(
            (DATA / f"ocr-page-{page}-reference.txt").read_text(encoding="utf-8")
        )
        prediction = normalize(
            (DATA / f"ocr-page-{page}-{suffix}.txt").read_text(encoding="utf-8")
        )

        references.append(reference)
        predictions.append(prediction)

        print(
            f"{page:<12}{cer(reference, prediction):>14.4%}"
            f"{wer(reference, prediction):>14.4%}"
        )

    combined_reference = " ".join(references)
    combined_prediction = " ".join(predictions)

    combined_cer = cer(combined_reference, combined_prediction)
    combined_wer = wer(combined_reference, combined_prediction)

    results[name] = (combined_cer, combined_wer)

    print("-" * 60)
    print(f"{'COMBINED':<12}{combined_cer:>14.4%}{combined_wer:>14.4%}")

print("\nFINAL COMPARISON")
print("=" * 60)

for name, (c, w) in results.items():
    print(f"{name:<25} CER={c:.4%}  WER={w:.4%}")
