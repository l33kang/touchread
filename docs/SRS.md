# Software Requirements Specification: readablePDF Stage 2

**Author:** Ali Salaheldin, INES-Ruhengeri
**Version:** 1.0 (draft)  **Date:** 24 November 2026

---

## 1. Introduction

### 1.1 Purpose
This document specifies the requirements for Stage 2 of the readablePDF project. Stage 2 extends the Stage 1 OCR pipeline with translation, text-to-speech (TTS), and interactive reading capabilities, enabling multilingual accessible reading experiences.

### 1.2 Scope
In scope:
- Document translation (English ↔ Kinyarwanda, Arabic, French, Swahili, etc.)
- Neural text-to-speech synthesis for multiple languages
- Synchronized text highlighting with audio playback
- End-to-end pipeline orchestration
- Evaluation framework for translation and TTS quality

Out of scope:
- Real-time streaming TTS (batch only in this version)
- Speaker voice cloning (uses pre-trained voices)
- Mobile native applications (web-based only)
- User authentication/accounts

### 1.3 Definitions
| Term | Meaning |
|------|---------|
| NMT | Neural Machine Translation |
| TTS | Text-to-Speech synthesis |
| MUSHRA | Multiple Stimuli with Hidden Reference and Anchor (listening test) |
| ABX | Discrimination listening test (A vs B, then X) |
| RTF | Real-Time Factor (synthesis time / audio duration) |
| CER/WER | Character/Word Error Rate |
| BLEU/chrF | Translation quality metrics |

### 1.4 References
- Stage 1 SRS (readablePDF Part One)
- NLLB-200 model card (Facebook AI)
- XTTS v2 model card (Coqui AI)
- SACREBLEU documentation
- ITU-R BS.1534 (MUSHRA methodology)

---

## 2. Overall Description

### 2.1 Product Perspective
Stage 2 consumes the Stage 1 word-level JSON output and searchable PDF. It adds:
1. Translation layer (source → target language)
2. TTS layer (target language text → audio)
3. Synchronization layer (timing map for highlighting)
4. Interactive reading UI (sentence navigation, playback control)

### 2.2 Users
1. **Multilingual readers** accessing documents in non-native languages
2. **Language learners** using synchronized text+audio for comprehension
3. **Visually impaired users** relying on TTS for document access
4. **Researchers** evaluating translation/TTS quality on low-resource languages

### 2.3 Operating Environment
- Server: Linux in Docker (same as Stage 1), GPU recommended for ML inference
- Client: Modern browser with Web Audio API support
- Models: ~2-4 GB VRAM for translation, ~1-2 GB for TTS

### 2.4 Constraints
- Translation quality varies by language pair (high-resource vs low-resource)
- TTS naturalness depends on training data availability for target language
- Kinyarwanda TTS uses multilingual model (zero-shot) - quality baseline needed
- Latency: translation ~100-500ms/sentence, TTS ~1-3s/sentence on GPU

### 2.5 Assumptions
- Stage 1 pipeline produces accurate word-level JSON with reading order
- Target languages have NLLB-200 support (100+ languages)
- GPU available for production; CPU fallback for development
- Document length ≤ 500 pages, processing time < 10 minutes

---

## 3. Functional Requirements

### 3.1 Translation
- **FR-T1** Translate full document from source to target language using NLLB-200
- **FR-T2** Preserve document structure (headings, paragraphs, figures) in translation
- **FR-T3** Translate sentence-by-sentence for alignment with TTS
- **FR-T4** Cache translations to avoid re-translation on corrections
- **FR-T5** Support batch translation for efficiency
- **FR-T6** Provide confidence/quality estimates per translation
- **FR-T7** Handle language-specific formatting (numbers, dates, RTL)

### 3.2 Text-to-Speech
- **FR-S1** Synthesize speech from translated text using XTTS v2 (multilingual)
- **FR-S2** Support per-sentence synthesis with sentence-level audio files
- **FR-S3** Combine sentence audio into single file for full document
- **FR-S4** Generate timing map (sentence → start/end milliseconds)
- **FR-S5** Support speed control (0.5x - 2.0x)
- **FR-S6** Support speaker selection from available voices
- **FR-S6** Handle long-form text via automatic sentence chunking

### 3.3 Interactive Reading
- **FR-I1** Display translated text with sentence-level highlighting
- **FR-I2** Synchronize highlighting with audio playback using timing map
- **FR-I3** Support click-to-seek (click sentence → jump audio)
- **FR-I4** Support keyboard navigation (arrow keys, space for play/pause)
- **FR-I5** Show playback progress and current sentence
- **FR-I6** Support adjustable playback speed

### 3.4 Pipeline Orchestration
- **FR-P1** Run translation → TTS → timing map as unified pipeline
- **FR-P2** Support async execution with job status polling
- **FR-P3** Allow partial re-run (e.g., re-translate only, re-TTS only)
- **FR-P4** Save intermediate results for debugging and caching
- **FR-P5** Provide comprehensive error handling and reporting

### 3.5 Evaluation
- **FR-E1** Compute BLEU, chrF for translation quality
- **FR-E2** Compute MOS via MUSHRA listening tests for TTS
- **FR-E3** Compute ABX discrimination scores
- **FR-E4** Generate evaluation reports with statistical significance
- **FR-E5** Support custom test sets per language

---

## 4. Non-Functional Requirements

### 4.1 Performance
- Translation: < 500ms per sentence on GPU (NLLB-200 600M)
- TTS: RTF < 0.5 on GPU (XTTS v2), < 2.0 on CPU
- Pipeline: < 10 minutes for 100-page document
- API response: < 200ms for cached translations

### 4.2 Accuracy Targets
- Translation (Eng→Kin): BLEU > 20, chrF > 45 (baseline)
- Translation (Eng→Fra/Spa): BLEU > 35, chrF > 55
- TTS (Kin): MOS > 3.0 (MUSHRA, vs reference)
- TTS (Eng): MOS > 4.0

### 4.3 Security
- No document content in logs
- Model weights served locally (no external API calls)
- Temp audio files cleaned after pipeline completion

### 4.4 Privacy
- Documents processed in user workspace
- No telemetry or usage tracking
- Automatic cleanup after retention period

### 4.5 Reliability
- Idempotent pipeline steps (re-runnable)
- Graceful degradation (CPU fallback if GPU OOM)
- Partial results saved on failure

---

## 5. Data Specification

### 5.1 Input: Stage 1 OCR JSON (schema_version: 1)
```json
{
  "schema_version": 1,
  "document_id": "uuid",
  "languages": ["eng"],
  "pages": [
    {
      "page": 1,
      "width": 2480,
      "height": 3508,
      "dpi": 300,
      "image_path": "/data/results/doc_page_1.png",
      "blocks": [...]
    }
  ]
}
```

### 5.2 Output: Stage 2 Reading Document (schema_version: 2)
See `schema/reading_document.v2.example.json`

Key additions:
- `sections[]` with heading hierarchy
- `sentences[]` with source/translated text + timing
- `timing_map[]` for synchronized highlighting
- `audio.segments[]` for sentence-level audio files
- `pipeline_info` with latency breakdown

### 5.3 Timing Map Entry
```json
{
  "sentence_index": 0,
  "text": "Translated sentence text",
  "start_ms": 0,
  "end_ms": 3500,
  "duration_ms": 3500,
  "word_count": 7
}
```

---

## 6. API Specification

### 6.1 Stage 2 Endpoints
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/stage2/translate` | Translate document |
| POST | `/api/stage2/translate/batch` | Batch translate texts |
| GET | `/api/stage2/translate/languages` | List supported languages |
| POST | `/api/stage2/tts` | Synthesize speech |
| POST | `/api/stage2/tts/longform` | Long-form TTS |
| GET | `/api/stage2/tts/voices` | List voices |
| POST | `/api/stage2/pipeline` | Run full pipeline |
| GET | `/api/stage2/pipeline/{job_id}` | Pipeline status |
| GET | `/api/stage2/pipeline/{job_id}/results` | Pipeline results |
| GET | `/api/stage2/reading/{doc_id}/timing-map` | Get timing map |
| GET | `/api/stage2/reading/{doc_id}/translation` | Get translated doc |

Full OpenAPI spec: `api/openapi.stage2.yaml`

---

## 7. Technology Stack (Stage 2 Additions)

| Component | Choice | Reason |
|-----------|--------|--------|
| Translation Model | NLLB-200 600M | 200 languages, good low-resource support |
| TTS Model | XTTS v2 (Coqui) | Multilingual, zero-shot, good quality |
| Translation Lib | HuggingFace Transformers | Standard, optimized inference |
| TTS Lib | Coqui TTS / Bark / Silero | Multiple backend options |
| Evaluation | sacreBLEU, COMET, scipy | Standard metrics |
| Audio | librosa, soundfile, pydub | Processing and format conversion |

---

## 8. Docker and Deployment

### 8.1 Additional Docker Requirements
- CUDA base image for GPU (or CPU fallback)
- Additional Python packages (requirements-stage2.txt)
- Model cache directory mounted for persistence
- Minimum 8 GB RAM, 4 GB VRAM recommended

### 8.2 docker-compose.stage2.yml
Adds GPU support, model cache volumes, separate worker for ML inference.

---

## 9. Testing and Evaluation

### 9.1 Test Sets
- Translation: 100 sentences per language pair (Eng↔Kin, Eng↔Ara, Eng↔Fra)
- TTS: 50 sentences per language (from `data/tts_eval_sentences_template.csv`)
- Listening: MUSHRA (20 items), ABX (20 trials), Preference (15 comparisons)

### 9.2 Automated Evaluation
- `eval/run_ocr_eval.py` - Stage 1 OCR CER/WER
- `eval/run_translation_eval.py` - BLEU, chrF, COMET
- `eval/make_listening_test.py` - Generate MUSHRA/ABX/Preference tests
- `eval/summarize_ratings.py` - Analyze listening test results

### 9.3 CI Integration
- Unit tests on every push
- Integration tests nightly
- Full evaluation weekly (requires GPU runner)

---

## 10. Project Structure (Stage 2)

```
readablePDF-stage2/
├── backend/
│   ├── app/
│   │   ├── stage2/           # NEW: Translation, TTS, Pipeline
│   │   │   ├── normalize.py
│   │   │   ├── preprocess.py
│   │   │   ├── sentences.py
│   │   │   ├── timing.py
│   │   │   ├── translate.py
│   │   │   ├── tts.py
│   │   │   └── pipeline.py
│   │   └── ...               # Stage 1 modules
│   ├── tests/                # Extended with Stage 2 tests
│   ├── requirements-stage2.txt
│   └── Dockerfile            # Updated for Stage 2
├── frontend/
│   ├── src/
│   │   ├── lib/
│   │   │   ├── focusEngine.ts      # NEW: Interactive reading
│   │   │   └── focusEngine.test.ts
│   │   └── App.tsx               # Extended with Stage 2 UI
│   └── package.json
├── data/
│   ├── test_set_manifest.csv
│   ├── tts_eval_sentences_template.csv
│   └── kin_numbers_template.csv
├── eval/
│   ├── run_ocr_eval.py
│   ├── run_translation_eval.py
│   ├── metrics.py
│   ├── make_listening_test.py
│   └── summarize_ratings.py
├── api/
│   └── openapi.stage2.yaml
├── schema/
│   └── reading_document.v2.example.json
├── scripts/
│   ├── feasibility_check.py
│   └── run_checks.sh
├── docs/
│   ├── SRS.md                  # This file
│   ├── ARCHITECTURE.md
│   ├── IMPLEMENTATION_PLAN.md
│   ├── MODEL_EVALUATION_PLAN.md
│   ├── USER_STUDY_PROTOCOL.md
│   ├── THESIS_MAP.md
│   └── INNOVATION_STATEMENT.md
├── docker-compose.yml
├── docker-compose.stage2.yml
├── .env
└── README.md
```

---

## 11. Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Kinyarwanda translation quality low | High | Measure baseline; use correction UI; fine-tune NLLB |
| Kinyarwanda TTS quality low (zero-shot) | High | Evaluate MOS; collect native speaker data; fine-tune XTTS |
| GPU memory insufficient | Medium | CPU fallback; gradient checkpointing; smaller batch |
| Model download fails in air-gapped | Medium | Pre-download models; vendor in Docker image |
| Latency too high for interactive use | Medium | Cache translations; pre-generate audio; streaming TTS later |
| Evaluation subjective/bias | Medium | Standardized MUSHRA/ABX; multiple listeners; statistical tests |

---

## 12. Acceptance Criteria

1. **Translation**: Eng→Kin BLEU > 20 on test set; structure preserved
2. **TTS**: Kin MOS > 3.0 (MUSHRA, n≥10 listeners); timing map accurate ±200ms
3. **Pipeline**: 50-page document completes in < 5 min on GPU
4. **Interactive**: Click-to-seek works; keyboard nav works; sync maintained
5. **Evaluation**: Automated scripts produce reports with statistical tests
6. **Deployment**: `docker compose -f docker-compose.stage2.yml up` starts all services
7. **Docs**: All doc files complete and consistent