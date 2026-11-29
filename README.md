# readablePDF Stage 2

**Turn scanned documents into multilingual, accessible, interactive reading experiences.**

Stage 2 extends the Stage 1 OCR pipeline with:
- 🌐 **Neural Translation** (NLLB-200, 200+ languages including Kinyarwanda, Arabic)
- 🔊 **Neural Text-to-Speech** (XTTS v2, Bark, Silero - multilingual, zero-shot)
- 🎯 **Interactive Reading** (Synchronized highlighting, click-to-seek, keyboard nav)
- 📊 **Evaluation Framework** (BLEU, MUSHRA, ABX, Preference tests)

---

## Quick Start

### Prerequisites
- Docker + Docker Compose
- NVIDIA GPU (recommended) with `nvidia-container-toolkit`
- 16 GB+ RAM, 10 GB+ disk space

### 1. Clone and Configure
```bash
cd readablePDF-stage2
cp .env .env.local  # Edit for local overrides
```

### 2. Start Services (GPU)
```bash
docker compose -f docker-compose.stage2.yml up --build -d
```

### 3. Start Services (CPU-only)
```bash
docker compose up --build -d
```

### 4. Access
- **Frontend:** http://localhost:5173 (run `npm run dev` in `frontend/`)
- **API:** http://localhost:8000
- **API Docs:** http://localhost:8000/docs

---

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌──────────────────┐
│  Upload     │────▶│   OCR       │────▶│  Stage 1 JSON    │
│  (PDF/Img)  │     │  (Stage 1)  │     │  (word-level)    │
└─────────────┘     └─────────────┘     └────────┬─────────┘
                                                 │
                    ┌────────────────────────────┼────────────────────────────┐
                    ▼                            ▼                            ▼
            ┌───────────────┐            ┌───────────────┐            ┌───────────────┐
            │  Translate    │            │     TTS       │            │  Interactive  │
            │  (NLLB-200)   │            │  (XTTS v2)    │            │   Reading     │
            └───────┬───────┘            └───────┬───────┘            └───────┬───────┘
                    │                            │                            │
                    └────────────────────────────┼────────────────────────────┘
                                                 ▼
                                        ┌──────────────────┐
                                        │  Timing Map +    │
                                        │  Combined Audio  │
                                        └──────────────────┘
```

---

## API Endpoints 

### Stage 1 (OCR)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/documents/upload` | Upload document |
| POST | `/api/documents/{id}/process` | Start OCR |
| GET | `/api/jobs/{job_id}` | Job status |
| GET | `/api/documents/{id}` | Document info |
| GET | `/api/documents/{id}/download` | Download output |
| GET | `/api/documents/{id}/corrections` | Get corrections |
| POST | `/api/documents/{id}/corrections/bulk` | Bulk corrections |

### Stage 2 (Translation & TTS)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/stage2/translate` | Translate document |
| POST | `/api/stage2/translate/batch` | Batch translate |
| GET | `/api/stage2/translate/languages` | Supported languages |
| POST | `/api/stage2/tts` | Synthesize speech |
| POST | `/api/stage2/tts/longform` | Long-form TTS |
| GET | `/api/stage2/tts/voices` | Available voices |
| POST | `/api/stage2/pipeline` | Full pipeline |
| GET | `/api/stage2/pipeline/{job_id}` | Pipeline status |
| GET | `/api/stage2/pipeline/{job_id}/results` | Pipeline results |
| GET | `/api/stage2/reading/{id}/timing-map` | Get timing map |
| GET | `/api/stage2/reading/{id}/translation` | Get translation |

---

## Configuration

Key environment variables (`.env`):

```bash
# Translation
TRANSLATION_MODEL=facebook/nllb-200-distilled-600M
TRANSLATION_DEVICE=auto
TRANSLATION_BATCH_SIZE=8

# TTS
TTS_BACKEND=coqui
TTS_MODEL=tts_models/multilingual/multi-dataset/xtts_v2
TTS_DEVICE=auto
TTS_SPEAKER=v2/en_speaker_6

# Pipeline
PIPELINE_ASYNC=false
```

---

## Development

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt -r requirements-stage2.txt
pip install -e .
pytest tests/
```

### Frontend
```bash
cd frontend
npm install
npm run dev      # Development server
npm run build    # Production build
npm run test     # Run tests
npm run lint     # ESLint
```

### Run Checks
```bash
./scripts/run_checks.sh
python scripts/feasibility_check.py
```

---

## Evaluation

### Translation Evaluation
```bash
python eval/run_translation_eval.py \
  --input data/translation_test.csv \
  --output-dir eval/results/translation \
  --bleu --comet
```

### TTS Listening Tests
```bash
# Generate MUSHRA test
python eval/make_listening_test.py \
  --type mushra \
  --reference-dir data/tts/reference \
  --system-dirs '{"XTTS v2": "data/tts/xtts", "Bark": "data/tts/bark"}' \
  --texts-file data/tts_eval_sentences_template.csv \
  --output-dir eval/listening_tests/mushra

# Summarize results
python eval/summarize_ratings.py \
  --mushra-results eval/listening_tests/mushra/results.json \
  --mushra-test eval/listening_tests/mushra/mushra_test.json \
  --output eval/results/tts/mushra_report.txt
```

### OCR Evaluation (Stage 1)
```bash
python eval/run_ocr_eval.py \
  --manifest data/test_set_manifest.csv \
  --data-dir data \
  --output-csv eval/results/ocr/results.csv
```

---

## Supported Languages

| Language | Code | Translation | TTS (XTTS) | TTS (Silero) |
|----------|------|-------------|------------|--------------|
| English | eng | ✅ | ✅ | ✅ |
| Kinyarwanda | kin | ✅ | ✅ (zero-shot) | ❌ |
| Arabic | ara | ✅ | ✅ | ❌ |
| French | fra | ✅ | ✅ | ✅ |
| Spanish | spa | ✅ | ✅ | ✅ |
| German | deu | ✅ | ✅ | ✅ |
| Swahili | swh | ✅ | ✅ | ❌ |
| Amharic | amh | ✅ | ❌ | ❌ |

---

## Project Structure

```
readablePDF-stage2/
├── backend/
│   ├── app/
│   │   ├── stage2/           # Stage 2 modules
│   │   │   ├── normalize.py
│   │   │   ├── preprocess.py
│   │   │   ├── sentences.py
│   │   │   ├── timing.py
│   │   │   ├── translate.py
│   │   │   ├── tts.py
│   │   │   └── pipeline.py
│   │   └── ...               # Stage 1 modules
│   ├── tests/                # Unit tests
│   ├── requirements.txt
│   ├── requirements-stage2.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── lib/
│   │   │   ├── focusEngine.ts      # Interactive reading
│   │   │   └── focusEngine.test.ts
│   │   └── App.tsx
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
│   ├── SRS.md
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

## License

MIT License - see LICENSE file for details.

Model licenses:
- NLLB-200: CC-BY-NC 4.0
- XTTS v2: Coqui Public Model License
- Bark: MIT
- Silero: MIT

---

## Citation

If you use this work in research, please cite:

```bibtex
@mastersthesis{salaheldin2026readablepdf,
  title={readablePDF: Multilingual Accessible Reading from Scanned Documents},
  author={Salaheldin, Ali},
  school={INES-Ruhengeri},
  year={2026}
}
```

---

## Acknowledgments

- **Tesseract OCR** & **OCRmyPDF** teams
- **Facebook AI** for NLLB-200
- **Coqui AI** for XTTS v2
- **Suno AI** for Bark
- **Silero** team
- **HuggingFace** for Transformers
- **INES-Ruhengeri** for Kinyarwanda resources
