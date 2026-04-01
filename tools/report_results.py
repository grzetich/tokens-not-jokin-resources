"""
Results Summary Generator
==========================

Reads test result JSON files produced by the format comparison harnesses
and prints summary tables showing pass rates by format, model, and
format x model.

Usage:
    # Summarize a single results file
    python report_results.py results/bookclub_format_test_anthropic_20260315.json

    # Summarize all results in a directory
    python report_results.py results/

    # Output as JSON
    python report_results.py results/ --json
"""

import json
import sys
import argparse
from pathlib import Path
from collections import defaultdict


def load_results(paths):
    """Load test result records from one or more files or directories.

    Expects JSON files containing either:
    - An array of result objects at the top level, or
    - An object with an 'all_results' key containing the array.

    Each result object should have: model, format, task_id (or task),
    run, verification_passed (or passed), and optionally generated_code.
    """
    records = []
    files_loaded = 0

    for p in paths:
        path = Path(p)
        targets = []
        if path.is_dir():
            targets = sorted(path.glob("*.json"))
        elif path.is_file():
            targets = [path]
        else:
            print(f"Warning: skipping {path} (not found)", file=sys.stderr)
            continue

        for filepath in targets:
            try:
                with open(filepath) as f:
                    data = json.load(f)
            except (json.JSONDecodeError, OSError) as e:
                print(f"Warning: skipping {filepath}: {e}", file=sys.stderr)
                continue

            # Extract the results array
            if isinstance(data, list):
                raw = data
            elif isinstance(data, dict) and "all_results" in data:
                raw = data["all_results"]
            else:
                print(f"Warning: skipping {filepath}: unrecognized structure", file=sys.stderr)
                continue

            for rec in raw:
                records.append(normalize_record(rec, filepath.name))
            files_loaded += 1

    return records, files_loaded


def normalize_record(rec, source_file=""):
    """Normalize a result record to a consistent shape."""
    return {
        "model": rec.get("model", "unknown"),
        "format": rec.get("format", "unknown"),
        "task": rec.get("task_id", rec.get("task", "unknown")),
        "run": rec.get("run", 0),
        "passed": rec.get("verification_passed", rec.get("passed", False)),
        "code": rec.get("generated_code", rec.get("code", "")),
        "source": source_file,
    }


def compute_pass_rate(records):
    """Compute pass rate from a list of records."""
    if not records:
        return 0.0
    passed = sum(1 for r in records if r["passed"])
    return passed / len(records)


def group_by(records, key):
    """Group records by a single key."""
    groups = defaultdict(list)
    for rec in records:
        groups[rec[key]].append(rec)
    return dict(groups)


def group_by_pair(records, key1, key2):
    """Group records by a pair of keys."""
    groups = defaultdict(list)
    for rec in records:
        groups[(rec[key1], rec[key2])].append(rec)
    return dict(groups)


def build_summary(records):
    """Build summary dicts for all three views."""
    by_format = {}
    for fmt, recs in group_by(records, "format").items():
        by_format[fmt] = {
            "pass_rate": compute_pass_rate(recs),
            "total": len(recs),
            "passed": sum(1 for r in recs if r["passed"]),
        }

    by_model = {}
    for model, recs in group_by(records, "model").items():
        by_model[model] = {
            "pass_rate": compute_pass_rate(recs),
            "total": len(recs),
            "passed": sum(1 for r in recs if r["passed"]),
        }

    by_format_model = {}
    for (fmt, model), recs in group_by_pair(records, "format", "model").items():
        by_format_model[f"{fmt} x {model}"] = {
            "format": fmt,
            "model": model,
            "pass_rate": compute_pass_rate(recs),
            "total": len(recs),
            "passed": sum(1 for r in recs if r["passed"]),
        }

    return {
        "by_format": by_format,
        "by_model": by_model,
        "by_format_model": by_format_model,
        "overall": {
            "pass_rate": compute_pass_rate(records),
            "total": len(records),
            "passed": sum(1 for r in records if r["passed"]),
        },
    }


def print_table(title, data, key_label="Name"):
    """Print a summary table to stdout."""
    if not data:
        return

    key_width = max(len(str(k)) for k in data.keys())
    key_width = max(key_width, len(key_label))

    print(f"\n{title}")
    print("=" * (key_width + 35))
    print(f"{key_label:<{key_width}}  {'Passed':>8}  {'Total':>8}  {'Pass Rate':>10}")
    print("-" * (key_width + 35))

    for name in sorted(data.keys()):
        stats = data[name]
        rate_pct = stats["pass_rate"] * 100
        print(
            f"{name:<{key_width}}  {stats['passed']:>8}  "
            f"{stats['total']:>8}  {rate_pct:>9.1f}%"
        )

    print("-" * (key_width + 35))


def print_tables(summary):
    """Print all summary tables."""
    overall = summary["overall"]
    print(
        f"\nOverall: {overall['passed']}/{overall['total']} passed "
        f"({overall['pass_rate']*100:.1f}%)"
    )

    print_table("Pass Rate by Format", summary["by_format"], key_label="Format")
    print_table("Pass Rate by Model", summary["by_model"], key_label="Model")
    print_table(
        "Pass Rate by Format x Model",
        summary["by_format_model"],
        key_label="Format x Model",
    )


def main():
    parser = argparse.ArgumentParser(
        description="Generate summary tables from test result JSON files.",
        epilog="Example: python report_results.py results/",
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Result JSON files or directories containing them",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="output_json",
        help="Output summary as JSON instead of tables",
    )

    args = parser.parse_args()

    records, files_loaded = load_results(args.paths)

    if not records:
        print("No result records found.", file=sys.stderr)
        sys.exit(1)

    print(f"Loaded {len(records)} records from {files_loaded} file(s).")

    summary = build_summary(records)

    if args.output_json:
        print(json.dumps(summary, indent=2))
    else:
        print_tables(summary)


if __name__ == "__main__":
    main()
