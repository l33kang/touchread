# Model Evaluation Plan: Stage 2 Translation & TTS

## Overview

This document defines the evaluation methodology for Stage 2 models:
- **Translation**: NLLB-200 600M (and alternatives)
- **TTS**: XTTS v2, Bark, Silero

Evaluation covers automatic metrics, subjective listening tests, and statistical analysis.

---

## 1. Translation Evaluation

### 1.1 Test Sets

| Language Pair | Source | Sentences | Domain |
|---------------|--------|-----------|--------|
| Eng → Kin | Custom + Flores-200 | 500 | General, Education |
| Eng → Ara | Flores-200 + Custom | 500 | General, News |
| Eng → Fra | Flores-200 | 500 | General |
| Eng → Swa | Flores-200 + Custom | 300 | General |
| Kin → Eng | Back-translation | 200 | General |

**Data Sources:**
- Flores-200 (Facebook AI) - 200 languages, dev/test splits
- Custom Kinyarwanda parallel corpus (INES-Ruhengeri)
- Custom Arabic educational texts
- Back-translation for reverse direction

### 1.2 Automatic Metrics

| Metric | Tool | Purpose |
|--------|------|---------|
| BLEU | sacreBLEU | N-gram precision, standard MT metric |
| chrF | sacreBLEU | Character n-gram F-score, better for morphologically rich languages |
| COMET | Unbabel COMET | Neural quality estimation, correlates with human |
| Custom Score | Custom | Length ratio + word overlap heuristic |

**sacreBLEU Configuration:**
```bash
# BLEU
sacrebleu -t wmt22 -l eng-kin --echo "hypothesis.txt" < references.txt

# chrF
sacrebleu -t wmt22 -l eng-kin --chrf --echo "hypothesis.txt" < references.txt
```

**Significance Testing:**
- Bootstrap resampling (1000 iterations) for confidence intervals
- Pairwise comparison between models (Williams test)

### 1.3 Human Evaluation (Supplementary)

**Adequacy/Fluency Rating (1-5 scale):**
- 100 sentences per language pair
- 3 annotators per sentence
- Inter-annotator agreement (Krippendorff's α)

**Error Analysis:**
- Categorize errors: mistranslation, omission, addition, word order, grammar
- Focus on Kinyarwanda-specific issues (noun classes, agreement)

---

## 2. TTS Evaluation

### 2.1 Test Sets

| Language | Sentences | Source | Duration |
|----------|-----------|--------|----------|
| English | 50 | Custom + LJSpeech subset | ~5 min |
| Kinyarwanda | 50 | Custom educational | ~5 min |
| Arabic | 30 | Custom | ~3 min |

**Sentence Types (per language):**
- 10 short (5-10 words)
- 20 medium (10-20 words)
- 10 long (20-30 words)
- 5 with numbers/dates
- 5 with abbreviations
- 5 questions/exclamations

See `data/tts_eval_sentences_template.csv`

### 2.2 Listening Test Methodologies

#### MUSHRA (ITU-R BS.1534)
**Purpose:** Quality rating relative to reference

**Conditions per item:**
1. Reference (original human speech)
2. Hidden Reference (same as 1, different file)
3. Anchor (low quality: 8kHz, mono, compressed)
4. System A (XTTS v2)
5. System B (Bark)
6. System C (Silero) - if language supported

**Procedure:**
- 20 items per test (4 per sentence type)
- Listeners rate 0-100 (Bad-Excellent)
- Reference must be rated ≥ 90 (screening)
- Hidden reference should match reference
- Anchor should be rated ≤ 30

**Listeners:** Minimum 15 native/fluent speakers per language

#### ABX Discrimination Test
**Purpose:** Detect perceptual differences

**Procedure:**
- A = Reference, B = System, X = randomly A or B
- Listener identifies if X = A or X = B
- 20 trials per system per listener
- Chance level = 50%

**Analysis:**
- Binomial test vs chance
- d' (sensitivity index) calculation

#### Pairwise Preference
**Purpose:** Direct system comparison

**Procedure:**
- A vs B (randomized order)
- 7-point scale: -3 (Strong A) to +3 (Strong B), 0 = Neutral
- 15 comparisons per system pair

**Analysis:**
- Sign test vs neutral
- Mean preference score with CI

### 2.3 Automatic Metrics (Supplementary)

| Metric | Tool | Notes |
|--------|------|-------|
| MOSNet | NVIDIA | Predicts MOS from audio |
| DNSMOS | Microsoft | No-reference quality |
| WER (ASR) | Whisper | Transcribe synthesis, compare to text |
| RTF | Custom | Real-time factor measurement |

---

## 3. Statistical Analysis

### 3.1 Translation
- **Primary**: BLEU, chrF with 95% bootstrap CI
- **Comparison**: Williams test for correlated BLEU scores
- **Significance**: p < 0.05 (Bonferroni corrected for multiple comparisons)

### 3.2 TTS (MUSHRA)
- **ANOVA**: Repeated measures (condition × item)
- **Post-hoc**: Tukey HSD for pairwise condition comparison
- **Screening**: Exclude listeners failing hidden reference/anchor checks
- **Effect size**: η² (eta-squared)

### 3.3 TTS (ABX)
- **Binomial test**: p < 0.05 vs chance (50%)
- **d' calculation**: z(hit rate) - z(false alarm rate)

### 3.4 TTS (Preference)
- **Sign test**: vs neutral (0)
- **Mean preference**: with 95% CI

---

## 4. Evaluation Schedule

### Phase 1: Baseline (Week 1-2)
- [ ] Download/prepare test sets
- [ ] Run automatic metrics on all models
- [ ] Generate listening test materials

### Phase 2: Listening Tests (Week 3-4)
- [ ] Recruit listeners (15 per language)
- [ ] Conduct MUSHRA tests (online or lab)
- [ ] Conduct ABX tests
- [ ] Conduct Preference tests

### Phase 3: Analysis (Week 5)
- [ ] Statistical analysis
- [ ] Error analysis (translation)
- [ ] Generate evaluation report

### Phase 4: Regression (Ongoing)
- [ ] CI integration for automatic metrics
- [ ] Nightly translation eval
- [ ] Weekly TTS eval (subset)

---

## 5. Reporting

### 5.1 Translation Report
| Model | BLEU | chrF | COMET | Latency (ms/sent) |
|-------|------|------|-------|-------------------|
| NLLB-200 600M | | | | |
| NLLB-200 1.3B | | | | |
| M2M100 418M | | | | |

### 5.2 TTS Report
| System | MUSHRA Mean | CI | ABX Acc | Pref Score | RTF (GPU) |
|--------|-------------|-----|---------|------------|-----------|
| Reference | 100 | - | - | - | - |
| Hidden Ref | | | - | - | - |
| Anchor | | | - | - | - |
| XTTS v2 | | | | | |
| Bark | | | | | |
| Silero | | | | | |

### 5.3 Per-Language Breakdown
Separate tables for English, Kinyarwanda, Arabic.

---

## 6. Tools and Scripts

| Script | Purpose |
|--------|---------|
| `eval/run_translation_eval.py` | Automatic translation metrics |
| `eval/make_listening_test.py` | Generate MUSHRA/ABX/Preference tests |
| `eval/summarize_ratings.py` | Analyze listening test results |
| `eval/metrics.py` | Shared metric functions |

### Output Formats
- **JSON**: Machine-readable results for CI
- **CSV**: Spreadsheet-compatible
- **Markdown/HTML**: Human-readable reports
- **LaTeX**: Paper-ready tables

---

## 7. Acceptance Criteria

| Metric | Threshold |
|--------|-----------|
| Eng→Kin BLEU | > 20 |
| Eng→Fra BLEU | > 35 |
| Eng→Ara BLEU | > 25 |
| Kin TTS MOS (MUSHRA) | > 3.0 |
| Eng TTS MOS (MUSHRA) | > 4.0 |
| TTS RTF (GPU) | < 0.5 |
| Statistical significance | p < 0.05 |
| Inter-annotator agreement (α) | > 0.6 |

---

## 8. Ethical Considerations

- **Listener consent**: Written consent, right to withdraw
- **Data privacy**: No personal info collected beyond language proficiency
- **Compensation**: Fair payment for listener time
- **Bias mitigation**: Randomize condition order, balance item difficulty
- **Accessibility**: Test interface WCAG 2.1 AA compliant