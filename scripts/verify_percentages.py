"""Verification script: Asserts that every percentage in README.md and docs/REPORT.md exists in an evaluation run file."""

import glob
import json
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent

def load_run_file_numbers() -> dict[float, list[str]]:
    """Extract all numeric values and percentages from evals/runs/*.json."""
    run_files = glob.glob(str(REPO_ROOT / "evals" / "runs" / "*.json"))
    number_sources: dict[float, list[str]] = {}

    for rf in run_files:
        rel_path = Path(rf).name
        with open(rf, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except Exception as e:
                print(f"Error parsing {rf}: {e}")
                continue

        def traverse(obj):
            if isinstance(obj, dict):
                for v in obj.values():
                    traverse(v)
            elif isinstance(obj, list):
                for v in obj:
                    traverse(v)
            elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
                val = round(float(obj), 2)
                number_sources.setdefault(val, []).append(rel_path)

        traverse(data)

    return number_sources


def check_file_percentages(file_path: Path, run_numbers: dict[float, list[str]]) -> list[dict]:
    """Extract all percentages in markdown file and check existence in run files."""
    results = []
    text = file_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    pattern = re.compile(r"(\d+(?:\.\d+)?)\s*%")

    for line_idx, line in enumerate(lines, 1):
        for match in pattern.finditer(line):
            val_str = match.group(1)
            val = round(float(val_str), 2)
            matched_sources = run_numbers.get(val, [])
            results.append({
                "file": file_path.name,
                "line": line_idx,
                "matched_text": match.group(0),
                "value": val,
                "exists": len(matched_sources) > 0,
                "sources": list(set(matched_sources)),
            })

    return results


def main():
    print("=" * 70)
    print("QueryMind Percentage Verification: README.md & docs/REPORT.md")
    print("=" * 70)

    run_numbers = load_run_file_numbers()
    print(f"Loaded {len(run_numbers)} distinct numeric metrics from evals/runs/*.json\n")

    files_to_check = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "docs" / "REPORT.md",
    ]

    all_passed = True
    total_checked = 0

    for fpath in files_to_check:
        print(f"Checking {fpath.name}...")
        findings = check_file_percentages(fpath, run_numbers)
        total_checked += len(findings)

        for finding in findings:
            status = "PASS" if finding["exists"] else "FAIL"
            if not finding["exists"]:
                all_passed = False
                print(f"  [{status}] Line {finding['line']:3d}: {finding['matched_text']} (val: {finding['value']}) -> NOT FOUND IN RUN FILES!")
            else:
                sources_str = ", ".join(finding["sources"][:2])
                if len(finding["sources"]) > 2:
                    sources_str += f", +{len(finding['sources']) - 2} more"
                print(f"  [{status}] Line {finding['line']:3d}: {finding['matched_text']} -> Found in {sources_str}")

        print()

    print("=" * 70)
    print(f"Summary: Verified {total_checked} percentage citations across files.")
    if all_passed:
        print("RESULT: ALL PERCENTAGES EXIST IN EVALUATION RUN FILES! (ACCEPTANCE PASSED)")
        sys.exit(0)
    else:
        print("RESULT: FOUND UNVERIFIED PERCENTAGES! (ACCEPTANCE FAILED)")
        sys.exit(1)


if __name__ == "__main__":
    main()
