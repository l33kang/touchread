# Implementation Plan: readablePDF Stage 2

## Phase Overview

| Phase | Duration | Focus | Deliverable |
|-------|----------|-------|-------------|
| 2.1 | 2 weeks | Translation Core | NLLB-200 integration, caching, API |
| 2.2 | 2 weeks | TTS Core | XTTS v2 integration, multi-backend, timing |
| 2.3 | 1 week | Pipeline Orchestration | End-to-end pipeline, async support |
| 2.4 | 1 week | Frontend Integration | Translation UI, TTS UI, Interactive Player |
| 2.5 | 1 week | Evaluation Framework | BLEU, MUSHRA, ABX, automated scripts |
| 2.6 | 1 week | Documentation & Polish | Docs, Docker, CI, testing |

**Total: ~8 weeks**

---

## Phase 2.1: Translation Core (Weeks 1-2)

### Week 1: NLLB-200 Integration

**Goals:**
- [ ] Set up HuggingFace Transformers with NLLB-200 600M
- [ ] Implement `Translator` class with batch support
- [ ] Add file-based translation caching
- [ ] Language code mapping (ISO → NLLB codes)

**Tasks:**
1. Add dependencies to `requirements-stage2.txt`
   - transformers, torch, accelerate, sentencepiece, sacremoses
2. Implement `backend/app/stage2/translate.py`
   - `Translator` class with lazy model loading
   - `translate_text()` and `translate_batch()` functions
   - Language code maps for NLLB and M2M100
   - Cache key generation (SHA256)
3. Add translation API endpoints
   - `POST /api/stage2/translate`
   - `POST /api/stage2/translate/batch`
   - `GET /api/stage2/translate/languages`
4. Unit tests for translation module
5. Integration test with sample English→Kinyarwanda

**Acceptance:**
- Translates 10 sentences Eng→Kin in < 5s on GPU
- Cache hit returns in < 10ms
- Supports all NLLB language codes

### Week 2: Translation Quality & Edge Cases

**Goals:**
- [ ] Handle document structure (headings, figures)
- [ ] Sentence-level translation for alignment
- [ ] Quality estimation (length ratio, overlap)
- [ ] RTL language support (Arabic)

**Tasks:**
1. Update `preprocess.py` to extract sentences with structure
2. Implement sentence-level translation in pipeline
3. Add `estimate_translation_quality()` function
4. Arabic text normalization (digits, punctuation)
5. Long sentence handling (chunking for 512 token limit)
6. Integration test with full document

**Acceptance:**
- Preserves document structure in translation
- Quality scores correlate with human judgment
- Arabic RTL handled correctly

---

## Phase 2.2: TTS Core (Weeks 3-4)

### Week 3: XTTS v2 Integration

**Goals:**
- [ ] Set up Coqui TTS with XTTS v2
- [ ] Implement multi-backend `TTSEngine`
- [ ] Sentence-level synthesis with timing
- [ ] Audio combination

**Tasks:**
1. Add TTS dependencies
   - TTS (coqui-tts), bark, silero, librosa, soundfile, pydub
2. Implement `backend/app/stage2/tts.py`
   - `TTSEngine` with backend abstraction
   - Coqui XTTS v2 as primary
   - Bark and Silero as fallbacks
   - `synthesize()`, `synthesize_batch()`, `synthesize_long_form()`
3. Add `timing.py` for duration estimation
   - WPM/CPS per language
   - Pause estimation from punctuation
   - Timing map generation
4. Audio processing utilities
   - Resampling, concatenation
   - Duration detection
5. TTS API endpoints
   - `POST /api/stage2/tts`
   - `POST /api/stage2/tts/longform`
   - `GET /api/stage2/tts/voices`

**Acceptance:**
- Synthesizes 10 sentences in < 10s on GPU
- RTF < 0.5 on GPU
- Timing map accuracy ±200ms
- Supports speed control (0.5x-2.0x)

### Week 4: TTS Quality & Edge Cases

**Goals:**
- [ ] Long-form text handling (auto chunking)
- [ ] Speaker selection and voice listing
- [ ] Kinyarwanda zero-shot quality baseline
- [ ] CPU fallback optimization

**Tasks:**
1. Implement `synthesize_long_form()` with sentence chunking
2. `prepare_for_tts()` in `sentences.py` (merge short, split long)
3. Speaker embedding support for XTTS
4. Voice listing endpoint with available speakers
5. CPU optimization (batch size, quantization flags)
6. Silero CPU fallback implementation
7. Kinyarwanda test set synthesis and MOS evaluation

**Acceptance:**
- Handles 500-page documents via chunking
- Speaker selection works
- CPU RTF < 2.0 with Silero
- Audio quality acceptable for target languages

---

## Phase 2.3: Pipeline Orchestration (Week 5)

**Goals:**
- [ ] End-to-end pipeline class
- [ ] Async job support
- [ ] Intermediate result persistence
- [ ] Error handling and partial results

**Tasks:**
1. Implement `ReadingPipeline` in `pipeline.py`
   - Config dataclass with all options
   - `run()` method orchestrating all stages
   - `preprocess()` → `translate()` → `synthesize()` → `combine()`
2. Async pipeline support
   - Job submission returns job_id
   - Status polling endpoint
   - Result retrieval endpoint
3. Intermediate persistence
   - Save processed document JSON
   - Save translations JSON
   - Save TTS results JSON
   - Save timing map JSON
   - Save pipeline summary
4. Error handling
   - Try/except per stage
   - Partial results on failure
   - Detailed error reporting
5. Pipeline API endpoints
   - `POST /api/stage2/pipeline`
   - `GET /api/stage2/pipeline/{job_id}`
   - `GET /api/stage2/pipeline/{job_id}/results`

**Acceptance:**
- Processes 50-page doc in < 5 min on GPU
- Async mode works correctly
- Partial results recoverable
- All intermediates saved

---

## Phase 2.4: Frontend Integration (Week 6)

**Goals:**
- [ ] Stage 2 UI components in React
- [ ] FocusEngine for interactive reading
- [ ] Translation panel, TTS panel, Interactive player

**Tasks:**
1. Update `frontend/src/App.tsx`
   - Add Stage 2 feature cards (Translate, TTS, Interactive)
   - Translation panel with language selector
   - TTS panel with speaker/speed controls
   - Interactive reading panel with audio player
2. Implement `frontend/src/lib/focusEngine.ts`
   - `FocusEngine` class for sync highlighting
   - `createFocusEngine()` factory
   - `createSentenceElements()` utility
   - Keyboard navigation (arrows, space)
   - Click-to-seek
   - CSS-injected styles
3. Add `focusEngine.test.ts` with Vitest
4. Wire up API calls to backend endpoints
5. Loading states and error handling
6. Responsive design for mobile

**Acceptance:**
- Translation panel works end-to-end
- TTS generates and plays audio
- Interactive player highlights sentences in sync
- Keyboard navigation functional
- Mobile-friendly layout

---

## Phase 2.5: Evaluation Framework (Week 7)

**Goals:**
- [ ] Automated translation evaluation (BLEU, chrF)
- [ ] Listening test generation (MUSHRA, ABX, Preference)
- [ ] Rating summarization with statistics
- [ ] OCR evaluation integration

**Tasks:**
1. `eval/metrics.py` - Shared metric functions
2. `eval/run_translation_eval.py`
   - SacreBLEU integration
   - COMET support (optional)
   - Batch translation evaluation
   - CSV/JSON output
3. `eval/make_listening_test.py`
   - MUSHRA test generator (HTML + JSON)
   - ABX test generator
   - Preference test generator
   - Audio file copying and anchor generation
4. `eval/summarize_ratings.py`
   - Load results from localStorage export
   - Statistical tests (t-test, binomial)
   - Report generation (text + JSON)
5. `eval/run_ocr_eval.py` - Stage 1 integration
6. Test data templates
   - `data/tts_eval_sentences_template.csv`
   - `data/kin_numbers_template.csv`

**Acceptance:**
- BLEU/chrF computed for test sets
- MUSHRA/ABX/Preference tests generate valid HTML
- Rating summary produces statistical report
- All scripts run via CLI

---

## Phase 2.6: Documentation & Polish (Week 8)

**Goals:**
- [ ] Complete all documentation files
- [ ] Docker configuration for Stage 2
- [ ] CI/CD integration
- [ ] Final testing and bug fixes

**Tasks:**
1. Documentation files
   - `docs/SRS.md` - This spec
   - `docs/ARCHITECTURE.md` - System architecture
   - `docs/IMPLEMENTATION_PLAN.md` - This plan
   - `docs/MODEL_EVALUATION_PLAN.md` - Evaluation methodology
   - `docs/USER_STUDY_PROTOCOL.md` - Listening test protocol
   - `docs/THESIS_MAP.md` - Thesis chapter mapping
   - `docs/INNOVATION_STATEMENT.md` - Novel contributions
2. Docker
   - Update `backend/Dockerfile` for Stage 2 deps
   - Create `docker-compose.stage2.yml` with GPU support
   - Model cache volumes
3. CI/CD
   - GitHub Actions for unit tests
   - Nightly integration tests
   - Weekly full evaluation (GPU runner)
4. Scripts
   - `scripts/feasibility_check.py` - Pre-deployment check
   - `scripts/run_checks.sh` - Full test suite
5. Final integration test
   - End-to-end: PDF → OCR → Translate → TTS → Play
   - All language pairs (Eng→Kin, Eng→Ara, Eng→Fra)
   - Mobile browser testing

**Acceptance:**
- All docs complete and consistent
- `docker compose -f docker-compose.stage2.yml up` works
- CI passes on every push
- Full pipeline demo functional

---

## Dependencies Summary

### New Python Packages (requirements-stage2.txt)
```
transformers>=4.35
torch>=2.1
accelerate>=0.24
sentencepiece>=0.1.99
sacremoses>=0.1
TTS>=0.22          # Coqui TTS
bark>=1.0          # Suno Bark
silero>=1.0        # Silero TTS
librosa>=0.10
soundfile>=0.12
pydub>=0.25
pysbd>=0.3
python-dotenv>=1.0
pandas>=2.0
scikit-learn>=1.3
scipy>=1.11
```

### New Frontend Dependencies (package.json)
```
vitest>=1.0          # Testing
typescript>=5.2      # Type checking
```

### System Dependencies (Dockerfile)
```
ffmpeg, libsndfile1, fonts-noto
CUDA 12.x (for GPU)
```

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| NLLB-200 download fails | Pre-download in Docker build; vendor model |
| XTTS v2 OOM on GPU | Batch size 1; gradient checkpointing; CPU fallback |
| Kinyarwanda TTS quality low | Measure MOS baseline; collect native data; fine-tune later |
| Audio combination fails | Return segments separately; ffmpeg fallback |
| Evaluation subjective | Standardized MUSHRA; n≥10 listeners; statistical tests |
| Model licensing | Verify NLLB (CC-BY-NC), XTTS (Coqui license), Bark (MIT) |

---

## Success Metrics

| Metric | Target |
|--------|--------|
| Eng→Kin BLEU | > 20 |
| Eng→Fra BLEU | > 35 |
| Kin TTS MOS (MUSHRA) | > 3.0 |
| Eng TTS MOS (MUSHRA) | > 4.0 |
| Pipeline latency (50 pages) | < 5 min GPU |
| Timing map accuracy | ±200ms |
| Cache hit rate | > 80% |
| Unit test coverage | > 80% |
| CI pass rate | 100% |