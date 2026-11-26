"""
Evaluation metrics for Stage 2 pipeline.

Provides standardized metrics computation for OCR, translation, TTS,
and end-to-end pipeline evaluation.
"""
import math
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class OCRMetrics:
    """OCR evaluation metrics."""
    cer: float  # Character Error Rate
    wer: float  # Word Error Rate
    char_accuracy: float
    word_accuracy: float
    char_errors: int
    word_errors: int
    char_total: int
    word_total: int

    @classmethod
    def from_counts(
        cls,
        char_errors: int,
        word_errors: int,
        char_total: int,
        word_total: int,
    ) -> "OCRMetrics":
        cer = char_errors / max(char_total, 1)
        wer = word_errors / max(word_total, 1)
        return cls(
            cer=cer,
            wer=wer,
            char_accuracy=1 - cer,
            word_accuracy=1 - wer,
            char_errors=char_errors,
            word_errors=word_errors,
            char_total=char_total,
            word_total=word_total,
        )

    def to_dict(self) -> dict:
        return {
            "cer": round(self.cer, 4),
            "wer": round(self.wer, 4),
            "char_accuracy": round(self.char_accuracy, 4),
            "word_accuracy": round(self.word_accuracy, 4),
            "char_errors": self.char_errors,
            "word_errors": self.word_errors,
            "char_total": self.char_total,
            "word_total": self.word_total,
        }


@dataclass
class TranslationMetrics:
    """Translation evaluation metrics."""
    bleu: float
    chrf: float
    comet: Optional[float]
    custom_score: float
    latency_ms: float

    def to_dict(self) -> dict:
        return {
            "bleu": round(self.bleu, 2),
            "chrf": round(self.chrf, 2),
            "comet": round(self.comet, 4) if self.comet is not None else None,
            "custom_score": round(self.custom_score, 4),
            "latency_ms": round(self.latency_ms, 1),
        }


@dataclass
class TTSMetrics:
    """TTS evaluation metrics."""
    mos: Optional[float]  # Mean Opinion Score (1-5)
    sim: Optional[float]  # Speaker similarity (0-1)
    wer: Optional[float]  # Word Error Rate from ASR
    cer: Optional[float]  # Character Error Rate from ASR
    rtf: float  # Real-time factor (synthesis_time / audio_duration)
    latency_ms: float
    audio_duration_sec: float
    sample_rate: int

    def to_dict(self) -> dict:
        return {
            "mos": round(self.mos, 2) if self.mos is not None else None,
            "sim": round(self.sim, 3) if self.sim is not None else None,
            "wer": round(self.wer, 4) if self.wer is not None else None,
            "cer": round(self.cer, 4) if self.cer is not None else None,
            "rtf": round(self.rtf, 3),
            "latency_ms": round(self.latency_ms, 1),
            "audio_duration_sec": round(self.audio_duration_sec, 2),
            "sample_rate": self.sample_rate,
        }


@dataclass
class PipelineMetrics:
    """End-to-end pipeline metrics."""
    total_latency_ms: float
    ocr_latency_ms: float
    translation_latency_ms: float
    tts_latency_ms: float
    ocr_metrics: Optional[OCRMetrics]
    translation_metrics: Optional[TranslationMetrics]
    tts_metrics: Optional[TTSMetrics]
    success: bool
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "total_latency_ms": round(self.total_latency_ms, 1),
            "ocr_latency_ms": round(self.ocr_latency_ms, 1),
            "translation_latency_ms": round(self.translation_latency_ms, 1),
            "tts_latency_ms": round(self.tts_latency_ms, 1),
            "ocr_metrics": self.ocr_metrics.to_dict() if self.ocr_metrics else None,
            "translation_metrics": self.translation_metrics.to_dict() if self.translation_metrics else None,
            "tts_metrics": self.tts_metrics.to_dict() if self.tts_metrics else None,
            "success": self.success,
            "error": self.error,
        }


def compute_wer(reference: str, hypothesis: str) -> float:
    """Compute Word Error Rate."""
    ref_words = reference.strip().split()
    hyp_words = hypothesis.strip().split()

    if not ref_words:
        return 1.0 if hyp_words else 0.0

    # Levenshtein distance
    n, m = len(ref_words), len(hyp_words)
    dp = [[0] * (m + 1) for _ in range(n + 1)]

    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if ref_words[i - 1] == hyp_words[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(
                    dp[i - 1][j],    # deletion
                    dp[i][j - 1],    # insertion
                    dp[i - 1][j - 1] # substitution
                )

    return dp[n][m] / n


def compute_cer(reference: str, hypothesis: str) -> float:
    """Compute Character Error Rate."""
    ref_chars = list(reference.strip())
    hyp_chars = list(hypothesis.strip())

    if not ref_chars:
        return 1.0 if hyp_chars else 0.0

    n, m = len(ref_chars), len(hyp_chars)
    dp = [[0] * (m + 1) for _ in range(n + 1)]

    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if ref_chars[i - 1] == hyp_chars[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(
                    dp[i - 1][j],
                    dp[i][j - 1],
                    dp[i - 1][j - 1]
                )

    return dp[n][m] / n


def compute_bleu_score(
    references: List[List[str]],
    hypotheses: List[str],
    max_n: int = 4,
    smooth: bool = True,
) -> float:
    """
    Compute BLEU score (simplified version).

    For production, use sacrebleu library.
    """
    if not hypotheses or not references:
        return 0.0

    # Count n-grams
    def get_ngrams(tokens: List[str], n: int):
        return [tuple(tokens[i:i+n]) for i in range(len(tokens) - n + 1)]

    precisions = []
    for n in range(1, max_n + 1):
        match_count = 0
        total_count = 0

        for hyp, refs in zip(hypotheses, references):
            hyp_ngrams = get_ngrams(hyp.split(), n)
            if not hyp_ngrams:
                continue

            # Get max count across references
            ref_ngram_counts = {}
            for ref in refs:
                for ng in get_ngrams(ref.split(), n):
                    ref_ngram_counts[ng] = ref_ngram_counts.get(ng, 0) + 1

            for ng in hyp_ngrams:
                if ng in ref_ngram_counts:
                    match_count += 1
            total_count += len(hyp_ngrams)

        if total_count == 0:
            precision = 1e-10 if smooth else 0.0
        else:
            precision = match_count / total_count
        precisions.append(precision)

    # Geometric mean of precisions
    if any(p == 0 for p in precisions):
        if smooth:
            precisions = [max(p, 1e-10) for p in precisions]
        else:
            return 0.0

    geo_mean = math.exp(sum(math.log(p) for p in precisions) / len(precisions))

    # Brevity penalty
    hyp_lengths = sum(len(h.split()) for h in hypotheses)
    ref_lengths = sum(min(len(r.split()) for r in refs) for refs in references)

    if hyp_lengths > ref_lengths:
        bp = 1.0
    else:
        bp = math.exp(1 - ref_lengths / hyp_lengths) if hyp_lengths > 0 else 0.0

    return bp * geo_mean * 100  # Return as percentage


def compute_chrf_score(
    references: List[List[str]],
    hypotheses: List[str],
    n: int = 6,
    beta: float = 2.0,
) -> float:
    """
    Compute chrF score (character n-gram F-score).

    For production, use sacrebleu library.
    """
    if not hypotheses or not references:
        return 0.0

    def get_char_ngrams(text: str, n: int):
        chars = list(text.replace(" ", ""))  # Remove spaces for char n-grams
        return [tuple(chars[i:i+n]) for i in range(len(chars) - n + 1)]

    total_precision = 0.0
    total_recall = 0.0
    count = 0

    for hyp, refs in zip(hypotheses, references):
        hyp_ngrams = {}
        for n_val in range(1, n + 1):
            for ng in get_char_ngrams(hyp, n_val):
                hyp_ngrams[ng] = hyp_ngrams.get(ng, 0) + 1

        if not hyp_ngrams:
            continue

        # Best reference
        best_f = 0.0
        for ref in refs:
            ref_ngrams = {}
            for n_val in range(1, n + 1):
                for ng in get_char_ngrams(ref, n_val):
                    ref_ngrams[ng] = ref_ngrams.get(ng, 0) + 1

            if not ref_ngrams:
                continue

            # Compute overlap
            overlap = 0
            for ng, count_hyp in hyp_ngrams.items():
                overlap += min(count_hyp, ref_ngrams.get(ng, 0))

            precision = overlap / sum(hyp_ngrams.values())
            recall = overlap / sum(ref_ngrams.values())

            if precision + recall > 0:
                f = (1 + beta**2) * precision * recall / (beta**2 * precision + recall)
                best_f = max(best_f, f)

        total_precision += best_f
        count += 1

    return (total_precision / count * 100) if count > 0 else 0.0


def compute_rtf(synthesis_time_sec: float, audio_duration_sec: float) -> float:
    """Compute Real-Time Factor."""
    if audio_duration_sec <= 0:
        return float('inf')
    return synthesis_time_sec / audio_duration_sec


def aggregate_metrics(metrics_list: List[dict], prefix: str = "") -> dict:
    """Aggregate multiple metric dictionaries."""
    if not metrics_list:
        return {}

    # Get all keys from first metric
    keys = metrics_list[0].keys()
    aggregated = {}

    for key in keys:
        values = [m.get(key) for m in metrics_list if m.get(key) is not None]
        if not values:
            aggregated[f"{prefix}{key}"] = None
            continue

        if isinstance(values[0], (int, float)):
            aggregated[f"{prefix}{key}_mean"] = sum(values) / len(values)
            aggregated[f"{prefix}{key}_min"] = min(values)
            aggregated[f"{prefix}{key}_max"] = max(values)
            aggregated[f"{prefix}{key}_std"] = (
                math.sqrt(sum((v - aggregated[f"{prefix}{key}_mean"])**2 for v in values) / len(values))
                if len(values) > 1 else 0.0
            )

    return aggregated