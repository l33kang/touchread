#!/usr/bin/env python3
"""
Summarize Listening Test Ratings.

Analyzes results from MUSHRA, ABX, and Preference listening tests.
Computes statistics, significance tests, and generates reports.
"""
import argparse
import csv
import json
import logging
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from scipy import stats

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)


@dataclass
class MUSHRAResults:
    """Results from MUSHRA test."""
    item_id: str
    condition: str
    ratings: List[float]
    mean: float
    std: float
    median: float
    ci_95: tuple


@dataclass
class ABXResults:
    """Results from ABX test."""
    trial_id: str
    item_id: str
    system: str
    correct: int
    total: int
    accuracy: float
    p_value: float


@dataclass
class PreferenceResults:
    """Results from Preference test."""
    comparison_id: str
    item_id: str
    system: str
    ratings: List[int]
    mean: float
    distribution: Dict[int, int]
    preference_direction: str  # "A", "B", or "neutral"


def load_mushra_results(results_file: Path) -> List[MUSHRAResults]:
    """Load MUSHRA results from JSON."""
    with open(results_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Aggregate ratings per item per condition
    ratings_by_item_condition = defaultdict(lambda: defaultdict(list))

    for listener_id, listener_results in data.items():
        for item_result in listener_results:
            item_id = item_result["item_id"]
            for condition, rating in item_result["ratings"].items():
                ratings_by_item_condition[item_id][condition].append(rating)

    results = []
    for item_id, conditions in ratings_by_item_condition.items():
        for condition, ratings in conditions.items():
            if ratings:
                arr = np.array(ratings)
                mean = float(np.mean(arr))
                std = float(np.std(arr, ddof=1))
                median = float(np.median(arr))
                # 95% CI
                se = std / np.sqrt(len(ratings))
                ci_95 = (mean - 1.96 * se, mean + 1.96 * se)

                results.append(MUSHRAResults(
                    item_id=item_id,
                    condition=condition,
                    ratings=ratings,
                    mean=mean,
                    std=std,
                    median=median,
                    ci_95=ci_95,
                ))

    return results


def load_abx_results(results_file: Path, test_file: Path) -> List[ABXResults]:
    """Load ABX results and compare with ground truth."""
    with open(results_file, "r", encoding="utf-8") as f:
        listener_data = json.load(f)

    with open(test_file, "r", encoding="utf-8") as f:
        test_data = json.load(f)

    # Build ground truth map
    ground_truth = {}
    for item in test_data["items"]:
        ground_truth[item["trial_id"]] = item["correct_answer"]

    # Aggregate
    trials = defaultdict(lambda: {"correct": 0, "total": 0})

    for listener_id, listener_results in listener_data.items():
        for trial_id, choice in listener_results.items():
            if trial_id in ground_truth:
                trials[trial_id]["total"] += 1
                if choice == ground_truth[trial_id]:
                    trials[trial_id]["correct"] += 1

    results = []
    for trial_id, counts in trials.items():
        if counts["total"] == 0:
            continue

        # Find item info
        item_info = next((i for i in test_data["items"] if i["trial_id"] == trial_id), {})
        item_id = item_info.get("item_id", "")
        system = item_info.get("system", "")

        accuracy = counts["correct"] / counts["total"]

        # Binomial test (chance = 0.5)
        p_value = stats.binom_test(counts["correct"], counts["total"], 0.5, alternative="greater")

        results.append(ABXResults(
            trial_id=trial_id,
            item_id=item_id,
            system=system,
            correct=counts["correct"],
            total=counts["total"],
            accuracy=accuracy,
            p_value=p_value,
        ))

    return results


def load_preference_results(results_file: Path, test_file: Path) -> List[PreferenceResults]:
    """Load Preference test results."""
    with open(results_file, "r", encoding="utf-8") as f:
        listener_data = json.load(f)

    with open(test_file, "r", encoding="utf-8") as f:
        test_data = json.load(f)

    # Build comparison info
    comp_info = {}
    for item in test_data["items"]:
        comp_info[item["comparison_id"]] = item

    # Aggregate
    comparisons = defaultdict(list)

    for listener_id, listener_results in listener_data.items():
        for comp_id, rating in listener_results.items():
            comparisons[comp_id].append(rating)

    results = []
    for comp_id, ratings in comparisons.items():
        if not ratings:
            continue

        arr = np.array(ratings)
        mean = float(np.mean(arr))

        # Distribution
        dist = {}
        for v in range(-3, 4):
            dist[v] = int(np.sum(arr == v))

        # Determine preference direction
        if mean > 0.5:
            direction = "B"
        elif mean < -0.5:
            direction = "A"
        else:
            direction = "neutral"

        item = comp_info.get(comp_id, {})
        item_id = item.get("item_id", "")
        system = item.get("system", "")

        results.append(PreferenceResults(
            comparison_id=comp_id,
            item_id=item_id,
            system=system,
            ratings=ratings,
            mean=mean,
            distribution=dist,
            preference_direction=direction,
        ))

    return results


def summarize_mushra(results: List[MUSHRAResults]) -> dict:
    """Summarize MUSHRA results."""
    # Group by condition
    by_condition = defaultdict(list)
    for r in results:
        by_condition[r.condition].append(r.mean)

    summary = {}
    for condition, means in by_condition.items():
        arr = np.array(means)
        summary[condition] = {
            "mean": float(np.mean(arr)),
            "std": float(np.std(arr, ddof=1)),
            "median": float(np.median(arr)),
            "min": float(np.min(arr)),
            "max": float(np.max(arr)),
            "n_items": len(arr),
        }

    # Statistical comparison (reference vs each system)
    ref_means = by_condition.get("Reference", [])
    hidden_means = by_condition.get("Hidden Reference", [])

    stats_results = {}
    if ref_means and hidden_means:
        # Reference vs Hidden Reference (should not be significantly different)
        t_stat, p_val = stats.ttest_rel(ref_means, hidden_means)
        stats_results["reference_vs_hidden"] = {
            "t_statistic": float(t_stat),
            "p_value": float(p_val),
            "significant": p_val < 0.05,
        }

    for condition, means in by_condition.items():
        if condition in ["Reference", "Hidden Reference", "Anchor"]:
            continue
        if ref_means:
            t_stat, p_val = stats.ttest_rel(ref_means, means)
            stats_results[f"reference_vs_{condition}"] = {
                "t_statistic": float(t_stat),
                "p_value": float(p_val),
                "significant": p_val < 0.05,
            }

    return {
        "by_condition": summary,
        "statistical_tests": stats_results,
    }


def summarize_abx(results: List[ABXResults]) -> dict:
    """Summarize ABX results."""
    if not results:
        return {}

    # Overall
    total_correct = sum(r.correct for r in results)
    total_trials = sum(r.total for r in results)
    overall_accuracy = total_correct / total_trials if total_trials > 0 else 0

    # Per system
    by_system = defaultdict(lambda: {"correct": 0, "total": 0})
    for r in results:
        by_system[r.system]["correct"] += r.correct
        by_system[r.system]["total"] += r.total

    system_summary = {}
    for system, counts in by_system.items():
        acc = counts["correct"] / counts["total"] if counts["total"] > 0 else 0
        p_val = stats.binom_test(counts["correct"], counts["total"], 0.5, alternative="greater")
        system_summary[system] = {
            "correct": counts["correct"],
            "total": counts["total"],
            "accuracy": float(acc),
            "p_value": float(p_val),
            "significant": p_val < 0.05,
        }

    # Per item
    by_item = defaultdict(lambda: {"correct": 0, "total": 0})
    for r in results:
        by_item[r.item_id]["correct"] += r.correct
        by_item[r.item_id]["total"] += r.total

    item_summary = {}
    for item_id, counts in by_item.items():
        acc = counts["correct"] / counts["total"] if counts["total"] > 0 else 0
        item_summary[item_id] = {
            "correct": counts["correct"],
            "total": counts["total"],
            "accuracy": float(acc),
        }

    return {
        "overall_accuracy": float(overall_accuracy),
        "total_trials": total_trials,
        "total_correct": total_correct,
        "by_system": system_summary,
        "by_item": item_summary,
    }


def summarize_preference(results: List[PreferenceResults]) -> dict:
    """Summarize Preference test results."""
    if not results:
        return {}

    # Overall mean
    all_means = [r.mean for r in results]
    overall_mean = float(np.mean(all_means))

    # Per system
    by_system = defaultdict(list)
    for r in results:
        by_system[r.system].append(r.mean)

    system_summary = {}
    for system, means in by_system.items():
        arr = np.array(means)
        # Sign test vs 0
        n_pos = np.sum(arr > 0.5)
        n_neg = np.sum(arr < -0.5)
        n_total = n_pos + n_neg
        if n_total > 0:
            p_val = stats.binom_test(max(n_pos, n_neg), n_total, 0.5, alternative="greater")
        else:
            p_val = 1.0

        system_summary[system] = {
            "mean": float(np.mean(arr)),
            "std": float(np.std(arr, ddof=1)),
            "median": float(np.median(arr)),
            "n_comparisons": len(arr),
            "prefer_A": int(n_neg),
            "prefer_B": int(n_pos),
            "neutral": len(arr) - n_pos - n_neg,
            "p_value": float(p_val),
            "significant": p_val < 0.05,
        }

    # Distribution of ratings
    all_ratings = []
    for r in results:
        all_ratings.extend(r.ratings)

    rating_dist = {}
    for v in range(-3, 4):
        rating_dist[v] = all_ratings.count(v)

    return {
        "overall_mean": overall_mean,
        "by_system": system_summary,
        "rating_distribution": rating_dist,
        "total_comparisons": len(results),
        "total_ratings": len(all_ratings),
    }


def generate_report(
    mushra_results: Optional[List[MUSHRAResults]] = None,
    abx_results: Optional[List[ABXResults]] = None,
    preference_results: Optional[List[PreferenceResults]] = None,
    output_file: Optional[Path] = None,
) -> str:
    """Generate comprehensive report."""
    lines = []
    lines.append("=" * 60)
    lines.append("LISTENING TEST RESULTS SUMMARY")
    lines.append("=" * 60)

    if mushra_results:
        lines.append("\n## MUSHRA Test")
        lines.append("-" * 40)
        summary = summarize_mushra(mushra_results)

        lines.append("\n### By Condition")
        for cond, stats in summary["by_condition"].items():
            lines.append(
                f"  {cond:20s}: Mean={stats['mean']:6.2f}, "
                f"Std={stats['std']:5.2f}, Median={stats['median']:5.2f}, "
                f"Range=[{stats['min']:5.2f}, {stats['max']:5.2f}], n={stats['n_items']}"
            )

        lines.append("\n### Statistical Tests (vs Reference)")
        for test_name, test_result in summary["statistical_tests"].items():
            sig = "***" if test_result["significant"] else "ns"
            lines.append(
                f"  {test_name:30s}: t={test_result['t_statistic']:6.3f}, "
                f"p={test_result['p_value']:.4f} {sig}"
            )

    if abx_results:
        lines.append("\n## ABX Test")
        lines.append("-" * 40)
        summary = summarize_abx(abx_results)

        lines.append(f"\n  Overall Accuracy: {summary['overall_accuracy']:.2%} "
                     f"({summary['total_correct']}/{summary['total_trials']})")

        lines.append("\n  By System:")
        for system, stats in summary["by_system"].items():
            sig = "***" if stats["significant"] else "ns"
            lines.append(
                f"  {system:20s}: Accuracy={stats['accuracy']:.2%} "
                f"({stats['correct']}/{stats['total']}), p={stats['p_value']:.4f} {sig}"
            )

    if preference_results:
        lines.append("\n## Preference Test")
        lines.append("-" * 40)
        summary = summarize_preference(preference_results)

        lines.append(f"\n  Overall Mean: {summary['overall_mean']:.3f}")
        lines.append(f"  Total Comparisons: {summary['total_comparisons']}")
        lines.append(f"  Total Ratings: {summary['total_ratings']}")

        lines.append("\n  Rating Distribution:")
        for val, count in sorted(summary["rating_distribution"].items()):
            pct = count / summary["total_ratings"] * 100 if summary["total_ratings"] > 0 else 0
            lines.append(f"    {val:2d}: {count:4d} ({pct:5.1f}%)")

        lines.append("\n  By System:")
        for system, stats in summary["by_system"].items():
            sig = "***" if stats["significant"] else "ns"
            lines.append(
                f"  {system:20s}: Mean={stats['mean']:6.3f}, "
                f"A={stats['prefer_A']:2d}, Neutral={stats['neutral']:2d}, "
                f"B={stats['prefer_B']:2d}, p={stats['p_value']:.4f} {sig}"
            )

    lines.append("\n" + "=" * 60)

    report = "\n".join(lines)

    if output_file:
        output_file.write_text(report, encoding="utf-8")
        log.info(f"Report saved to {output_file}")

    return report


def main():
    parser = argparse.ArgumentParser(description="Summarize listening test ratings")
    parser.add_argument(
        "--mushra-results",
        type=Path,
        help="MUSHRA results JSON file",
    )
    parser.add_argument(
        "--mushra-test",
        type=Path,
        help="MUSHRA test definition JSON",
    )
    parser.add_argument(
        "--abx-results",
        type=Path,
        help="ABX results JSON file",
    )
    parser.add_argument(
        "--abx-test",
        type=Path,
        help="ABX test definition JSON",
    )
    parser.add_argument(
        "--preference-results",
        type=Path,
        help="Preference results JSON file",
    )
    parser.add_argument(
        "--preference-test",
        type=Path,
        help="Preference test definition JSON",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Output report file",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        help="Output JSON summary",
    )

    args = parser.parse_args()

    mushra_results = None
    abx_results = None
    preference_results = None

    if args.mushra_results and args.mushra_test:
        mushra_results = load_mushra_results(args.mushra_results)

    if args.abx_results and args.abx_test:
        abx_results = load_abx_results(args.abx_results, args.abx_test)

    if args.preference_results and args.preference_test:
        preference_results = load_preference_results(args.preference_results, args.preference_test)

    if not any([mushra_results, abx_results, preference_results]):
        log.error("No valid results loaded. Provide both results and test files.")
        sys.exit(1)

    # Generate report
    report = generate_report(
        mushra_results=mushra_results,
        abx_results=abx_results,
        preference_results=preference_results,
        output_file=args.output,
    )

    print(report)

    # Save JSON summary
    if args.output_json:
        json_summary = {}
        if mushra_results:
            json_summary["mushra"] = summarize_mushra(mushra_results)
        if abx_results:
            json_summary["abx"] = summarize_abx(abx_results)
        if preference_results:
            json_summary["preference"] = summarize_preference(preference_results)

        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump(json_summary, f, indent=2)
        log.info(f"JSON summary saved to {args.output_json}")


if __name__ == "__main__":
    main()