#!/usr/bin/env python3

import argparse
import csv
import os
import platform
import statistics
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR / "app" / "stage2"))

from mbaza_tts import MbazaTTS


def get_memory_mb():
    """Return current process RSS in MB."""
    try:
        import psutil

        process = psutil.Process(os.getpid())
        return process.memory_info().rss / (1024 * 1024)
    except ImportError:
        return None

def load_sentences(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def synthesize(engine, text, backend, language, filename=None):
    if backend == "mbaza":
        return engine.synthesize(text, lang=language)
    return engine.synthesize(text, filename=filename)


def benchmark(sentences, engine, warmup=1, backend="mms", language="kin"):
    results = []

    # Warm-up is intentionally not measured.
    if warmup > 0 and sentences:
        print(f"Running {warmup} warm-up synthesis...")
        for row in sentences[:warmup]:
            synthesize(
                engine,
                row["text"],
                backend,
                language,
                filename=f"_warmup_{row['id']}.wav",
            )

    print()
    print("Starting benchmark...")
    print("-" * 70)

    for index, row in enumerate(sentences, 1):
        sentence_id = row["id"]
        text = row["text"]

        start = time.perf_counter()

        result = synthesize(
            engine,
            text,
            backend,
            language,
            filename=f"benchmark_{sentence_id}.wav",
        )

        elapsed = (
            result.generation_seconds
            if backend == "mbaza"
            else time.perf_counter() - start
        )

        audio_duration = result.duration_seconds

        rtf = (
            elapsed / audio_duration
            if audio_duration > 0
            else None
        )

        results.append({
            "id": sentence_id,
            "text": text,
            "generation_seconds": elapsed,
            "audio_seconds": audio_duration,
            "rtf": rtf,
            "sample_rate": result.sample_rate,
        })

        print(
            f"[{index:02d}/{len(sentences)}] "
            f"{sentence_id} | "
            f"generation={elapsed:.3f}s | "
            f"audio={audio_duration:.3f}s | "
            f"RTF={rtf:.3f}"
        )

    return results

def mean_ci95(values):
    """Return mean, sample SD, and 95% CI using a t critical value."""
    n = len(values)

    if n == 0:
        return None, None, None, None

    mean_value = statistics.mean(values)

    if n < 2:
        return mean_value, None, None, None

    sd_value = statistics.stdev(values)

    # 95% two-sided t critical value for n=30 (df=29).
    t_critical = 2.045

    margin = t_critical * (sd_value / math.sqrt(n))

    return (
        mean_value,
        sd_value,
        mean_value - margin,
        mean_value + margin,
    )

def summarize(results):
    generation = [
        r["generation_seconds"]
        for r in results
    ]

    audio = [
        r["audio_seconds"]
        for r in results
    ]

    rtf = [
        r["rtf"]
        for r in results
        if r["rtf"] is not None
    ]

    generation_mean, generation_sd, generation_ci_low, generation_ci_high = (
        mean_ci95(generation)
    )

    rtf_mean, rtf_sd, rtf_ci_low, rtf_ci_high = (
        mean_ci95(rtf)
    )

    return {
        "sentences": len(results),

        "generation_mean_s": generation_mean,
        "generation_sd_s": generation_sd,
        "generation_ci95_low_s": generation_ci_low,
        "generation_ci95_high_s": generation_ci_high,

        "audio_total_s": sum(audio),

        "rtf_mean": rtf_mean,
        "rtf_sd": rtf_sd,
        "rtf_ci95_low": rtf_ci_low,
        "rtf_ci95_high": rtf_ci_high,
        "rtf_median": statistics.median(rtf) if rtf else None,

        "memory_mb": get_memory_mb(),
        "cpu_count": os.cpu_count(),
        "platform": platform.platform(),
        "python": platform.python_version(),
    }

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "sentences",
        help="CSV containing id,text",
    )

    parser.add_argument(
        "--output",
        default="eval/results/tts",
        help="Output directory",
    )

    parser.add_argument(
        "--language",
        default="kin",
        choices=["kin", "eng"],
    )

    parser.add_argument(
        "--backend",
        default="mms",
        choices=["mms", "mbaza"],
    )

    parser.add_argument(
        "--model",
        default="facebook/mms-tts-kin",
    )

    parser.add_argument(
        "--warmup",
        type=int,
        default=1,
    )
    parser.add_argument(
        "--generate-only",
        action="store_true",
        help="Generate audio files only; do not run or save benchmark metrics.",
    )

    args = parser.parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    sentences = load_sentences(args.sentences)

    if not sentences:
        raise RuntimeError("No sentences found in CSV.")

    print("=" * 70)
    print(f"{args.backend.upper()} TTS BENCHMARK")
    print("=" * 70)
    print(f"Backend  : {args.backend}")
    print(f"Language : {args.language}")
    model_name = (
        args.model
        if args.backend == "mms"
        else "Mbaza FastPitch/WaveGlow REST API"
    )
    print(f"Model    : {model_name}")
    print(f"Sentences: {len(sentences)}")
    print()

    load_seconds = None

    if args.backend == "mbaza":
        if args.language != "kin":
            parser.error("The Mbaza backend supports only --language kin.")
        engine = MbazaTTS()
        print("Using the running Mbaza API; its models are already loaded.")
    else:
        from app.stage2.tts import TTSConfig, TTSEngine

        audio_dir = (
            output_dir / "quality_audio" / args.backend
            if args.generate_only
            else output_dir / "audio"
        )
        config = TTSConfig(
            backend="mms",
            model_name=args.model,
            language=args.language,
            device="cpu",
            output_dir=str(audio_dir),
        )

        print("Loading MMS model...")

        load_start = time.perf_counter()

        engine = TTSEngine(config)

        # Force model loading before timing the sentences.
        engine._ensure_model()

        load_seconds = time.perf_counter() - load_start

        print(f"Model load time: {load_seconds:.2f}s")
        print()

    if args.generate_only:
        audio_dir = output_dir / "quality_audio" / args.backend
        audio_dir.mkdir(parents=True, exist_ok=True)
        print()
        print("=" * 70)
        print("AUDIO GENERATION ONLY")
        print("=" * 70)
        print(f"Output: {audio_dir}")
        print()
        for index, row in enumerate(sentences, 1):
            sentence_id = row["id"]
            text = row["text"]
            filename = audio_dir / f"{sentence_id}.wav"
            print(
                f"[{index:02d}/{len(sentences)}] "
                f"Generating {sentence_id}..."
            )
            if args.backend == "mbaza":
                result = engine.synthesize(text, lang=args.language)
                filename.write_bytes(result.audio_bytes)
            else:
                engine.synthesize(
                    text,
                    language=args.language,
                    filename=filename.name,
                )

        print()
        print(f"Generated {len(sentences)} audio files in: {audio_dir}")
        return

    results = benchmark(
        sentences,
        engine,
        warmup=args.warmup,
        backend=args.backend,
        language=args.language,
    )

    summary = summarize(results)

    output_prefix = "mbaza_" if args.backend == "mbaza" else ""
    results_file = output_dir / f"{output_prefix}results.csv"

    with open(
        results_file,
        "w",
        newline="",
        encoding="utf-8",
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=[
                "id",
                "text",
                "generation_seconds",
                "audio_seconds",
                "rtf",
                "sample_rate",
            ],
        )

        writer.writeheader()
        writer.writerows(results)

    summary["backend"] = args.backend
    summary["model"] = model_name
    summary["language"] = args.language
    summary["load_seconds"] = load_seconds
    summary["generation_metric"] = (
        "Mbaza API /speak request latency; FastPitch/WaveGlow preloaded by service"
        if args.backend == "mbaza"
        else "Local model synthesis latency"
    )

    summary_file = output_dir / f"{output_prefix}summary.csv"

    with open(
        summary_file,
        "w",
        newline="",
        encoding="utf-8",
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=summary.keys(),
        )

        writer.writeheader()
        writer.writerow(summary)

    print()
    print("=" * 70)
    print("BENCHMARK SUMMARY")
    print("=" * 70)

    for key, value in summary.items():
        if isinstance(value, float):
            print(f"{key}: {value:.3f}")
        else:
            print(f"{key}: {value}")

    print()
    print(f"Per-sentence results: {results_file}")
    print(f"Summary:              {summary_file}")


if __name__ == "__main__":
    main()