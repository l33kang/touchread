import re
from pathlib import Path
from jiwer import cer, wer

DATA = Path("data")
PAGES = [54, 55, 119, 163, 197]

def normalize(text):
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()

experiments = {
    "Default English": "eng",
    "No dictionaries": "no-dict",
}

all_results = {}

for experiment, suffix in experiments.items():
    references = []
    predictions = []

    print(f"\n{experiment}")
    print("=" * 55)
    print(f"{'Page':<12}{'CER':>15}{'WER':>15}")

    for page in PAGES:
        reference_file = DATA / f"ocr-page-{page}-reference.txt"
        prediction_file = DATA / f"ocr-page-{page}-{suffix}.txt"

        reference = normalize(reference_file.read_text(encoding="utf-8"))
        prediction = normalize(prediction_file.read_text(encoding="utf-8"))

        references.append(reference)
        predictions.append(prediction)

        print(f"{page:<12}{cer(reference, prediction):>14.4%}{wer(reference, prediction):>14.4%}")

    combined_reference = " ".join(references)
    combined_prediction = " ".join(predictions)

    combined_cer = cer(combined_reference, combined_prediction)
    combined_wer = wer(combined_reference, combined_prediction)

    all_results[experiment] = (combined_cer, combined_wer)

    print("-" * 55)
    print(f"{'COMBINED':<12}{combined_cer:>14.4%}{combined_wer:>14.4%}")

print("\nFINAL COMPARISON")
print("=" * 55)
print(f"{'Experiment':<22}{'CER':>15}{'WER':>15}")

for name, (character_error, word_error) in all_results.items():
    print(f"{name:<22}{character_error:>14.4%}{word_error:>14.4%}")
