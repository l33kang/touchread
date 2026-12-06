
import easyocr
import json
import time
from pathlib import Path

reader = easyocr.Reader(["en"], gpu=False)

pages = [
    "page-17",
    "page-18",
    "page-19",
]

input_dir = Path("/data/real-scans/retake")
output_dir = Path("/data/easyocr-results")
output_dir.mkdir(parents=True, exist_ok=True)

for page in pages:
    image_path = input_dir / f"{page}.webp"

    start = time.perf_counter()

    results = reader.readtext(
        str(image_path),
        detail=1,
        paragraph=False
    )

    elapsed = time.perf_counter() - start

    words = []

    for box, text, confidence in results:
        words.append({
            "text": text,
            "confidence": float(confidence),
            "bounding_box":  [
    [int(coordinate) for coordinate in point]
    for point in box
]
        })

    output = {
        "engine": "EasyOCR",
        "language_model": "en",
        "page": page,
        "processing_time_seconds": round(elapsed, 3),
        "detected_regions": len(words),
        "results": words
    }

    output_path = output_dir / f"{page}.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)

    print(
        f"{page}: {len(words)} regions, "
        f"{elapsed:.2f}s, saved to {output_path}"
    )
