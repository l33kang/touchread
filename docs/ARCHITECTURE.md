# Architecture: readablePDF Stage 2

## Overview

Stage 2 extends the Stage 1 OCR pipeline with three new capabilities:
1. **Translation** - Neural machine translation of extracted text
2. **TTS** - Neural text-to-speech synthesis
3. **Interactive Reading** - Synchronized text highlighting with audio

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Browser (React)                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐ │
│  │ Upload/OCR  │  │  Results    │  │   Stage 2 UI            │ │
│  │   (Stage 1) │──│  (Stage 1)  │──│  ┌───────────────────┐  │ │
│  └─────────────┘  └─────────────┘  │  │ Translation Panel │  │ │
│                                    │  │ TTS Panel         │  │ │
│                                    │  │ Interactive Player│  │ │
│                                    │  └───────────────────┘  │ │
└────────────────────────────────────┬──────────────────────────┘
                                     │ HTTPS/REST
                                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI (Python)                           │
│  ┌──────────────┐ ┌──────────────┐ ┌────────────────────────┐  │
│  │ Stage 1 API  │ │ Stage 2 API  │ │   Pipeline Orchestrator │  │
│  │ - Upload     │ │ - Translate  │ │   - Preprocess          │  │
│  │ - Process    │ │ - TTS        │ │   - Translate           │  │
│  │ - Corrections│ │ - Pipeline   │ │   - TTS                 │  │
│  │ - Downloads  │ │ - Reading    │ │   - Timing Map          │  │
│  └──────────────┘ └──────────────┘ └────────────────────────┘  │
└────────────────────────────────┬────────────────────────────────┘
                                 │
                    ┌────────────┴────────────┐
                    ▼                         ▼
           ┌───────────────┐          ┌───────────────┐
           │ Redis Queue   │          │  Shared Volume│
           │ (RQ Workers)  │          │  /data        │
           └───────┬───────┘          └───────┬───────┘
                   │                          │
       ┌───────────┼───────────┐              │
       ▼           ▼           ▼              ▼
  ┌────────┐ ┌──────────┐ ┌─────────┐ ┌──────────────┐
  │Worker 1│ │Worker 2  │ │Worker 3 │ │  ML Workers  │
  │(OCR)   │ │(Corrections)    │(ML)     │ - Translate  │
  └────────┘ └──────────┘ └─────────┘ │ - TTS        │
                                      └──────────────┘
```

## Data Flow

### Stage 1 (Existing)
```
PDF/Image → Upload → OCRmyPDF/Tesseract → Word-level JSON → Clean PDF/Text
```

### Stage 2 (New)
```
Stage 1 JSON → Preprocess → Sentence Segmentation → Translation → TTS → Timing Map → Combined Audio
                    ↓              ↓                      ↓        ↓
              Structure       Merge/split            NLLB-200  XTTS v2   Sentence sync
              Detection       sentences              600M      Multilingual
```

## Core Components

### Backend Modules (app/stage2/)

| Module | Responsibility |
|--------|----------------|
| `normalize.py` | Text normalization (Unicode, quotes, abbreviations, OCR artifacts) |
| `preprocess.py` | Document structure detection, section building |
| `sentences.py` | Sentence segmentation, TTS preparation (merge/split) |
| `timing.py` | Speech duration estimation, timing map generation |
| `translate.py` | NLLB-200 translation with caching |
| `tts.py` | Multi-backend TTS (Coqui XTTS, Bark, Silero) |
| `pipeline.py` | End-to-end orchestration |

### Frontend Modules (src/lib/)

| Module | Responsibility |
|--------|----------------|
| `focusEngine.ts` | Synchronized highlighting, audio sync, keyboard nav |

## ML Model Details

### Translation: NLLB-200 Distilled 600M
- **Languages**: 200+ (including kin, ara, eng, fra, swa, amh)
- **Size**: ~1.2 GB
- **Inference**: ~100-300ms/sentence on GPU
- **Quality**: Strong on high-resource, baseline on low-resource
- **Caching**: File-based (SHA256 of text+lang+model)

### TTS: XTTS v2 (Coqui)
- **Languages**: 17 (multilingual, zero-shot for others)
- **Size**: ~1.5 GB
- **Inference**: RTF ~0.3 on GPU, ~1.5 on CPU
- **Speakers**: 400+ pre-trained, supports speaker embedding
- **Fallback**: Bark (English), Silero (CPU-friendly)

### TTS: Bark (Suno)
- **Languages**: Primarily English, some multilingual
- **Size**: ~2 GB
- **Inference**: Slower, high quality
- **Use case**: English fallback

### TTS: Silero
- **Languages**: en, de, fr, es, ru
- **Size**: ~50 MB
- **Inference**: Fast on CPU
- **Use case**: CPU-only environments

## Pipeline Execution

### Synchronous (Small Documents)
```
POST /api/stage2/pipeline
→ Preprocess (structure, sentences)
→ Translate (batch, cached)
→ TTS (per sentence, parallel)
→ Timing Map
→ Combine Audio
→ Return results
```

### Asynchronous (Large Documents)
```
POST /api/stage2/pipeline?async=true
→ Returns job_id
→ Worker processes pipeline
→ Poll /api/stage2/pipeline/{job_id}
→ GET /api/stage2/pipeline/{job_id}/results
```

## Caching Strategy

### Translation Cache
- Key: `sha256(model|source_lang|target_lang|text)`
- Store: `{source, target, translated_text, timestamp}`
- TTL: 30 days (configurable)
- Location: `/data/cache/translation/`

### TTS Cache
- Key: `sha256(backend|model|speaker|language|text|speed)`
- Store: Audio file + metadata
- TTL: 7 days (larger files)
- Location: `/data/cache/tts/`

## Error Handling

| Failure Point | Strategy |
|---------------|----------|
| Translation OOM | Reduce batch size, CPU fallback |
| TTS OOM | Sentence-level, CPU fallback |
| Model download fails | Use cached, error with guidance |
| Pipeline partial failure | Save intermediate, continue |
| Audio combine fails | Return segments separately |

## Security Considerations

- Models loaded locally (no external API calls)
- Document text never logged
- Temp audio files cleaned after pipeline
- No user authentication (single-user deployment)

## Scaling

- **Horizontal**: Add RQ workers for CPU tasks (OCR, preprocessing)
- **ML Workers**: Separate queue for GPU tasks (translation, TTS)
- **Model Serving**: Could migrate to Triton/TorchServe for high throughput
- **Caching**: Redis for translation cache (currently file-based)

## Monitoring

- Structured logging (JSON)
- Latency metrics per stage
- GPU memory usage
- Cache hit rates
- Error rates by type