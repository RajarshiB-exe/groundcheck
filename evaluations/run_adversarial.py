"""Score the pre-labeled independent adversarial dataset without tuning rules."""

import json
from collections import Counter
from pathlib import Path

from groundcheck.models import Verdict
from groundcheck.verify import verify

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(__file__).with_name("adversarial_v1.json")
OUTPUT = Path(__file__).with_name("adversarial_v1_report.json")
LABELS = [v.value for v in Verdict]


def evidence_pairs(claim_result):
    return Counter((e.text, e.kind.value) for e in claim_result.evidence)


def evaluate(data):
    matrix = {actual: {pred: 0 for pred in LABELS} for actual in LABELS}
    category_counts = {}
    false_positives, false_negatives, errors, evidence_errors = [], [], [], []
    aligned_total = aligned_correct = evidence_correct = evidence_claims = 0
    case_total = case_correct = structure_correct = 0
    structure_errors = []

    for case in data["cases"]:
        report = verify(case["reference"], case["answer"])
        predicted = [claim.verdict.value for claim in report.claims]
        expected = case["expected"]
        structure_ok = len(predicted) == case.get("expected_claim_count", len(expected)) == len(expected)
        case_total += 1
        structure_correct += structure_ok
        group = category_counts.setdefault(case["category"], {"correct": 0, "cases": 0, "case_structure_correct": 0})
        group["cases"] += 1
        group["case_structure_correct"] += structure_ok

        if len(predicted) != len(expected):
            structure_errors.append({"id": case["id"], "category": case["category"], "expected_count": len(expected), "predicted_count": len(predicted), "predicted_claims": [c.claim for c in report.claims]})
            continue

        case_ok = True
        for index, (claim_result, truth, prediction) in enumerate(zip(report.claims, expected, predicted)):
            matrix[truth][prediction] += 1
            aligned_total += 1
            correct_here = truth == prediction
            aligned_correct += correct_here
            case_ok = case_ok and correct_here

            expected_items = Counter((item["text"], item["kind"]) for item in case["expected_evidence"][index])
            observed_items = evidence_pairs(claim_result)
            evidence_claims += 1
            exact_evidence = expected_items == observed_items
            evidence_correct += exact_evidence
            if not exact_evidence:
                evidence_errors.append({"id": case["id"], "claim": claim_result.claim,
                    "expected_evidence": [{"text": text, "kind": kind, "count": n} for (text, kind), n in expected_items.items()],
                    "observed_evidence": [{"text": text, "kind": kind, "count": n} for (text, kind), n in observed_items.items()]})
            if not correct_here:
                row = {"id": case["id"], "category": case["category"], "claim": claim_result.claim,
                       "expected": truth, "predicted": prediction, "reason": case["rationale"][index],
                       "expected_evidence": list(expected_items.elements()),
                       "observed_evidence": list(observed_items.elements())}
                errors.append(row)
                if prediction == Verdict.SUPPORTED.value:
                    false_positives.append(row)
                if truth == Verdict.SUPPORTED.value:
                    false_negatives.append(row)
        case_correct += case_ok
        group["correct"] += case_ok

    per_verdict = {}
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[actual][label] for actual in LABELS if actual != label)
        fn = sum(matrix[label][pred] for pred in LABELS if pred != label)
        per_verdict[label] = {"precision": tp / (tp + fp) if tp + fp else 0.0,
                              "recall": tp / (tp + fn) if tp + fn else 0.0}
    category_report = {}
    for category, values in category_counts.items():
        category_report[category] = {
            "accuracy": values["correct"] / values["cases"],
            "correct_cases": values["correct"], "cases": values["cases"],
            "case_structure_accuracy": values["case_structure_correct"] / values["cases"],
        }
    return {
        "dataset": data["title"], "cases": case_total, "aligned_claims_scored": aligned_total,
        "accuracy": case_correct / case_total if case_total else 0.0,
        "aligned_claim_verdict_accuracy": aligned_correct / aligned_total if aligned_total else 0.0,
        "claim_structure_accuracy": structure_correct / case_total if case_total else 0.0,
        "per_verdict": per_verdict, "confusion_matrix": matrix,
        "category_wise_accuracy": category_report,
        "evidence_exact_match_accuracy": evidence_correct / evidence_claims if evidence_claims else 0.0,
        "evidence_claims_compared": evidence_claims,
        "false_positives_supported_class": false_positives,
        "false_negatives_supported_class": false_negatives,
        "incorrect_classifications": errors,
        "claim_count_mismatches": structure_errors,
        "evidence_mismatches": evidence_errors,
    }


def main():
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    result = evaluate(data)
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
