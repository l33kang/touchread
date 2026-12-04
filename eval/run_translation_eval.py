#!/usr/bin/env python3
"""
Translation Evaluation Script for Stage 2.

Evaluates translation quality using BLEU, COMET, and custom metrics.
"""
import argparse
import csv
import json
import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# Optional imports
try:
    import sacrebleu
    SACREBLEU_AVAILABLE = True
except ImportError:
    SACREBLEU_AVAILABLE = False

try:
    from comet import download_model, load_from_checkpoint
    COMET_AVAILABLE = True
except ImportError:
    COMET_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)


@dataclass
class TranslationResult:
    sentence_id: str
    source_text: str
    reference_text: str
    hypothesis_text: str
    source_lang: str
    target_lang: str
    bleu: float = 0.0
    chrf: float = 0.0
    comet: float = 0.0
    custom_score: float = 0.0
    latency_ms: int = 0


def normalize_for_bleu(text: str, language: str) -> str:
    """Normalize text for BLEU evaluation."""
    # SacreBLEU handles tokenization internally
    return text.strip()


def compute_bleu_chrf(references: list[str], hypotheses: list[str]) -> tuple[float, float]:
    """Compute BLEU and chrF scores using sacrebleu."""
    if not SACREBLEU_AVAILABLE:
        log.warning("sacrebleu not available, returning 0")
        return 0.0, 0.0

    # SacreBLEU expects list of references per hypothesis
    refs = [[r] for r in references]

    bleu = sacrebleu.corpus_bleu(hypotheses, refs)
    chrf = sacrebleu.corpus_chrf(hypotheses, refs)

    return bleu.score, chrf.score


def compute_comet(
    sources: list[str],
    references: list[str],
    hypotheses: list[str],
    model_name: str = "Unbabel/wmt22-comet-da",
) -> list[float]:
    """Compute COMET scores."""
    if not COMET_AVAILABLE:
        log.warning("COMET not available, returning zeros")
        return [0.0] * len(hypotheses)

    try:
        model_path = download_model(model_name)
        model = load_from_checkpoint(model_path)

        data = [
            {"src": s, "mt": h, "ref": r}
            for s, h, r in zip(sources, hypotheses, references)
        ]

        scores = model.predict(data, batch_size=8, gpus=0)
        return scores.scores
    except Exception as e:
        log.error(f"COMET computation failed: {e}")
        return [0.0] * len(hypotheses)


def run_translation(
    translator,
    source_text: str,
    source_lang: str,
    target_lang: str,
) -> tuple[str, int]:
    """Run translation using a persistent Translator instance."""
    result = translator.translate(
        source_text,
        source_lang=source_lang,
        target_lang=target_lang,
    )
    return result.translated_text, result.latency_ms

def evaluate_translations(
    input_csv: Path,
    output_dir: Path,
    model: str = "facebook/nllb-200-distilled-600M",
    compute_bleu: bool = True,
    compute_comet: bool = False,
) -> list[TranslationResult]:
    """Evaluate translations from a CSV file."""

    # Load input data
    test_cases = []
    with open(input_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            test_cases.append(row)

    if not test_cases:
        log.error("No test cases found")
        return []

    log.info(f"Evaluating {len(test_cases)} translations")
    from app.stage2.translate import Translator, TranslationConfig
    translator = Translator(
        config=TranslationConfig(model_name=model)
    )
    log.info("Translation engine initialized. Model will load on first translation.")

    # Run translations
    sources = []
    references = []
    hypotheses = []
    results = []

    for case in test_cases:
        sentence_id = case.get("sentence_id", case.get("id"))
        source_text = case["source_text"]
        reference_text = case.get("reference_text", "")
        source_lang = case["source_lang"]
        target_lang = case["target_lang"]

        log.info(f"Translating {sentence_id} ({source_lang} -> {target_lang})")

        try:
            hypothesis, latency = run_translation(
                translator, source_text, source_lang, target_lang
            )
        except Exception as e:
            log.error(f"Translation failed for {sentence_id}: {e}")
            hypothesis = ""
            latency = 0

        sources.append(source_text)
        references.append(reference_text)
        hypotheses.append(hypothesis)

        results.append(TranslationResult(
            sentence_id=sentence_id,
            source_text=source_text,
            reference_text=reference_text,
            hypothesis_text=hypothesis,
            source_lang=source_lang,
            target_lang=target_lang,
            latency_ms=latency,
        ))

    # Compute BLEU and chrF
    if compute_bleu and SACREBLEU_AVAILABLE:
        log.info("Computing BLEU and chrF...")
        for i, (ref, hyp) in enumerate(zip(references, hypotheses)):
            if ref and hyp:
                refs = [[ref]]
                bleu = sacrebleu.corpus_bleu([hyp], refs)
                chrf = sacrebleu.corpus_chrf([hyp], refs)
                results[i].bleu = bleu.score
                results[i].chrf = chrf.score

    # Compute COMET
    if compute_comet and COMET_AVAILABLE:
        log.info("Computing COMET...")
        comet_scores = compute_comet(sources, references, hypotheses)
        for i, score in enumerate(comet_scores):
            results[i].comet = score

    # Custom quality score
    for r in results:
        if r.reference_text and r.hypothesis_text:
            # Simple length ratio + word overlap
            ref_words = set(r.reference_text.lower().split())
            hyp_words = set(r.hypothesis_text.lower().split())
            if ref_words:
                overlap = len(ref_words & hyp_words) / len(ref_words)
                length_ratio = min(len(r.hypothesis_text), len(r.reference_text)) / \
                               max(len(r.hypothesis_text), len(r.reference_text))
                r.custom_score = (overlap + length_ratio) / 2

    return results


def main():
    parser = argparse.ArgumentParser(description="Translation Evaluation for Stage 2")
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Input CSV with source/reference translations",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("eval/results/translation"),
        help="Output directory",
    )
    parser.add_argument(
        "--model",
        default="facebook/nllb-200-distilled-600M",
        help="Translation model to evaluate",
    )
    parser.add_argument(
        "--bleu",
        action="store_true",
        help="Compute BLEU and chrF (requires sacrebleu)",
    )
    parser.add_argument(
        "--comet",
        action="store_true",
        help="Compute COMET scores (requires comet)",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        help="Output CSV file",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        help="Output JSON file",
    )

    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    results = evaluate_translations(
        input_csv=args.input,
        output_dir=args.output_dir,
        model=args.model,
        compute_bleu=args.bleu,
        compute_comet=args.comet,
    )

    # Print summary
    if results:
        avg_bleu = sum(r.bleu for r in results) / len(results)
        avg_chrf = sum(r.chrf for r in results) / len(results)
        avg_comet = sum(r.comet for r in results) / len(results)
        avg_custom = sum(r.custom_score for r in results) / len(results)
        avg_latency = sum(r.latency_ms for r in results) / len(results)

        log.info("=" * 50)
        log.info("TRANSLATION EVALUATION SUMMARY")
        log.info("=" * 50)
        log.info(f"Sentences evaluated: {len(results)}")
        log.info(f"Average BLEU: {avg_bleu:.2f}")
        log.info(f"Average chrF: {avg_chrf:.2f}")
        log.info(f"Average COMET: {avg_comet:.4f}")
        log.info(f"Average Custom Score: {avg_custom:.4f}")
        log.info(f"Average Latency: {avg_latency:.0f}ms")

        # Per-language-pair breakdown
        pairs = set((r.source_lang, r.target_lang) for r in results)
        for src, tgt in sorted(pairs):
            pair_results = [r for r in results if r.source_lang == src and r.target_lang == tgt]
            log.info(f"  {src}->{tgt}: BLEU={sum(r.bleu for r in pair_results)/len(pair_results):.2f}, "
                     f"chrF={sum(r.chrf for r in pair_results)/len(pair_results):.2f} (n={len(pair_results)})")

    # Save results
    if args.output_csv:
        with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "sentence_id", "source_text", "reference_text", "hypothesis_text",
                "source_lang", "target_lang", "bleu", "chrf", "comet",
                "custom_score", "latency_ms"
            ])
            for r in results:
                writer.writerow([
                    r.sentence_id, r.source_text, r.reference_text, r.hypothesis_text,
                    r.source_lang, r.target_lang, r.bleu, r.chrf, r.comet,
                    r.custom_score, r.latency_ms
                ])
        log.info(f"Results saved to {args.output_csv}")

    if args.output_json:
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump([r.__dict__ for r in results], f, indent=2, ensure_ascii=False)
        log.info(f"Results saved to {args.output_json}")


if __name__ == "__main__":
    main()