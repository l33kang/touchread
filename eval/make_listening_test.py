#!/usr/bin/env python3
"""
Listening Test Generator for TTS Evaluation.

Creates MUSHRA-style or ABX listening tests for subjective TTS evaluation.
"""
import argparse
import csv
import json
import logging
import os
import random
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)


@dataclass
class ListeningTestItem:
    """A single item in the listening test."""
    item_id: str
    reference_text: str
    condition_a_path: str  # Reference/original
    condition_b_path: str  # System under test
    condition_a_label: str
    condition_b_label: str
    randomize_order: bool = True


@dataclass
class ListeningTestConfig:
    """Configuration for listening test."""
    test_type: str  # "mushra", "abx", "preference"
    items: List[ListeningTestItem]
    output_dir: Path
    instructions: str
    rating_scale: dict  # e.g., {"min": 1, "max": 5, "labels": {...}}
    num_listeners: int = 10


def create_mushra_test(
    reference_audio_dir: Path,
    system_audio_dirs: dict,  # {system_name: Path}
    reference_texts: dict,  # {item_id: text}
    output_dir: Path,
    test_name: str = "mushra_test",
    items_per_page: int = 5,
) -> Path:
    """
    Create a MUSHRA-style listening test.

    MUSHRA (Multiple Stimuli with Hidden Reference and Anchor)
    presents the reference, hidden reference, anchor, and systems
    simultaneously for each item.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Get all item IDs from reference texts
    item_ids = sorted(reference_texts.keys())

    # Create test structure
    test_data = {
        "test_type": "MUSHRA",
        "test_name": test_name,
        "instructions": (
            "You will hear multiple audio samples for each item. "
            "One is the reference (original), one is a hidden reference, "
            "one is an anchor (low quality), and the rest are systems under test. "
            "Rate each sample on a scale of 0-100 for quality, "
            "where 100 is 'Excellent' and 0 is 'Bad'. "
            "The reference should always be rated 100."
        ),
        "rating_scale": {"min": 0, "max": 100, "step": 1},
        "items": [],
    }

    # Audio file extensions to look for
    extensions = [".wav", ".mp3", ".flac", ".ogg"]

    for item_id in item_ids:
        # Find reference audio
        ref_audio = None
        for ext in extensions:
            candidate = reference_audio_dir / f"{item_id}{ext}"
            if candidate.exists():
                ref_audio = candidate
                break

        if not ref_audio:
            log.warning(f"Reference audio not found for {item_id}")
            continue

        # Find system audios
        conditions = []
        conditions.append({
            "label": "Reference",
            "path": str(ref_audio.relative_to(output_dir)),
            "type": "reference",
        })

        # Add hidden reference (same as reference but different filename)
        hidden_ref = output_dir / "audio" / "hidden" / f"{item_id}_hidden{ref_audio.suffix}"
        hidden_ref.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ref_audio, hidden_ref)
        conditions.append({
            "label": "Hidden Reference",
            "path": str(hidden_ref.relative_to(output_dir)),
            "type": "hidden_reference",
        })

        # Add anchor (low quality version)
        anchor = output_dir / "audio" / "anchor" / f"{item_id}_anchor{ref_audio.suffix}"
        anchor.parent.mkdir(parents=True, exist_ok=True)
        # Create low-quality anchor by resampling to 8kHz
        import subprocess
        subprocess.run([
            "ffmpeg", "-y", "-i", str(ref_audio),
            "-ar", "8000", "-ac", "1",
            str(anchor)
        ], capture_output=True)
        conditions.append({
            "label": "Anchor",
            "path": str(anchor.relative_to(output_dir)),
            "type": "anchor",
        })

        # Add system conditions
        for sys_name, sys_dir in system_audio_dirs.items():
            sys_audio = None
            for ext in extensions:
                candidate = sys_dir / f"{item_id}{ext}"
                if candidate.exists():
                    sys_audio = candidate
                    break

            if sys_audio:
                # Copy to output
                sys_out = output_dir / "audio" / "systems" / sys_name / f"{item_id}{sys_audio.suffix}"
                sys_out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(sys_audio, sys_out)
                conditions.append({
                    "label": sys_name,
                    "path": str(sys_out.relative_to(output_dir)),
                    "type": "system",
                })
            else:
                log.warning(f"System audio not found: {sys_name}/{item_id}")

        # Randomize order (except reference should be first for MUSHRA)
        system_conditions = [c for c in conditions if c["type"] == "system"]
        random.shuffle(system_conditions)

        final_conditions = [
            conditions[0],  # Reference
            conditions[1],  # Hidden reference
        ] + system_conditions + [conditions[2]]  # Anchor last

        test_data["items"].append({
            "item_id": item_id,
            "reference_text": reference_texts.get(item_id, ""),
            "conditions": final_conditions,
        })

    # Save test configuration
    test_file = output_dir / f"{test_name}.json"
    with open(test_file, "w", encoding="utf-8") as f:
        json.dump(test_data, f, indent=2)

    # Generate HTML test page
    html_file = output_dir / f"{test_name}.html"
    generate_mushra_html(test_data, html_file)

    log.info(f"MUSHRA test created: {test_file}")
    log.info(f"HTML test page: {html_file}")
    return test_file


def create_abx_test(
    reference_audio_dir: Path,
    system_audio_dirs: dict,
    reference_texts: dict,
    output_dir: Path,
    test_name: str = "abx_test",
) -> Path:
    """
    Create an ABX listening test.

    In ABX testing, listeners hear A (reference), B (system), then X
    (randomly either A or B), and must identify whether X is A or B.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    item_ids = sorted(reference_texts.keys())
    extensions = [".wav", ".mp3", ".flac", ".ogg"]

    test_data = {
        "test_type": "ABX",
        "test_name": test_name,
        "instructions": (
            "You will hear three audio samples: A, B, and X. "
            "A is the reference, B is a system output. "
            "X is randomly either A or B. "
            "Your task: Is X the same as A or the same as B?"
        ),
        "items": [],
    }

    for item_id in item_ids:
        # Find reference
        ref_audio = None
        for ext in extensions:
            candidate = reference_audio_dir / f"{item_id}{ext}"
            if candidate.exists():
                ref_audio = candidate
                break

        if not ref_audio:
            continue

        for sys_name, sys_dir in system_audio_dirs.items():
            sys_audio = None
            for ext in extensions:
                candidate = sys_dir / f"{item_id}{ext}"
                if candidate.exists():
                    sys_audio = candidate
                    break

            if not sys_audio:
                continue

            # Create trial
            # Randomly assign X
            x_is_a = random.choice([True, False])

            test_data["items"].append({
                "trial_id": f"{item_id}_{sys_name}",
                "item_id": item_id,
                "system": sys_name,
                "reference_text": reference_texts.get(item_id, ""),
                "A_path": str(ref_audio.relative_to(output_dir)),
                "B_path": str(sys_audio.relative_to(output_dir)),
                "X_path": str(ref_audio.relative_to(output_dir)) if x_is_a else str(sys_audio.relative_to(output_dir)),
                "X_is_A": x_is_a,
                "correct_answer": "A" if x_is_a else "B",
            })

    test_file = output_dir / f"{test_name}.json"
    with open(test_file, "w", encoding="utf-8") as f:
        json.dump(test_data, f, indent=2)

    # Generate HTML
    html_file = output_dir / f"{test_name}.html"
    generate_abx_html(test_data, html_file)

    log.info(f"ABX test created: {test_file}")
    return test_file


def create_preference_test(
    reference_audio_dir: Path,
    system_audio_dirs: dict,
    reference_texts: dict,
    output_dir: Path,
    test_name: str = "preference_test",
) -> Path:
    """
    Create a pairwise preference test.

    Listeners hear two samples and indicate preference.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    item_ids = sorted(reference_texts.keys())
    extensions = [".wav", ".mp3", ".flac", ".ogg"]

    test_data = {
        "test_type": "PREFERENCE",
        "test_name": test_name,
        "instructions": (
            "You will hear two audio samples for each comparison. "
            "Rate which one you prefer, or if they're equal. "
            "Consider naturalness, clarity, and overall quality."
        ),
        "rating_scale": {
            "min": -3,
            "max": 3,
            "labels": {
                -3: "Strongly prefer A",
                -2: "Moderately prefer A",
                -1: "Slightly prefer A",
                0: "No preference",
                1: "Slightly prefer B",
                2: "Moderately prefer B",
                3: "Strongly prefer B",
            }
        },
        "items": [],
    }

    for item_id in item_ids:
        ref_audio = None
        for ext in extensions:
            candidate = reference_audio_dir / f"{item_id}{ext}"
            if candidate.exists():
                ref_audio = candidate
                break

        if not ref_audio:
            continue

        for sys_name, sys_dir in system_audio_dirs.items():
            sys_audio = None
            for ext in extensions:
                candidate = sys_dir / f"{item_id}{ext}"
                if candidate.exists():
                    sys_audio = candidate
                    break

            if not sys_audio:
                continue

            # Randomize A/B order
            a_is_ref = random.choice([True, False])

            test_data["items"].append({
                "comparison_id": f"{item_id}_{sys_name}",
                "item_id": item_id,
                "system": sys_name,
                "reference_text": reference_texts.get(item_id, ""),
                "A_path": str(ref_audio.relative_to(output_dir)) if a_is_ref else str(sys_audio.relative_to(output_dir)),
                "B_path": str(sys_audio.relative_to(output_dir)) if a_is_ref else str(ref_audio.relative_to(output_dir)),
                "A_label": "Reference" if a_is_ref else sys_name,
                "B_label": sys_name if a_is_ref else "Reference",
            })

    test_file = output_dir / f"{test_name}.json"
    with open(test_file, "w", encoding="utf-8") as f:
        json.dump(test_data, f, indent=2)

    html_file = output_dir / f"{test_name}.html"
    generate_preference_html(test_data, html_file)

    log.info(f"Preference test created: {test_file}")
    return test_file


def generate_mushra_html(test_data: dict, output_path: Path) -> None:
    """Generate HTML page for MUSHRA test."""
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{test_data['test_name']} - MUSHRA Listening Test</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 900px; margin: 0 auto; padding: 20px; }}
        .item {{ border: 1px solid #ddd; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
        .item-header {{ display: flex; justify-content: space-between; margin-bottom: 15px; }}
        .condition {{ margin: 15px 0; padding: 15px; background: #f9f9f9; border-radius: 6px; }}
        .condition label {{ font-weight: bold; display: block; margin-bottom: 10px; }}
        .slider {{ width: 100%; }}
        .reference-text {{ font-style: italic; color: #666; margin-bottom: 15px; padding: 10px; background: #f0f0f0; border-radius: 4px; }}
        button {{ background: #007bff; color: white; border: none; padding: 12px 24px; border-radius: 4px; cursor: pointer; font-size: 16px; }}
        button:hover {{ background: #0056b3; }}
        .progress {{ margin-top: 20px; text-align: center; color: #666; }}
        .hidden {{ display: none; }}
    </style>
</head>
<body>
    <h1>{test_data['test_name']}</h1>
    <div class="instructions">
        <p>{test_data['instructions']}</p>
        <p><strong>Rating Scale:</strong> {test_data['rating_scale']['min']} = Bad to {test_data['rating_scale']['max']} = Excellent</p>
    </div>

    <div id="test-form">
"""
    for i, item in enumerate(test_data["items"]):
        html += f"""
        <div class="item" data-item-id="{item['item_id']}">
            <div class="item-header">
                <h2>Item {i+1}: {item['item_id']}</h2>
            </div>
            <div class="reference-text">{item['reference_text']}</div>
"""
        for cond in item["conditions"]:
            html += f"""
            <div class="condition" data-type="{cond['type']}">
                <label>{cond['label']}</label>
                <audio controls preload="metadata">
                    <source src="{cond['path']}" type="audio/wav">
                </audio>
                <input type="range" class="slider" min="{test_data['rating_scale']['min']}" max="{test_data['rating_scale']['max']}" value="50" data-condition="{cond['label']}">
                <span class="slider-value">50</span>
            </div>
"""
        html += "</div>"

    html += f"""
    </div>
    <div class="progress">
        <button onclick="submitResults()">Submit All Ratings</button>
        <div id="progress-text">Progress: 0/{len(test_data['items'])} items completed</div>
    </div>

    <script>
        // Update slider value display
        document.querySelectorAll('.slider').forEach(slider => {{
            slider.addEventListener('input', (e) => {{
                e.target.nextElementSibling.textContent = e.target.value;
            }});
        }});

        function submitResults() {{
            const results = [];
            document.querySelectorAll('.item').forEach(item => {{
                const itemId = item.dataset.itemId;
                const ratings = {{}};
                item.querySelectorAll('.condition').forEach(cond => {{
                    const label = cond.querySelector('label').textContent;
                    const value = cond.querySelector('.slider').value;
                    ratings[label] = parseInt(value);
                }});
                results.push({{item_id: itemId, ratings}});
            }});

            // Save to localStorage
            localStorage.setItem('mushra_results', JSON.stringify(results));
            alert('Results saved! You can now copy them from localStorage.');
            console.log(results);
        }}

        // Track progress
        document.querySelectorAll('.slider').forEach(slider => {{
            slider.addEventListener('change', () => {{
                const totalSliders = document.querySelectorAll('.slider').length;
                const completed = document.querySelectorAll('.slider[value!="50"]').length;
                document.getElementById('progress-text').textContent =
                    `Progress: ${{completed}}/${{totalSliders}} ratings completed`;
            }});
        }});
    </script>
</body>
</html>"""
    output_path.write_text(html, encoding="utf-8")


def generate_abx_html(test_data: dict, output_path: Path) -> None:
    """Generate HTML page for ABX test."""
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{test_data['test_name']} - ABX Listening Test</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }}
        .trial {{ border: 1px solid #ddd; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
        .audio-row {{ display: flex; gap: 15px; margin: 15px 0; flex-wrap: wrap; }}
        .audio-box {{ flex: 1; min-width: 200px; padding: 15px; background: #f9f9f9; border-radius: 6px; text-align: center; }}
        .audio-box label {{ font-weight: bold; display: block; margin-bottom: 10px; }}
        .choice {{ display: flex; gap: 20px; justify-content: center; margin-top: 20px; }}
        .choice button {{ padding: 15px 30px; font-size: 18px; border-radius: 8px; }}
        .choice .btn-a {{ background: #28a745; }}
        .choice .btn-b {{ background: #dc3545; }}
        .reference-text {{ font-style: italic; color: #666; padding: 10px; background: #f0f0f0; border-radius: 4px; }}
    </style>
</head>
<body>
    <h1>{test_data['test_name']}</h1>
    <p>{test_data['instructions']}</p>

    <div id="test-form">
"""
    for i, item in enumerate(test_data["items"]):
        html += f"""
        <div class="trial" data-trial-id="{item['trial_id']}">
            <h3>Trial {i+1}: {item['item_id']} - {item['system']}</h3>
            <div class="reference-text">{item['reference_text']}</div>

            <div class="audio-row">
                <div class="audio-box">
                    <label>A (Reference)</label>
                    <audio controls preload="metadata">
                        <source src="{item['A_path']}" type="audio/wav">
                    </audio>
                </div>
                <div class="audio-box">
                    <label>B (System)</label>
                    <audio controls preload="metadata">
                        <source src="{item['B_path']}" type="audio/wav">
                    </audio>
                </div>
                <div class="audio-box">
                    <label>X (Unknown)</label>
                    <audio controls preload="metadata">
                        <source src="{item['X_path']}" type="audio/wav">
                    </audio>
                </div>
            </div>

            <div class="choice">
                <button class="btn-a" onclick="recordChoice('{item['trial_id']}', 'A')">X is A</button>
                <button class="btn-b" onclick="recordChoice('{item['trial_id']}', 'B')">X is B</button>
            </div>
        </div>
"""

    html += f"""
    </div>
    <script>
        function recordChoice(trialId, choice) {{
            const results = JSON.parse(localStorage.getItem('abx_results') || '{{}}');
            results[trialId] = choice;
            localStorage.setItem('abx_results', JSON.stringify(results));
            document.querySelector(`[data-trial-id="${{trialId}}"]`).style.opacity = '0.5';
        }}
    </script>
</body>
</html>"""
    output_path.write_text(html, encoding="utf-8")


def generate_preference_html(test_data: dict, output_path: Path) -> None:
    """Generate HTML page for preference test."""
    scale = test_data["rating_scale"]
    labels = scale["labels"]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{test_data['test_name']} - Preference Test</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 900px; margin: 0 auto; padding: 20px; }}
        .comparison {{ border: 1px solid #ddd; border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
        .audio-row {{ display: flex; gap: 15px; margin: 15px 0; flex-wrap: wrap; }}
        .audio-box {{ flex: 1; min-width: 250px; padding: 15px; background: #f9f9f9; border-radius: 6px; text-align: center; }}
        .audio-box label {{ font-weight: bold; display: block; margin-bottom: 10px; }}
        .scale {{ display: flex; justify-content: center; gap: 10px; margin: 20px 0; flex-wrap: wrap; }}
        .scale button {{ padding: 12px 16px; border: 2px solid #ddd; background: white; border-radius: 6px; cursor: pointer; transition: all 0.2s; min-width: 80px; }}
        .scale button:hover {{ border-color: #007bff; background: #e7f1ff; }}
        .scale button.selected {{ background: #007bff; color: white; border-color: #007bff; }}
        .scale-labels {{ display: flex; justify-content: space-between; margin-top: 5px; font-size: 12px; color: #666; }}
        .reference-text {{ font-style: italic; color: #666; padding: 10px; background: #f0f0f0; border-radius: 4px; }}
    </style>
</head>
<body>
    <h1>{test_data['test_name']}</h1>
    <p>{test_data['instructions']}</p>
    <p><strong>Scale:</strong> {' | '.join(f'{k}: {v}' for k, v in labels.items())}</p>

    <div id="test-form">
"""
    for i, item in enumerate(test_data["items"]):
        html += f"""
        <div class="comparison" data-comp-id="{item['comparison_id']}">
            <h3>Comparison {i+1}: {item['item_id']} - {item['system']}</h3>
            <div class="reference-text">{item['reference_text']}</div>

            <div class="audio-row">
                <div class="audio-box">
                    <label>{item['A_label']}</label>
                    <audio controls preload="metadata">
                        <source src="{item['A_path']}" type="audio/wav">
                    </audio>
                </div>
                <div class="audio-box">
                    <label>{item['B_label']}</label>
                    <audio controls preload="metadata">
                        <source src="{item['B_path']}" type="audio/wav">
                    </audio>
                </div>
            </div>

            <div class="scale" data-comp="{item['comparison_id']}">
"""

        for val in range(scale["min"], scale["max"] + 1):
            label = labels.get(val, str(val))
            html += f'<button onclick="recordPreference(\'{item["comparison_id"]}\', {val})" title="{label}">{val}</button>'

        html += f"""
            </div>
            <div class="scale-labels">
"""

        for val in range(scale["min"], scale["max"] + 1):
            label = labels.get(val, str(val))
            html += f'<span>{label}</span>'

        html += """
            </div>
        </div>
"""

    html += f"""
    </div>
    <script>
        function recordPreference(compId, value) {{
            const results = JSON.parse(localStorage.getItem('preference_results') || '{{}}');
            results[compId] = value;
            localStorage.setItem('preference_results', JSON.stringify(results));

            // Update UI
            document.querySelectorAll(`[data-comp="${{compId}}"] button`).forEach(btn => {{
                btn.classList.remove('selected');
                if (parseInt(btn.textContent) === value) {{
                    btn.classList.add('selected');
                }}
            }});
        }}
    </script>
</body>
</html>"""
    output_path.write_text(html, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Generate listening tests for TTS evaluation")
    parser.add_argument(
        "--type",
        choices=["mushra", "abx", "preference"],
        required=True,
        help="Test type",
    )
    parser.add_argument(
        "--reference-dir",
        type=Path,
        required=True,
        help="Directory with reference audio",
    )
    parser.add_argument(
        "--system-dirs",
        type=str,
        required=True,
        help="JSON string: {'system_name': 'path/to/dir', ...}",
    )
    parser.add_argument(
        "--texts-file",
        type=Path,
        required=True,
        help="CSV or JSON with reference texts (item_id, text)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("eval/listening_tests"),
        help="Output directory",
    )
    parser.add_argument(
        "--test-name",
        default="listening_test",
        help="Test name",
    )

    args = parser.parse_args()

    # Parse system dirs
    import json
    system_dirs = {k: Path(v) for k, v in json.loads(args.system_dirs).items()}

    # Load reference texts
    if args.texts_file.suffix == ".csv":
        reference_texts = {}
        with open(args.texts_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                reference_texts[row["item_id"]] = row["text"]
    else:
        with open(args.texts_file, "r", encoding="utf-8") as f:
            reference_texts = json.load(f)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    if args.type == "mushra":
        create_mushra_test(
            args.reference_dir,
            system_dirs,
            reference_texts,
            args.output_dir,
            args.test_name,
        )
    elif args.type == "abx":
        create_abx_test(
            args.reference_dir,
            system_dirs,
            reference_texts,
            args.output_dir,
            args.test_name,
        )
    elif args.type == "preference":
        create_preference_test(
            args.reference_dir,
            system_dirs,
            reference_texts,
            args.output_dir,
            args.test_name,
        )


if __name__ == "__main__":
    main()