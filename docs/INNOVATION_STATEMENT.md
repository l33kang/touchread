# Innovation Statement: readablePDF Stage 2

## Novel Contributions

This document articulates the novel technical contributions of Stage 2 of the readablePDF project, distinguishing them from prior work in OCR, NMT, TTS, and accessible reading systems.

---

## 1. Integrated Translation-TTS Pipeline for Low-Resource Languages

### Prior Work
- **OCR pipelines**: Tesseract, OCRmyPDF, commercial APIs (Google, AWS, Azure) - focus on text extraction
- **Translation**: Standalone NMT services (Google Translate, DeepL, HuggingFace models) - no document structure preservation
- **TTS**: Standalone synthesis (gTTS, Coqui, ElevenLabs, Azure) - no alignment with source document
- **Reading tools**: Read-aloud features (Edge Immersive Reader, Voice Dream) - limited to clean HTML/EPUB, not scanned PDFs

### Innovation
**First integrated pipeline that:**
1. Takes scanned PDF → OCR → Structure detection → Translation → TTS → Synchronized highlighting
2. Preserves document structure (headings, figures, paragraphs) through translation
3. Generates sentence-level timing maps for precise audio-text synchronization
4. Handles low-resource languages (Kinyarwanda, Arabic) with zero-shot/few-shot models

**Technical Enablers:**
- NLLB-200 600M (200 languages including Kinyarwanda)
- XTTS v2 multilingual zero-shot TTS (17 languages + zero-shot)
- Custom sentence segmentation optimized for TTS (merge short, split long)
- File-based caching for translation/TTS (content-addressable, SHA256)

---

## 2. Document-Structure-Aware Translation

### Prior Work
- Sentence-level translation (standard NMT)
- Document-level NMT (limited to high-resource, requires full context)
- Format-preserving translation (XML/HTML tags) - not for scanned PDF structure

### Innovation
**Structure-preserving translation for scanned documents:**
1. Preprocess OCR output → detect sections (headings, figures, paragraphs)
2. Translate at sentence level but maintain section hierarchy
3. Preserve figure placeholders, page references, cross-references
4. Output aligned bilingual document (source + target per sentence)

**Key Technical Detail:**
```python
# Pipeline preserves structure:
ProcessedDocument(sections=[
    DocumentSection(title="Chapter 1", level=1, sentences=[
        TranslatedSentence(source="Welcome.", target="Murakaza neza."),
        ...
    ]),
    DocumentSection(title="Section 1.1", level=2, sentences=[...])
])
```

---

## 3. TTS-Optimized Sentence Segmentation

### Prior Work
- Standard NLP sentence tokenizers (NLTK, spaCy, Stanza)
- Rule-based (punctuation-based)
- ML-based (no TTS-specific optimization)

### Innovation
**Sentence segmentation designed for TTS synthesis:**
1. **Merge short sentences** (< 10 chars) that cause choppy speech
2. **Split long sentences** (> 500 chars) at conjunctions/commas for natural pauses
2. **Abbreviation handling** (Dr., U.S., etc.) with language-specific lists
3. **Language-specific rules** (Kinyarwanda, Arabic punctuation)
4. **Output optimized for XTTS v2** (512 token limit, natural prosody)

**Algorithm:**
```python
def prepare_for_tts(sentences, language, max_length=500):
    # 1. Segment with NLTK/pysbd
    # 2. Fix abbreviation splits
    # 3. Merge short (< min_length)
    # 4. Split long at conjunctions
    # 5. Return TTS-ready sentences
```

---

## 4. Multi-Backend TTS Abstraction with Automatic Fallback

### Prior Work
- Single TTS engine per application
- Manual fallback logic
- No unified interface for diverse backends

### Innovation
**Unified TTS abstraction layer:**
1. **Common interface** for Coqui XTTS, Suno Bark, Silero
2. **Automatic backend selection** based on language, hardware, quality needs
3. **Automatic CPU fallback** when GPU OOM
4. **Speaker management** across backends (XTTS: 400+, Bark: 9, Silero: 5)
5. **Unified timing estimation** for synchronization

**Backend Matrix:**
| Backend | Languages | GPU | CPU RTF | Quality | Use Case |
|---------|-----------|-----|---------|---------|----------|
| XTTS v2 | 17 + zero-shot | ✓ | ~1.5 | High | Primary |
| Bark | EN + some | ✓ | ~3.0 | High | EN fallback |
| Silero | 5 langs | ✗ | ~0.5 | Medium | CPU-only |

---

## 5. FocusEngine: Web-Based Synchronized Highlighting

### Prior Work
- Desktop apps (Voice Dream, @Voice) - native, not web
- Browser extensions - limited to HTML content
- Karaoke libraries - music-focused, not speech
- PDF.js + audio - manual sync, no sentence-level

### Innovation
**Zero-dependency, web-native synchronization engine:**
1. **Timing map driven** (sentence → start_ms, end_ms)
2. **Debounced time updates** (50ms default, configurable)
3. **Smooth scrolling** (CSS scroll-behavior, center alignment)
4. **Keyboard navigation** (arrows, space, Home/End)
5. **Click-to-seek** (sentence elements as targets)
6. **CSS-injected styles** (no external CSS needed)
7. **Framework agnostic** (Vanilla JS, works with React/Vue/Svelte)

**Core Algorithm:**
```javascript
// Debounced timeupdate handler
handleTimeUpdate() {
  if (now - lastUpdate < debounce) return;
  const newIndex = findSentenceAtTime(audio.currentTime * 1000);
  if (newIndex !== currentIndex) {
    updateClasses(newIndex);
    scrollToSentence(newIndex);
    onSentenceChange(sentence, newIndex);
  }
}
```

---

## 6. End-to-End Evaluation Framework

### Prior Work
- Separate evaluation scripts for BLEU, MOS, etc.
- Manual listening test setup
- No standardized statistical analysis

### Innovation
**Reproducible, automated evaluation suite:**
1. **Translation**: BLEU/chrF/COMET with bootstrap CI, Williams test
2. **TTS Listening Tests**: MUSHRA/ABX/Preference generators (HTML+JSON)
3. **Statistical Analysis**: ANOVA, Tukey HSD, binomial tests, effect sizes
4. **Report Generation**: Markdown + JSON + LaTeX tables
5. **CI Integration**: Nightly automatic metric computation

**Listening Test Innovation:**
- Web-based MUSHRA/ABX/Preference (no native app needed)
- Auto-generates anchors (8kHz downsample)
- LocalStorage auto-save (crash recovery)
- Headphone check + attention checks built-in
- Screening criteria implemented in analysis

---

## 7. Kinyarwanda-Specific Innovations

### 7.1 First Comprehensive Kinyarwanda TTS Evaluation
- Zero-shot XTTS v2 MOS baseline (MUSHRA, n≥15)
- ABX discrimination vs human speech
- Kinyarwanda number pronunciation template (`kin_numbers_template.csv`)
- Abbreviation/number normalization for Kinyarwanda TTS

### 7.2 Kinyarwanda Translation Benchmark
- Custom parallel corpus (education domain)
- NLLB-200 600M vs 1.3B comparison
- Error taxonomy for Bantu languages (noun class agreement)

---

## 8. Reproducibility & Open Science

### Innovations in Reproducibility
1. **Complete Docker environment** (GPU + CPU, all models cached)
2. **Feasibility check script** (`scripts/feasibility_check.py`) - validates env pre-run
3. **Deterministic evaluation** (fixed seeds, versioned models)
4. **Open data templates** (CSV for sentences, numbers, manifest)
5. **OpenAPI 3.0 spec** for API contract testing

---

## Summary of Claims

| # | Claim | Validation |
|---|-------|------------|
| 1 | First integrated OCR→Translation→TTS→Sync pipeline for scanned PDFs | Architecture diagram, pipeline code |
| 2 | Structure-preserving translation for scanned docs | `preprocess.py`, `pipeline.py` |
| 3 | TTS-optimized sentence segmentation | `sentences.py` |
| 4 | Multi-backend TTS with auto-fallback | `tts.py` |
| 5 | Web-native sync highlighting (FocusEngine) | `focusEngine.ts` |
| 6 | Automated MUSHRA/ABX/Preference generation | `make_listening_test.py` |
| 7 | Statistical analysis with effect sizes | `summarize_ratings.py` |
| 8 | Kinyarwanda TTS/Translation benchmarks | `data/kin_numbers_template.csv`, eval results |

---

## Impact

**Technical:** Enables accessible reading for 12M+ Kinyarwanda speakers, 400M+ Arabic speakers
**Scientific:** First systematic evaluation of zero-shot TTS for Kinyarwanda
**Social:** Open-source, privacy-preserving, runs offline/on-premise
**Educational:** Language learning (synchronized bilingual text+audio)

---

## Intellectual Property

- **Code**: MIT License (open source)
- **Models**: NLLB-200 (CC-BY-NC 4.0), XTTS v2 (Coqui Public Model License), Bark (MIT)
- **Data**: Custom Kinyarwanda corpus (CC-BY 4.0), Flores-200 (CC-BY 4.0)
- **Evaluation**: Original protocols (CC-BY 4.0)

---

## Future Patentable Innovations

1. **Adaptive sentence segmentation for TTS** (language-aware merge/split)
2. **Timing map generation from zero-shot TTS** (no forced alignment needed)
3. **Structure-preserving document translation** (scanned PDF → bilingual structured doc)
4. **Multi-backend TTS orchestration** (quality/cost/latency routing)