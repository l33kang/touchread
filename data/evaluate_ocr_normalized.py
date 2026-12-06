import re
import string
from pathlib import Path
from jiwer import cer, wer

DATA = Path("data")
PAGES = [54, 55, 119, 163, 197]

def strict_normalize(text):
    return re.sub(r"\s+", " ", text).strip().lower()

def normalized_text(text):
    text = text.lower()

    # Join words split by hyphens at line endings
    text = re.sub(r"-\s*\n\s*", "", text)

    # Normalize punctuation and whitespace
    text = text.translate(str.maketrans("", "", string.punctuation + "«»…—–“”‘’"))
    text = re.sub(r"\s+", " ", text)

    return text.strip()

experiments = {
    "Default English": "eng",
    "No dictionaries": "no-dict",
}

for name, suffix in experiments.items():
    strict_refs, strict_preds = [], []
    norm_refs, norm_preds = [], []

    print(f"\n{name}")
    print("=" * 65)

    for page in PAGES:
        ref = (DATA / f"ocr-page-{page}-reference.txt").read_text(encoding="utf-8")
        pred = (DATA / f"ocr-page-{page}-{suffix}.txt").read_text(encoding="utf-8")

        sr, sp = strict_normalize(ref), strict_normalize(pred)
        nr, np = normalized_text(ref), normalized_text(pred)

        strict_refs.append(sr)
        strict_preds.append(sp)
        norm_refs.append(nr)
        norm_preds.append(np)

        print(
            f"Page {page}: "
            f"Strict CER={cer(sr, sp):.4%}, Strict WER={wer(sr, sp):.4%} | "
            f"Normalized CER={cer(nr, np):.4%}, Normalized WER={wer(nr, np):.4%}"
        )

    sr, sp = " ".join(strict_refs), " ".join(strict_preds)
    nr, np = " ".join(norm_refs), " ".join(norm_preds)

    print("-" * 65)
    print(f"COMBINED STRICT:     CER={cer(sr, sp):.4%}, WER={wer(sr, sp):.4%}")
    print(f"COMBINED NORMALIZED: CER={cer(nr, np):.4%}, WER={wer(nr, np):.4%}")
