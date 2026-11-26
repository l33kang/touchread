#!/usr/bin/env python3
"""
OCR Evaluation Script for Stage 2.

Evaluates OCR accuracy using CER/WER against ground truth.
Supports multiple languages and document categories.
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

import jiwer
import rapidfuzz.distance.Levenshtein as lev

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)


@dataclass
class EvaluationResult:
    document_id: str
    filename: str
    language: str
    category: str
    cer: float
    wer: float
    char_errors: int
    word_errors: int
    char_total: int
    word_total: int
    processing_time_sec: float
    ocr_engine: str
    notes: str = ""


def normalize_text(text: str, language: str) -> str:
    """Normalize text for evaluation."""
    # Basic normalization
    text = text.strip()
    # Collapse whitespace
    text = " ".join(text.split())
    # Lowercase for comparison
    text = text.lower()
    return text


def compute_cer_wer(reference: str, hypothesis: str) -> tuple[float, float]:
    """Compute Character Error Rate and Word Error Rate."""
    if not reference:
        return 1.0 if hypothesis else 0.0, 1.0 if hypothesis else 0.0

    # Use jiwer for standard metrics
    try:
        cer = jiwer.cer(reference, hypothesis)
        wer = jiwer.wer(reference, hypothesis)
        return float(cer), float(wer)
    except Exception:
        # Fallback to rapidfuzz
        ref_chars = list(reference)
        hyp_chars = list(hypothesis)
        ref_words = reference.split()
        hyp_words = hypothesis.split()

        char_dist = lev.distance(ref_chars, hyp_chars)
        word_dist = lev.distance(ref_words, hyp_words)

        cer = char_dist / max(len(ref_chars), 1)
        wer = word_dist / max(len(ref_words), 1)
        return cer, wer


def run_ocr(
    input_path: str,
    output_path: str,
    language: str,
    engine: str = "tesseract",
) -> float:
    """Run OCR on input file and return processing time."""
    import time

    start = time.time()

    if engine == "tesseract":
        # Use tesseract directly
        subprocess.run([
            "tesseract",
            input_path,
            output_path.replace(".txt", ""),
            "-l", language,
            "--oem", "1",
            "--psm", "3",
        ], check=True, capture_output=True)
    elif engine == "ocrmypdf":
        # Use OCRmyPDF for PDF input
        subprocess.run([
            "ocrmypdf",
            "-l", language,
            "--sidecar", output_path,
            "--force-ocr",
            input_path,
            "/dev/null",
        ], check=True, capture_output=True)
    else:
        raise ValueError(f"Unknown engine: {engine}")

    return time.time() - start


def load_ground_truth(gt_path: str) -> str:
    """Load ground truth text from file."""
    with open(gt_path, "r", encoding="utf-8") as f:
        return f.read()


def load_ocr_result(ocr_path: str) -> str:
    """Load OCR result from file."""
    with open(ocr_path, "r", encoding="utf-8") as f:
        return f.read()


def evaluate_document(
    doc_id: str,
    input_path: str,
    gt_path: str,
    language: str,
    category: str,
    output_dir: Path,
    engine: str = "tesseract",
) -> EvaluationResult:
    """Evaluate a single document."""
    log.info(f"Evaluating {doc_id} ({category}, {language})")

    # Run OCR
    ocr_output = output_dir / f"{doc_id}_ocr.txt"
    proc_time = run_ocr(input_path, str(ocr_output), language, engine)

    # Load texts
    gt_text = load_ground_truth(gt_path)
    ocr_text = load_ocr_result(str(ocr_output))

    # Normalize
    gt_norm = normalize_text(gt_text, language)
    ocr_norm = normalize_text(ocr_text, language)

    # Compute metrics
    cer, wer = compute_cer_wer(gt_norm, ocr_norm)

    # Detailed counts
    ref_chars = list(gt_norm)
    hyp_chars = list(ocr_norm)
    ref_words = gt_norm.split()
    hyp_words = ocr_norm.split()

    char_errors = lev.distance(ref_chars, hyp_chars)
    word_errors = lev.distance(ref_words, hyp_words)

    result = EvaluationResult(
        document_id=doc_id,
        filename=Path(input_path).name,
        language=language,
        category=category,
        cer=cer,
        wer=wer,
        char_errors=char_errors,
        word_errors=word_errors,
        char_total=len(ref_chars),
        word_total=len(ref_words),
        processing_time_sec=proc_time,
        ocr_engine=engine,
    )

    log.info(f"  CER: {cer:.2%}, WER: {wer:.2%}, Time: {proc_time:.1f}s")
    return result


def main():
    parser = argparse.ArgumentParser(description="OCR Evaluation for Stage 2")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/test_set_manifest.csv"),
        help="Test set manifest CSV",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Data directory",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("eval/results"),
        help="Output directory for results",
    )
    parser.add_argument(
        "--engine",
        choices=["tesseract", "ocrmypdf"],
        default="tesseract",
        help="OCR engine to use",
    )
    parser.add_argument(
        "--language",
        help="Filter by language (eng, kin, ara)",
    )
    parser.add_argument(
        "--category",
        help="Filter by category",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        help="Output CSV file for results",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        help="Output JSON file for results",
    )

    args = parser.parse_args()

    # Load manifest
    documents = []
    with open(args.manifest, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if args.language and row["language"] != args.language:
                continue
            if args.category and row["category"] != args.category:
                continue
            documents.append(row)

    if not documents:
        log.error("No documents match the filter criteria")
        sys.exit(1)

    log.info(f"Evaluating {len(documents)} documents")

    # Create output directory
    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Run evaluations
    results = []
    for doc in documents:
        input_path = args.data_dir / doc["filename"]
        gt_path = args.data_dir / doc["ground_truth_path"]

        if not input_path.exists():
            log.warning(f"Input file not found: {input_path}")
            continue
        if not gt_path.exists():
            log.warning(f"Ground truth not found: {gt_path}")
            continue

        try:
            result = evaluate_document(
                doc_id=doc["document_id"],
                input_path=str(input_path),
                gt_path=str(gt_path),
                language=doc["language"],
                category=doc["category"],
                output_dir=args.output_dir,
                engine=args.engine,
            )
            results.append(result)
        except Exception as e:
            log.error(f"Failed to evaluate {doc['document_id']}: {e}")

    # Print summary
    if results:
        avg_cer = sum(r.cer for r in results) / len(results)
        avg_wer = sum(r.wer for r in results) / len(results)
        total_time = sum(r.processing_time_sec for r in results)

        log.info("=" * 50)
        log.info("EVALUATION SUMMARY")
        log.info("=" * 50)
        log.info(f"Documents evaluated: {len(results)}")
        log.info(f"Average CER: {avg_cer:.2%}")
        log.info(f"Average WER: {avg_wer:.2%}")
        log.info(f"Total processing time: {total_time:.1f}s")

        # Per-category breakdown
        categories = set(r.category for r in results)
        for cat in sorted(categories):
            cat_results = [r for r in results if r.category == cat]
            cat_cer = sum(r.cer for r in cat_results) / len(cat_results)
            cat_wer = sum(r.wer for r in cat_results) / len(cat_results)
            log.info(f"  {cat}: CER={cat_cer:.2%}, WER={cat_wer:.2%} (n={len(cat_results)})")

        # Per-language breakdown
        languages = set(r.language for r in results)
        for lang in sorted(languages):
            lang_results = [r for r in results if r.language == lang]
            lang_cer = sum(r.cer for r in lang_results) / len(lang_results)
            lang_wer = sum(r.wer for r in lang_results) / len(lang_results)
            log.info(f"  {lang}: CER={lang_cer:.2%}, WER={lang_wer:.2%} (n={len(lang_results)})")

    # Save results
    if args.output_csv:
        with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "document_id", "filename", "language", "category",
                "cer", "wer", "char_errors", "word_errors",
                "char_total", "word_total", "processing_time_sec",
                "ocr_engine", "notes"
            ])
            for r in results:
                writer.writerow([
                    r.document_id, r.filename, r.language, r.category,
                    r.cer, r.wer, r.char_errors, r.word_errors,
                    r.char_total, r.word_total, r.processing_time_sec,
                    r.ocr_engine, r.notes
                ])
        log.info(f"Results saved to {args.output_csv}")

    if args.output_json:
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump([r.__dict__ for r in results], f, indent=2)
        log.info(f"Results saved to {args.output_json}")


if __name__ == "__main__":
    main()