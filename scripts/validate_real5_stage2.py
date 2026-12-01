import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ocr_engine import extract_document
from app.stage2.preprocess import preprocess_document
from app.stage2.sentences import segment_sentences, prepare_for_tts
from app.stage2.normalize import normalize_for_tts


PDF = Path("/data/Byakumarira-iki.pdf")
OUT = Path("/data/eval/results/real5_stage2")
OUT.mkdir(parents=True, exist_ok=True)

PAGES = [54, 55, 119, 163, 197]


def render_page(page_number: int, output_path: Path):
    prefix = output_path.with_suffix("")

    command = [
        "gs",
        "-q",
        "-dSAFER",
        "-dBATCH",
        "-dNOPAUSE",
        "-sDEVICE=pnggray",
        "-r300",
        f"-dFirstPage={page_number}",
        f"-dLastPage={page_number}",
        f"-sOutputFile={prefix}-%d.png",
        str(PDF),
    ]

    subprocess.run(command, check=True)

    rendered = Path(f"{prefix}-{page_number}.png")

    if not rendered.exists():
        # Ghostscript may number the output from 1 when rendering a single page.
        rendered = Path(f"{prefix}-1.png")

    if not rendered.exists():
        raise FileNotFoundError(
            f"Ghostscript did not create an image for page {page_number}"
        )

    rendered.replace(output_path)


def main():
    for index, page_number in enumerate(PAGES, start=1):
        print("\n" + "=" * 70)
        print(f"PAGE {page_number}")
        print("=" * 70)

        image_path = OUT / f"page_{index:02d}.png"
        ocr_path = OUT / f"page_{index:02d}_ocr.json"
        normalized_path = OUT / f"page_{index:02d}_normalized.txt"
        sentences_path = OUT / f"page_{index:02d}_sentences.json"

        print("Rendering page...")
        render_page(page_number, image_path)

        print("Running OCR...")
        ocr = extract_document(
            str(image_path),
            languages="kin",
        )

        with open(ocr_path, "w", encoding="utf-8") as f:
            json.dump(
                ocr,
                f,
                indent=2,
                ensure_ascii=False,
            )

        print(f"OCR characters: {len(ocr['text'])}")
        print(f"OCR blocks: {len(ocr['blocks'])}")

        print("Running Stage 2 preprocessing...")
        processed = preprocess_document(
            ocr_data=ocr,
            document_id=f"real5_page_{index}",
            language="kin",
        )

        full_text = processed.get_all_text()

        print("Running TTS normalization...")
        normalized = normalize_for_tts(
            full_text,
            language="kin",
        )

        print("Running sentence segmentation...")
        sentences = segment_sentences(
            normalized,
            language="kin",
        )

        sentences = prepare_for_tts(
            sentences,
            language="kin",
            max_sentence_length=500,
        )

        print(f"Processed characters: {len(full_text)}")
        print(f"Normalized characters: {len(normalized)}")
        print(f"Sentences: {len(sentences)}")

        print("\nFirst 5 sentences:")
        for n, sentence in enumerate(sentences[:5], start=1):
            print(f"{n}. {sentence}")

        with open(normalized_path, "w", encoding="utf-8") as f:
            f.write(normalized)

        with open(sentences_path, "w", encoding="utf-8") as f:
            json.dump(
                sentences,
                f,
                indent=2,
                ensure_ascii=False,
            )

    print("\n" + "=" * 70)
    print("REAL-DOCUMENT VALIDATION COMPLETE")
    print(f"Results saved to: {OUT}")
    print("=" * 70)


if __name__ == "__main__":
    main()