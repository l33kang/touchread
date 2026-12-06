# Kinyarwanda OCR Baseline Experiment

## Environment
- OCR engine: Tesseract 5.5.0
- OCR model: English (eng)
- Test pages: 54, 55, 119, 163, 197
- Source: Byakumarira-iki.pdf
- Evaluation reference: PDF embedded text layer

## Strict Evaluation

| Configuration | CER | WER |
|---|---:|---:|
| Default English | 1.1333% | 8.0041% |
| No dictionaries | 1.2542% | 8.9159% |

## Normalized Evaluation

| Configuration | CER | WER |
|---|---:|---:|
| Default English | 0.7184% | 3.7118% |
| No dictionaries | 0.8142% | 4.3668% |

## Page-Level Default English Results

| Page | Strict CER | Strict WER | Normalized CER | Normalized WER |
|---|---:|---:|---:|---:|
| 54 | 0.7829% | 5.3140% | 0.5228% | 1.5306% |
| 55 | 1.5306% | 8.8670% | 1.1673% | 5.4054% |
| 119 | 1.1997% | 4.8077% | 1.1670% | 4.4335% |
| 163 | 2.2082% | 12.0419% | 1.4214% | 5.6497% |
| 197 | 1.6493% | 11.7978% | 1.0290% | 3.8710% |

## Conclusion

The default English configuration outperformed the dictionary-disabled
configuration in both strict and normalized evaluation.

Page 163 had the highest error rate.

## Limitations

1. Only five pages were evaluated.
2. The source PDF contains an embedded text layer; it is not a genuinely
   scanned document.
3. The reference text has not been verified by a fluent Kinyarwanda reader.
4. Normalization removes punctuation and joins line-break hyphenation,
   which can hide some genuine recognition errors.
5. These results are preliminary and cannot establish general Kinyarwanda
   OCR accuracy.

## Next Steps

1. Obtain human-verified Kinyarwanda reference text.
2. Test genuinely scanned Kinyarwanda documents.
3. Evaluate image preprocessing.
4. Compare another OCR engine using the same test data.
