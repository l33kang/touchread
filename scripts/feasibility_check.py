#!/usr/bin/env python3
"""
Feasibility Check for Stage 2 Pipeline.

Checks if all required dependencies, models, and resources are available
for the translation and TTS pipeline.
"""
import argparse
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)


def check_python_packages() -> dict:
    """Check if required Python packages are installed."""
    packages = {
        # Stage 1
        "fastapi": "fastapi",
        "uvicorn": "uvicorn",
        "pytesseract": "pytesseract",
        "opencv": "cv2",
        "pymupdf": "fitz",
        "pikepdf": "pikepdf",
        "reportlab": "reportlab",
        "pillow": "PIL",
        "numpy": "numpy",
        "redis": "redis",
        "rq": "rq",
        "pydantic": "pydantic",
        "jiwer": "jiwer",
        "rapidfuzz": "rapidfuzz",
        "wordfreq": "wordfreq",
        "arabic_reshaper": "arabic_reshaper",
        "python_bidi": "bidi",
        # Stage 2
        "torch": "torch",
        "transformers": "transformers",
        "sentencepiece": "sentencepiece",
        "accelerate": "accelerate",
        "sacremoses": "sacremoses",
        "tts": "TTS",
        "librosa": "librosa",
        "soundfile": "soundfile",
        "pydub": "pydub",
        "nltk": "nltk",
        "pandas": "pandas",
        "scikit_learn": "sklearn",
        "scipy": "scipy",
        "pysbd": "pysbd",
        "python_dotenv": "dotenv",
    }

    results = {}
    for name, import_name in packages.items():
        try:
            __import__(import_name)
            results[name] = True
        except ImportError:
            results[name] = False

    return results


def check_system_tools() -> dict:
    """Check if required system tools are available."""
    tools = {
        "tesseract": "tesseract --version",
        "ocrmypdf": "ocrmypdf --version",
        "ghostscript": "gs --version",
        "ffmpeg": "ffmpeg -version",
        "qpdf": "qpdf --version",
        "unpaper": "unpaper --version",
    }

    results = {}
    for name, cmd in tools.items():
        try:
            result = subprocess.run(cmd.split(), capture_output=True, timeout=5)
            results[name] = result.returncode == 0
        except (subprocess.SubprocessError, FileNotFoundError):
            results[name] = False

    return results


def check_tesseract_languages() -> dict:
    """Check if required Tesseract language models are installed."""
    languages = ["eng", "kin", "ara"]
    results = {}

    try:
        result = subprocess.run(
            ["tesseract", "--list-langs"],
            capture_output=True,
            text=True,
            timeout=5
        )
        available = result.stdout.strip().split("\n")[1:]  # Skip header
        available = [l.strip() for l in available if l.strip()]

        for lang in languages:
            # Check both standard and tessdata_best names
            results[lang] = lang in available or f"{lang}.traineddata" in available
    except Exception:
        for lang in languages:
            results[lang] = False

    return results


def check_disk_space(path: str = "/data", min_gb: float = 10.0) -> dict:
    """Check available disk space."""
    try:
        stat = shutil.disk_usage(path)
        free_gb = stat.free / (1024**3)
        return {
            "path": path,
            "free_gb": round(free_gb, 2),
            "total_gb": round(stat.total / (1024**3), 2),
            "sufficient": free_gb >= min_gb,
        }
    except Exception as e:
        return {
            "path": path,
            "error": str(e),
            "sufficient": False,
        }


def check_gpu() -> dict:
    """Check GPU availability for ML inference."""
    results = {
        "cuda_available": False,
        "cuda_version": None,
        "mps_available": False,
        "device_count": 0,
    }

    try:
        import torch
        results["cuda_available"] = torch.cuda.is_available()
        if results["cuda_available"]:
            results["cuda_version"] = torch.version.cuda
            results["device_count"] = torch.cuda.device_count()
        results["mps_available"] = hasattr(torch.backends, "mps") and torch.backends.mps.is_available()
    except Exception:
        pass

    return results


def check_model_downloads() -> dict:
    """Check if models can be downloaded (network connectivity)."""
    import urllib.request

    test_urls = [
        "https://huggingface.co",
        "https://github.com/tesseract-ocr/tessdata_best",
    ]

    results = {}
    for url in test_urls:
        try:
            req = urllib.request.Request(url, method="HEAD")
            response = urllib.request.urlopen(req, timeout=10)
            results[url] = response.status == 200
        except Exception:
            results[url] = False

    return results


def check_nltk_data() -> dict:
    """Check if NLTK data is available."""
    results = {}
    try:
        import nltk
        data_path = nltk.data.path[0] if nltk.data.path else ""
        results["punkt"] = (Path(data_path) / "tokenizers" / "punkt").exists()
        results["punkt_tab"] = (Path(data_path) / "tokenizers" / "punkt_tab").exists()
    except Exception:
        results["punkt"] = False
        results["punkt_tab"] = False
    return results


def main():
    parser = argparse.ArgumentParser(description="Stage 2 Feasibility Check")
    parser.add_argument(
        "--data-dir",
        default="/data",
        help="Data directory to check disk space",
    )
    parser.add_argument(
        "--min-disk-gb",
        type=float,
        default=10.0,
        help="Minimum required disk space in GB",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )
    args = parser.parse_args()

    log.info("Running Stage 2 feasibility check...")
    print()

    all_passed = True

    # Python packages
    print("=== Python Packages ===")
    pkg_results = check_python_packages()
    for name, available in pkg_results.items():
        status = "✓" if available else "✗"
        print(f"  {status} {name}")
        if not available:
            all_passed = False

    print()

    # System tools
    print("=== System Tools ===")
    tool_results = check_system_tools()
    for name, available in tool_results.items():
        status = "✓" if available else "✗"
        print(f"  {status} {name}")
        if not available:
            all_passed = False

    print()

    # Tesseract languages
    print("=== Tesseract Languages ===")
    lang_results = check_tesseract_languages()
    for name, available in lang_results.items():
        status = "✓" if available else "✗"
        print(f"  {status} {name}")
        if not available:
            all_passed = False

    print()

    # GPU
    print("=== GPU / Acceleration ===")
    gpu_results = check_gpu()
    for name, value in gpu_results.items():
        if isinstance(value, bool):
            status = "✓" if value else "✗"
            print(f"  {status} {name}")
        else:
            print(f"  - {name}: {value}")

    print()

    # Disk space
    print("=== Disk Space ===")
    disk_results = check_disk_space(args.data_dir, args.min_disk_gb)
    if "error" in disk_results:
        print(f"  ✗ Error: {disk_results['error']}")
        all_passed = False
    else:
        status = "✓" if disk_results["sufficient"] else "✗"
        print(f"  {status} Free: {disk_results['free_gb']:.1f} GB / {disk_results['total_gb']:.1f} GB (need {args.min_disk_gb} GB)")
        if not disk_results["sufficient"]:
            all_passed = False

    print()

    # Network
    print("=== Network Connectivity ===")
    net_results = check_model_downloads()
    for url, available in net_results.items():
        status = "✓" if available else "✗"
        print(f"  {status} {url}")
        if not available:
            all_passed = False

    print()

    # NLTK data
    print("=== NLTK Data ===")
    nltk_results = check_nltk_data()
    for name, available in nltk_results.items():
        status = "✓" if available else "✗"
        print(f"  {status} {name}")
        if not available:
            all_passed = False

    print()
    print("=" * 40)
    if all_passed:
        print("✓ All checks passed! Stage 2 pipeline should work.")
        sys.exit(0)
    else:
        print("✗ Some checks failed. Please install missing dependencies.")
        sys.exit(1)


if __name__ == "__main__":
    main()