"""
Token Budget Checker
=====================

CI-friendly tool that counts tokens in API documentation files and
enforces a per-file budget. Designed for use as a pre-commit hook or
in continuous integration pipelines.

Usage:
    # Check all files in a directory
    python token_check.py api_docs/

    # Check specific files
    python token_check.py api_docs/eventforge_yaml.yaml api_docs/eventforge_don.don

    # Set a custom budget (default: 10000 tokens)
    python token_check.py api_docs/ --budget 8000

    # Output as JSON (for CI parsing)
    python token_check.py api_docs/ --format json

    # Use as a pre-commit hook (exits 1 if any file exceeds budget)
    python token_check.py api_docs/ --budget 10000
"""

import sys
import json
import argparse
from pathlib import Path

try:
    import tiktoken
except ImportError:
    print(
        "Error: tiktoken is required. Install it with: pip install tiktoken",
        file=sys.stderr,
    )
    sys.exit(1)

ENCODING = tiktoken.get_encoding("cl100k_base")

# File extensions to scan when given a directory
DOC_EXTENSIONS = {".json", ".yaml", ".yml", ".md", ".don", ".toon", ".txt"}


def count_tokens(text):
    """Count tokens using cl100k_base encoding."""
    return len(ENCODING.encode(text))


def gather_files(paths):
    """Expand directories and return a sorted list of file paths."""
    files = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            for ext in DOC_EXTENSIONS:
                files.extend(sorted(path.glob(f"*{ext}")))
        elif path.is_file():
            files.append(path)
        else:
            print(f"Warning: skipping {path} (not found)", file=sys.stderr)
    return files


def check_files(files, budget):
    """Analyze each file and return a list of result dicts.

    Each dict contains: filename, characters, tokens, over_budget.
    """
    results = []
    for filepath in files:
        text = filepath.read_text(encoding="utf-8")
        chars = len(text)
        tokens = count_tokens(text)
        results.append(
            {
                "filename": filepath.name,
                "path": str(filepath),
                "characters": chars,
                "tokens": tokens,
                "over_budget": tokens > budget,
            }
        )
    return results


def print_table(results, budget):
    """Print results as an aligned text table."""
    name_width = max(len(r["filename"]) for r in results) if results else 8
    name_width = max(name_width, 8)

    header = f"{'Filename':<{name_width}}  {'Characters':>10}  {'Tokens':>8}  {'Status'}"
    print(header)
    print("-" * len(header))

    for r in results:
        status = "OVER BUDGET" if r["over_budget"] else "ok"
        marker = " !!!" if r["over_budget"] else ""
        print(
            f"{r['filename']:<{name_width}}  {r['characters']:>10,}  "
            f"{r['tokens']:>8,}  {status}{marker}"
        )

    print("-" * len(header))
    total_tokens = sum(r["tokens"] for r in results)
    total_chars = sum(r["characters"] for r in results)
    over_count = sum(1 for r in results if r["over_budget"])
    print(
        f"{'TOTAL':<{name_width}}  {total_chars:>10,}  {total_tokens:>8,}  "
        f"budget={budget:,}"
    )
    if over_count:
        print(f"\n{over_count} file(s) exceed the {budget:,}-token budget.")
    else:
        print(f"\nAll files within {budget:,}-token budget.")


def print_json(results, budget):
    """Print results as JSON."""
    output = {
        "budget": budget,
        "encoding": "cl100k_base",
        "files": results,
        "total_tokens": sum(r["tokens"] for r in results),
        "total_characters": sum(r["characters"] for r in results),
        "files_over_budget": sum(1 for r in results if r["over_budget"]),
    }
    print(json.dumps(output, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="Check token counts for API documentation files.",
        epilog="Exits with code 1 if any file exceeds the budget (useful for CI).",
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="Files or directories to check",
    )
    parser.add_argument(
        "--budget",
        type=int,
        default=10000,
        help="Maximum tokens per file (default: 10000)",
    )
    parser.add_argument(
        "--format",
        choices=["table", "json"],
        default="table",
        dest="output_format",
        help="Output format (default: table)",
    )

    args = parser.parse_args()

    files = gather_files(args.paths)
    if not files:
        print("No documentation files found.", file=sys.stderr)
        sys.exit(1)

    results = check_files(files, args.budget)

    if args.output_format == "json":
        print_json(results, args.budget)
    else:
        print_table(results, args.budget)

    # Exit with code 1 if any file exceeds budget (CI gate)
    if any(r["over_budget"] for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
