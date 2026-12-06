
import json
from pathlib import Path

results_dir = Path("data/easyocr-results")

for path in sorted(results_dir.glob("*.json")):
    with open(path, encoding="utf-8") as file:
        data = json.load(file)

    confidences = [
        item["confidence"]
        for item in data["results"]
    ]

    average = sum(confidences) / len(confidences) if confidences else 0

    print(f"\n{data['page']}")
    print(f"Detected regions: {data['detected_regions']}")
    print(f"Processing time: {data['processing_time_seconds']} seconds")
    print(f"Average confidence: {average:.3f}")
    print(f"High confidence (>= 0.8): {sum(c >= 0.8 for c in confidences)}")
    print(f"Low confidence (< 0.5): {sum(c < 0.5 for c in confidences)}")
