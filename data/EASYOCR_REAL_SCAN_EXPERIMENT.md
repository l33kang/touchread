\# EasyOCR Evaluation on Real Kinyarwanda Book Scans



\## 1. Objective



Evaluate EasyOCR as an alternative to Tesseract for recognizing Kinyarwanda text in photographed book pages.



\## 2. Experimental Environment



\- Engine: EasyOCR 1.7.2

\- Recognition language: English (`en`)

\- Framework: PyTorch 2.15.0

\- Execution: Docker

\- Hardware: CPU inference

\- GPU acceleration: Disabled



\## 3. Results



| Metric | Page 17 | Page 18 | Page 19 |

|---|---:|---:|---:|

| Detected regions | 73 | 80 | 119 |

| Processing time (seconds) | 18.237 | 17.254 | 19.024 |

| Average confidence | 0.798 | 0.830 | 0.811 |

| High confidence (≥0.8) | 40 | 48 | 73 |

| Low confidence (<0.5) | 4 | 2 | 11 |



\## 4. Observations



\- EasyOCR produced relatively continuous text in several paragraphs.

\- Page 18 achieved the highest average confidence.

\- Page 19 produced the largest number of detected text regions.

\- Page 19 also had the highest number of low-confidence detections.

\- Recognition errors and fragmented detections remain present.



\## 5. Limitations



Confidence scores are not equivalent to OCR accuracy. No verified human transcription was available for calculating Character Error Rate (CER) or Word Error Rate (WER).



The English recognition model is not a dedicated Kinyarwanda recognition model.



\## 6. Conclusion



EasyOCR demonstrates potential as an alternative to Tesseract for the tested photographs. However, its actual recognition accuracy for Kinyarwanda remains unverified.



A comparison against manually verified Kinyarwanda reference transcriptions is required before selecting an OCR engine for the project.

