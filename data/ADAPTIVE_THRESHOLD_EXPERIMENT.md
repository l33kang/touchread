# Adaptive Thresholding Experiment

## Environment
- OCR engine: Tesseract 5.5.0
- OCR model: eng
- Pages: 54, 55, 119, 163, 197
- Preprocessing: Grayscale + CLAHE + Gaussian adaptive threshold
- Block size: 31
- Constant C: 11
- Evaluation: Normalized CER and WER

## Combined Results

| Configuration | CER | WER |
|---|---:|---:|
| Original | 0.7184% | 3.7118% |
| Adaptive threshold | 0.5747% | 2.8384% |

## Page-Level CER

| Page | Original | Adaptive threshold |
|---|---:|---:|
| 54 | 0.5228% | 0.7468% |
| 55 | 1.1673% | 1.1673% |
| 119 | 1.1670% | 0.9482% |
| 163 | 1.4214% | 1.0870% |
| 197 | 1.0290% | 0.5613% |

## Conclusion

Adaptive thresholding reduced combined CER by approximately 19.9%
and combined WER by approximately 23.5% relative to the original images.

However, improvements were not consistent across all pages.

## Limitations

- Only five pages were evaluated.
- The PDF is text-based, not a genuinely scanned document.
- Reference text has not received human linguistic verification.
- Normalization removes punctuation and joins line-break hyphenation.
- These findings require validation on real scanned documents.

## Next Experiment

Investigate whether image characteristics can help determine when
adaptive thresholding should be applied.
