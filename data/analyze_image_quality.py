import cv2
import numpy as np
from pathlib import Path

pages = [54, 55, 119, 163, 197]

print(f"{'Page':<10}{'Brightness':>14}{'Contrast':>14}{'Sharpness':>14}")
print("-" * 55)

for page in pages:
    image = cv2.imread(f"data/ocr-page-{page}.png")

    if image is None:
        raise FileNotFoundError(f"Page {page} not found")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    brightness = np.mean(gray)
    contrast = np.std(gray)
    sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()

    print(
        f"{page:<10}{brightness:>14.2f}"
        f"{contrast:>14.2f}{sharpness:>14.2f}"
    )
