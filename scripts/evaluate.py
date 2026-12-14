"""CLI for retrieval evaluation. Usage: python scripts/evaluate.py cases.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from datapilot.evaluation.runner import run_evaluation


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/evaluate.py <cases.json>")
        sys.exit(1)
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    cases = data if isinstance(data, list) else data.get("cases", [])
    report = run_evaluation(cases)
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))


if __name__ == "__main__":
    main()