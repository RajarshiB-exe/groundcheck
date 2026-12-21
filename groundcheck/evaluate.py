"""Evaluate predictions against a JSON fixture with expected labels."""

import argparse
import json
from pathlib import Path

from .models import Verdict
from .verify import verify

LABELS = [v.value for v in Verdict]


def evaluate(data: dict) -> dict:
    matrix = {actual: {pred: 0 for pred in LABELS} for actual in LABELS}
    false_positives, false_negatives = [], []
    total = correct = 0
    for case in data["cases"]:
        case_report = verify(case["reference"], case["answer"])
        predicted = [c.verdict.value for c in case_report.claims]
        expected = case["expected"]
        if len(predicted) != len(expected):
            raise ValueError(f"{case.get('name', 'case')}: expected {len(expected)} claims, got {len(predicted)}")
        for i, (truth, pred) in enumerate(zip(expected, predicted)):
            if truth not in LABELS: raise ValueError(f"Invalid expected verdict: {truth}")
            matrix[truth][pred] += 1
            total += 1; correct += truth == pred
            if pred != truth:
                row = {"case": case.get("name", "unnamed"), "claim_index": i, "claim": case_report.claims[i].claim, "expected": truth, "predicted": pred}
                if pred == Verdict.SUPPORTED.value: false_positives.append(row)
                if truth == Verdict.SUPPORTED.value: false_negatives.append(row)
    metrics = {}
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[actual][label] for actual in LABELS if actual != label)
        fn = sum(matrix[label][pred] for pred in LABELS if pred != label)
        metrics[label] = {"precision": tp / (tp + fp) if tp + fp else 0.0, "recall": tp / (tp + fn) if tp + fn else 0.0}
    return {"accuracy": correct / total if total else 0.0, "total": total, "per_verdict": metrics,
            "confusion_matrix": matrix, "false_positives": false_positives, "false_negatives": false_negatives}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate GroundCheck against labeled JSON cases.")
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args(argv)
    try: data = json.loads(args.fixture.read_text(encoding="utf-8")); result = evaluate(data)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc: parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
