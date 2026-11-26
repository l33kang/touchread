# Thesis Chapter Mapping: readablePDF Stage 2

## Thesis Structure

This document maps the Stage 2 implementation to thesis chapters for the Master's/PhD dissertation.

---

## Chapter 1: Introduction
**Pages: ~10**

| Section | Stage 2 Content |
|---------|-----------------|
| 1.1 Background | Global literacy challenge, need for multilingual accessible reading |
| 1.2 Problem Statement | Scanned documents inaccessible; translation/TTS gaps for low-resource languages |
| 1.3 Research Questions | RQ1: How well does NMT work for Kinyarwanda? RQ2: Can zero-shot TTS achieve acceptable quality? RQ3: Does synchronized highlighting improve comprehension? |
| 1.4 Contributions | C1: End-to-end pipeline for translation+TTS; C2: Kinyarwanda/Arabic evaluation benchmarks; C3: Interactive reading interface |
| 1.5 Thesis Outline | Chapter mapping (this document) |

**Stage 2 Artifacts:**
- `docs/SRS.md` - Requirements
- `docs/ARCHITECTURE.md` - System design
- `README.md` - Project overview

---

## Chapter 2: Literature Review
**Pages: ~20**

| Section | Stage 2 Content |
|---------|-----------------|
| 2.1 OCR for Document Digitization | Stage 1 foundation (Tesseract, OCRmyPDF, reading order) |
| 2.2 Neural Machine Translation | NLLB-200, M2M100, low-resource challenges, African languages |
| 2.3 Text-to-Speech Synthesis | Autoregressive (Tacotron), non-autoregressive (FastSpeech), diffusion (XTTS), zero-shot multilingual |
| 2.4 Evaluation Methodologies | BLEU/chrF/COMET, MUSHRA/ABX/Preference, MOS prediction |
| 2.5 Interactive Reading | Synchronized highlighting, karaoke-style, comprehension studies |
| 2.6 Gap Analysis | No integrated pipeline for low-resource African languages |

**Stage 2 Artifacts:**
- `docs/SRS.md` Section 5 (Models)
- `docs/MODEL_EVALUATION_PLAN.md` - Evaluation methodology review

---

## Chapter 3: System Architecture & Implementation
**Pages: ~25**

| Section | Stage 2 Content |
|---------|-----------------|
| 3.1 Overall Architecture | Pipeline diagram, data flow, component interaction |
| 3.2 Translation Module | NLLB-200 integration, caching, batching, language codes |
| 3.3 TTS Module | Multi-backend design (XTTS, Bark, Silero), timing estimation |
| 3.4 Pipeline Orchestration | Sync/async execution, intermediate persistence, error handling |
| 3.5 Frontend & Interactive Reading | FocusEngine, synchronized highlighting, keyboard navigation |
| 3.6 Docker & Deployment | GPU support, model caching, docker-compose.stage2.yml |
| 3.7 API Specification | OpenAPI 3.0 spec (api/openapi.stage2.yaml) |

**Stage 2 Artifacts:**
- `backend/app/stage2/` - All 7 modules
- `frontend/src/lib/focusEngine.ts`
- `api/openapi.stage2.yaml`
- `docker-compose.stage2.yml`
- `backend/Dockerfile`

---

## Chapter 4: Translation Evaluation
**Pages: ~20**

| Section | Stage 2 Content |
|---------|-----------------|
| 4.1 Experimental Setup | Test sets (Flores-200 + custom), models compared |
| 4.2 Automatic Metrics | BLEU, chrF, COMET results with confidence intervals |
| 4.3 Human Evaluation | Adequacy/fluency ratings, error analysis |
| 4.4 Kinyarwanda-Specific Findings | Noun class agreement, vocabulary gaps, back-translation |
| 4.5 Arabic RTL Handling | Script direction, digit normalization, punctuation |
| 4.6 Ablation Studies | Batch size, model size (600M vs 1.3B), cache impact |

**Stage 2 Artifacts:**
- `eval/run_translation_eval.py`
- `eval/metrics.py`
- `data/test_set_manifest.csv`
- Results: `eval/results/translation/`

---

## Chapter 5: TTS Evaluation
**Pages: ~25**

| Section | Stage 2 Content |
|---------|-----------------|
| 5.1 Experimental Setup | Test sentences, systems (XTTS, Bark, Silero), listeners |
| 5.2 MUSHRA Results | Mean ratings, ANOVA, post-hoc, effect sizes |
| 5.3 ABX Discrimination | Accuracy, d', statistical significance |
| 5.4 Preference Test | Mean preference scores, sign test |
| 5.5 Per-Language Analysis | English (baseline), Kinyarwanda (zero-shot), Arabic |
| 5.6 Automatic Metrics Correlation | MOSNet, DNSMOS, ASR-WER vs human MOS |
| 5.7 RTF & Latency | GPU vs CPU, batch size impact |

**Stage 2 Artifacts:**
- `eval/make_listening_test.py`
- `eval/summarize_ratings.py`
- `eval/metrics.py`
- `docs/USER_STUDY_PROTOCOL.md`
- `data/tts_eval_sentences_template.csv`
- Results: `eval/results/tts/`

---

## Chapter 6: Interactive Reading Evaluation
**Pages: ~15**

| Section | Stage 2 Content |
|---------|-----------------|
| 6.1 Interface Design | FocusEngine architecture, synchronization algorithm |
| 6.2 Usability Study | Task completion time, error rate, SUS score |
| 6.3 Comprehension Experiment | Reading with/without highlighting, recall test |
| 6.4 Synchronization Accuracy | Timing map vs actual audio, drift measurement |
| 6.5 Accessibility Evaluation | Keyboard nav, screen reader, WCAG compliance |

**Stage 2 Artifacts:**
- `frontend/src/lib/focusEngine.ts`
- `frontend/src/lib/focusEngine.test.ts`
- Usability study protocol (appendix)

---

## Chapter 7: End-to-End Pipeline Evaluation
**Pages: ~15**

| Section | Stage 2 Content |
|---------|-----------------|
| 7.1 Pipeline Latency | Stage breakdown (preprocess, translate, TTS, combine) |
| 7.2 Resource Usage | GPU memory, CPU, disk I/O, cache hit rates |
| 7.3 Scalability | Concurrent jobs, queue performance |
| 7.4 Error Analysis | Failure modes, recovery, partial results |
| 7.4 User Acceptance | End-to-end user study, satisfaction |

**Stage 2 Artifacts:**
- `backend/app/stage2/pipeline.py`
- `scripts/feasibility_check.py`
- `scripts/run_checks.sh`

---

## Chapter 8: Discussion & Future Work
**Pages: ~15**

| Section | Stage 2 Content |
|---------|-----------------|
| 8.1 Summary of Findings | Translation quality, TTS quality, integration success |
| 8.2 Limitations | Kinyarwanda TTS zero-shot quality, latency, model size |
| 8.3 Future Work | Fine-tuning NLLB/XTTS on Kinyarwanda, streaming TTS, mobile app, speaker adaptation |
| 8.4 Broader Impact | Education, accessibility, language preservation |

---

## Appendix Mapping

| Appendix | Stage 2 Content |
|----------|-----------------|
| A: API Specification | `api/openapi.stage2.yaml` |
| B: Schema Definition | `schema/reading_document.v2.example.json` |
| C: Evaluation Scripts | `eval/*.py` |
| D: Listening Test Protocol | `docs/USER_STUDY_PROTOCOL.md` |
| E: Consent Forms | `docs/USER_STUDY_PROTOCOL.md` Appendix A |
| F: Additional Results | Extended tables, per-item analysis |
| G: Code Repository | GitHub link, commit hashes |

---

## Thesis Timeline Alignment

| Thesis Milestone | Stage 2 Phase | Target Date |
|------------------|---------------|-------------|
| Proposal Defense | Phase 2.1-2.2 complete | Month 3 |
| Mid-term Review | Phase 2.3-2.4 complete | Month 6 |
| Data Collection | Phase 2.5 complete | Month 8 |
| Analysis Complete | Phase 2.5-2.6 complete | Month 10 |
| Writing Complete | All docs finalized | Month 12 |
| Defense | - | Month 13 |

---

## Code-to-Chapter Traceability

| Code File | Primary Chapter | Secondary Chapters |
|-----------|-----------------|-------------------|
| `backend/app/stage2/translate.py` | 3, 4 | 7 |
| `backend/app/stage2/tts.py` | 3, 5 | 7 |
| `backend/app/stage2/timing.py` | 3, 5 | 6 |
| `backend/app/stage2/pipeline.py` | 3, 7 | 4, 5, 6 |
| `backend/app/stage2/normalize.py` | 3 | 4, 5 |
| `backend/app/stage2/preprocess.py` | 3 | 4, 6 |
| `backend/app/stage2/sentences.py` | 3 | 5, 6 |
| `frontend/src/lib/focusEngine.ts` | 3, 6 | 7 |
| `eval/run_translation_eval.py` | 4 | - |
| `eval/make_listening_test.py` | 5 | - |
| `eval/summarize_ratings.py` | 5 | - |
| `eval/run_ocr_eval.py` | 7 | 2 (Stage 1) |

---

## Key Claims Supported by Implementation

| Claim | Evidence Location |
|-------|-------------------|
| "NLLB-200 achieves BLEU > 20 for Eng→Kin" | Ch 4, `eval/run_translation_eval.py` output |
| "XTTS v2 achieves MOS > 3.0 for Kinyarwanda" | Ch 5, `eval/summarize_ratings.py` output |
| "Pipeline processes 50 pages in < 5 min on GPU" | Ch 7, `scripts/feasibility_check.py` benchmarks |
| "FocusEngine maintains sync within ±200ms" | Ch 6, `frontend/src/lib/focusEngine.test.ts` |
| "Interactive highlighting improves comprehension" | Ch 6, usability study results |