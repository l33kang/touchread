import cv2
from pathlib import Path

source = Path("data/ocr-page-163.png")
image = cv2.imread(str(source))

if image is None:
    raise FileNotFoundError(source)

# 1. Grayscale
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

# 2. Grayscale + CLAHE contrast enhancement
clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
enhanced = clahe.apply(gray)

# 3. Adaptive thresholding
threshold = cv2.adaptiveThreshold(
    enhanced,
    255,
    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
    cv2.THRESH_BINARY,
    31,
    11
)

cv2.imwrite("data/ocr-page-163-grayscale.png", enhanced)
cv2.imwrite("data/ocr-page-163-threshold.png", threshold)

print("Created:")
print("1. Original: data/ocr-page-163.png")
print("2. Grayscale + CLAHE: data/ocr-page-163-grayscale.png")
print("3. Adaptive threshold: data/ocr-page-163-threshold.png")
