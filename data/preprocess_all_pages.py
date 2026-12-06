import cv2
from pathlib import Path

pages = [54, 55, 119, 197]

for page in pages:
    source = Path(f"data/ocr-page-{page}.png")
    image = cv2.imread(str(source))

    if image is None:
        raise FileNotFoundError(source)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    enhanced = clahe.apply(gray)

    threshold = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11
    )

    output = f"data/ocr-page-{page}-threshold.png"
    cv2.imwrite(output, threshold)
    print(f"Created {output}")
