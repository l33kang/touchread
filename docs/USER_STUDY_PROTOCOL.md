# User Study Protocol: Stage 2 Listening Tests

## Study Overview

**Title:** Subjective Evaluation of Neural TTS for Low-Resource Languages (Kinyarwanda, Arabic)

**Objective:** Measure perceived quality of XTTS v2, Bark, and Silero TTS systems for Kinyarwanda and Arabic using standardized listening test methodologies (MUSHRA, ABX, Preference).

**Duration:** ~30-45 minutes per participant

**Location:** Online (web-based) or Lab (INES-Ruhengeri)

---

## 1. Participant Requirements

### Inclusion Criteria
- Native speaker of Kinyarwanda OR Arabic
- Age 18-65
- Normal hearing (self-reported)
- Access to quiet environment and good headphones/speakers
- Fluent in English (for instructions)

### Target Sample Size
- **Kinyarwanda:** 15-20 participants
- **Arabic:** 15-20 participants
- **Total:** 30-40 participants

### Recruitment
- University students/staff (INES-Ruhengeri, partner institutions)
- Community language groups
- Online platforms (Prolific, local networks)

### Compensation
- $15-20 USD equivalent per participant
- Or course credit / certificate

---

## 2. Test Design

### Test Types & Order
1. **Training/Practice** (5 min) - 3 items with feedback
2. **MUSHRA** (15-20 min) - 20 items
3. **Break** (5 min)
4. **ABX** (10 min) - 20 trials
5. **Preference** (10 min) - 15 comparisons

**Total: ~45 minutes**

### Counterbalancing
- Condition order randomized per participant
- Item order randomized
- A/B assignment randomized in ABX and Preference

---

## 3. Stimuli Preparation

### Audio Specifications
- **Sample rate:** 22050 Hz (XTTS), 24000 Hz (Bark), 16000 Hz (Silero)
- **Format:** WAV, 16-bit PCM
- **Normalization:** -23 LUFS (EBU R128)
- **Duration:** 2-8 seconds per sentence

### Conditions (MUSHRA)
| Condition | Description |
|-----------|-------------|
| Reference | Human native speaker recording |
| Hidden Reference | Copy of reference, different filename |
| Anchor | Reference downsampled to 8kHz, mono, 64kbps MP3 |
| XTTS v2 | Coqui XTTS v2 zero-shot |
| Bark | Suno Bark v2 (English speaker) |
| Silero | Silero v4 (if language supported) |

### Items
- 20 sentences per language (from `data/tts_eval_sentences_template.csv`)
- Balanced: 4 short, 8 medium, 4 long, 2 numbers, 2 abbreviations
- Each sentence synthesized by all systems

### Quality Control
- All audio normalized to -23 LUFS
- Silence trimmed (100ms lead/trail)
- Format: WAV, 16-bit, mono
- Verified by native speaker before test

---

## 4. Test Interface

### Platform
- Web-based (HTML/JS) served locally
- Works on desktop Chrome/Firefox/Safari
- Responsive for tablet (minimum 1024px width)

### MUSHRA Interface
```
┌─────────────────────────────────────┐
│ Item 1: "Muraho, urakoze kwiga."    │
├─────────────────────────────────────┤
│ Reference          [████████░░] 80  │
│ Hidden Reference   [██████████] 95  │
│ XTTS v2            [███████░░░] 70  │
│ Bark               [██████░░░░] 60  │
│ Silero             [████████░░] 80  │
│ Anchor             [████░░░░░░] 30  │
└─────────────────────────────────────┘
```
- Sliders 0-100, default 50
- Play buttons per condition
- "Next" button enabled after all rated

### ABX Interface
```
┌─────────────────────────────────────┐
│ Trial 1                             │
├─────────────────────────────────────┤
│ A (Reference)  [▶]                  │
│ B (System)     [▶]                  │
│ X (Unknown)    [▶]                  │
│                                     │
│ Is X the same as A or B?            │
│ [X = A]          [X = B]            │
└─────────────────────────────────────┘
```
- Auto-advance after selection
- No replay limit

### Preference Interface
```
┌─────────────────────────────────────┐
│ Comparison 1                        │
├─────────────────────────────────────┤
│ A (Reference)  [▶]                  │
│ B (System)     [▶]                  │
│                                     │
│ Preference:                         │
│ [Strong A] [Mod A] [Slight A] [=] [Slight B] [Mod B] [Strong B] │
└─────────────────────────────────────┘
```
- 7-point scale buttons
- Auto-advance

---

## 5. Procedure

### Pre-Session
1. **Consent** - Digital consent form
2. **Demographics** - Age, gender, language background, hearing
3. **Audio Check** - Play calibration tone, adjust volume
4. **Headphone Check** - Stereo test (left/right/both)

### Training Phase
- 3 MUSHRA items with known answers
- Feedback after each ("You rated Reference 60, expected >90")
- 2 ABX trials with feedback
- 2 Preference trials with feedback

### Main Test
- No feedback
- Progress bar shown
- Can pause between sections
- Auto-save to localStorage every 30s

### Post-Session
- NASA-TLX workload questionnaire (optional)
- Open feedback text box
- Compensation instructions

---

## 6. Data Collection

### Stored Data (per participant)
```json
{
  "participant_id": "anon_001",
  "language": "kin",
  "demographics": {
    "age": 24,
    "gender": "F",
    "native_language": "Kinyarwanda",
    "english_proficiency": "fluent",
    "hearing_issues": false
  },
  "mushra": {
    "item_1": {"Reference": 95, "Hidden Reference": 92, "XTTS v2": 65, ...},
    ...
  },
  "abx": {
    "trial_1": {"choice": "A", "correct": true, "rt_ms": 3200},
    ...
  },
  "preference": {
    "comp_1": {"rating": 1, "system": "XTTS v2"},
    ...
  },
  "timing": {
    "start": "2026-11-24T10:00:00Z",
    "end": "2026-11-24T10:42:00Z",
    "breaks": [...]
  }
}
```

### Data Privacy
- No names, emails, or IP addresses stored
- Participant ID = random string
- Data stored locally, exported manually
- Deleted after analysis complete

---

## 7. Quality Control

### Screening Criteria (Exclude if)
- Reference rated < 90 on >2 items
- Hidden reference rated < 80 on >2 items
- Anchor rated > 50 on >2 items
- Failed headphone check
- Completed in < 20 minutes (too fast)
- > 30% ABX trials at chance (binomial p > 0.05)

### Attention Checks
- 2 "obvious" MUSHRA items (reference vs silence)
- 1 ABX trial where X = A with 5s silence in B
- Must pass all to include data

---

## 8. Analysis Plan

### MUSHRA
1. Screen participants (Section 7)
2. Compute mean ratings per condition
3. Repeated measures ANOVA (condition × item)
4. Tukey HSD post-hoc
5. Effect size (η²)
6. Visualize: bar chart with 95% CI

### ABX
1. Accuracy per system per participant
2. Binomial test vs 50% chance
3. d' (sensitivity) calculation
4. Group-level proportion test

### Preference
1. Mean preference score per system
2. Sign test vs neutral (0)
3. Distribution of ratings
4. Effect size (Cohen's d)

### Combined
- Correlation between MUSHRA and Preference
- Language comparison (Kin vs Ara)

---

## 9. Ethical Compliance

### IRB/Ethics Review
- Submit protocol to INES-Ruhengeri Ethics Committee
- Obtain approval before recruitment
- Reference: "Low-Resource TTS Evaluation"

### Informed Consent
- Written consent (digital)
- Includes: purpose, procedures, risks, benefits, confidentiality, withdrawal rights
- Separate consent for audio recording (if any)

### Risk Mitigation
- **Risk:** Listening fatigue
  - **Mitigation:** Breaks, max 45 min, volume limits
- **Risk:** Hearing damage
  - **Mitigation:** Calibration, max 85 dB SPL, headphone check
- **Risk:** Privacy breach
  - **Mitigation:** Anonymized IDs, no PII, local storage

### Data Management
- Raw data: Encrypted, access-limited
- Processed data: Anonymized, shared with team
- Retention: 5 years per institutional policy
- Destruction: Secure deletion

---

## 10. Timeline

| Week | Activity |
|------|----------|
| 1 | Ethics submission, stimulus preparation |
| 2 | Ethics approval, pilot testing (3 participants) |
| 3-4 | Main data collection |
| 5 | Data cleaning, screening |
| 6 | Statistical analysis |
| 7 | Report writing |

---

## 11. Deliverables

1. **Ethics approval letter**
2. **Consent form template**
3. **Stimuli package** (audio files + metadata)
4. **Test interface** (HTML/JS, deployed locally)
5. **Raw data** (anonymized JSON per participant)
6. **Analysis scripts** (Python, reproducible)
7. **Final report** (methods, results, discussion)
8. **Presentation slides** (for thesis defense)

---

## Appendix A: Consent Form Template

```
INFORMED CONSENT FORM

Study Title: Subjective Evaluation of Neural TTS for Kinyarwanda and Arabic

Researcher: Ali Salaheldin, INES-Ruhengeri
Contact: ali.salaheldin@ines.ac.rw

PURPOSE:
This study evaluates the quality of computer-generated speech (text-to-speech)
for Kinyarwanda and Arabic languages. Your ratings will help improve these systems.

PROCEDURES:
You will listen to short audio samples and rate their quality using sliders
(MUSHRA), identify matching samples (ABX), and indicate preferences.
The session takes approximately 45 minutes.

RISKS:
Minimal. You will listen to audio at comfortable volumes. You may experience
mild listening fatigue. Breaks are provided.

BENEFITS:
No direct benefit to you. Your participation helps advance speech technology
for African languages.

CONFIDENTIALITY:
Your data will be anonymized (random ID). No names or contact info stored.
Results reported in aggregate only.

VOLUNTARY PARTICIPATION:
You may withdraw at any time without penalty. Compensation prorated.

COMPENSATION:
$15 USD equivalent (or course credit) for complete session.

CONTACT:
Questions: ali.salaheldin@ines.ac.rw
Ethics Committee: ethics@ines.ac.rw

By clicking "I Agree", you confirm you have read and understood this form
and voluntarily consent to participate.

[ ] I Agree    [ ] I Do Not Agree
```

---

## Appendix B: Demographics Questionnaire

```
1. Age: _____
2. Gender: [ ] Male  [ ] Female  [ ] Other  [ ] Prefer not to say
3. Native language: _______________
4. Other languages spoken fluently: _______________
5. English proficiency: [ ] Native  [ ] Fluent  [ ] Intermediate  [ ] Basic
6. Do you have any hearing difficulties? [ ] Yes  [ ] No
7. Do you use hearing aids? [ ] Yes  [ ] No
8. How often do you use text-to-speech or screen readers?
   [ ] Daily  [ ] Weekly  [ ] Monthly  [ ] Rarely  [ ] Never
9. Device for test: [ ] Desktop  [ ] Laptop  [ ] Tablet  [ ] Phone
10. Audio output: [ ] Headphones  [ ] Earbuds  [ ] Speakers
```