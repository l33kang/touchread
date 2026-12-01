import json
from pathlib import Path

from pypdf import PdfReader

from app.stage2.preprocess import preprocess_document
from app.stage2.normalize import normalize_for_tts
from app.stage2.sentences import prepare_for_tts


PDF = Path("data/Byakumarira-iki.pdf")
OUT = Path("eval/results/real5_stage2")
OUT.mkdir(parents=True, exist_ok=True)

PAGES = [54, 55, 119, 163, 197]


def make_ocr_data(text: str, page_number: int, index: int) -> dict:
    return {
        "languages": ["kin"],
        "pages": [
            {
                "page": page_number,
                "width": 0,
                "height": 0,
                "blocks": [
                    {
                        "id": f"real5-b{index}",
                        "type": "text",
                        "bbox": [0, 0, 0, 0],
                        "paragraphs": [
                            {
                                "id": f"real5-p{index}",
                                "bbox": [0, 0, 0, 0],
                                "lines": [
                                    {
                                        "id": f"real5-l{index}",
                                        "bbox": [0, 0, 0, 0],
                                        "words": [
                                            {
                                                "id": f"real5-w{index}",
                                                "text": text,
                                                "bbox": [0, 0, 0, 0],
                                                "conf": 100.0,
                                                "corrected": False,
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ],
        "text": text,
    }


def main():
    reader = PdfReader(str(PDF))

    for index, page_number in enumerate(PAGES, start=1):
        print(f"\n{'=' * 60}")
        print(f"PAGE {page_number}")
        print(f"{'=' * 60}")

        raw_text = reader.pages[page_number - 1].extract_text() or ""

        print(f"Raw characters: {len(raw_text)}")

        ocr_data = make_ocr_data(
            raw_text,
            page_number,
            index,
        )

        print("Running Stage 2 preprocessing...")
        processed = preprocess_document(
            ocr_data=ocr_data,
            document_id=f"real5_page_{page_number}",
            language="kin",
        )

        full_text = processed.get_all_text()

        print("Running TTS normalization...")
        normalized = normalize_for_tts(
            full_text,
            language="kin",
        )

        print("Running TTS sentence preparation...")
        sentences = prepare_for_tts(
            normalized,
            language="kin",
            max_sentence_length=500,
        )

        print(f"Processed characters: {len(full_text)}")
        print(f"Normalized characters: {len(normalized)}")
        print(f"Sentences: {len(sentences)}")

        print("\nFirst 5 sentences:")
        for n, sentence in enumerate(sentences[:5], start=1):
            print(f"{n}. {sentence}")

        (OUT / f"page_{page_number}_raw.txt").write_text(
            raw_text,
            encoding="utf-8",
        )

        (OUT / f"page_{page_number}_normalized.txt").write_text(
            normalized,
            encoding="utf-8",
        )

        (OUT / f"page_{page_number}_sentences.json").write_text(
            json.dumps(
                sentences,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    print(f"\nValidation complete.")
    print(f"Results: {OUT}")


if __name__ == "__main__":
    main()
