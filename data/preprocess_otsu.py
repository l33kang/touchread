import cv2

image = cv2.imread("data/ocr-page-163.png")

if image is None:
    raise FileNotFoundError("Page 163 image not found")

gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

_, otsu = cv2.threshold(
    gray,
    0,
    255,
    cv2.THRESH_BINARY + cv2.THRESH_OTSU
)

cv2.imwrite("data/ocr-page-163-otsu.png", otsu)

print("Otsu image created successfully.")
