"""Run the manually labeled final diagnostic holdout once against GroundCheck."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from groundcheck.models import Verdict
from groundcheck.verify import verify


HERE = Path(__file__).resolve().parent
DATASET = HERE / "final_holdout.json"
HASH_FILE = HERE / "final_holdout.sha256"
LABELS = [verdict.value for verdict in Verdict]


def _matrix():
    return {label: {predicted: 0 for predicted in LABELS} for label in LABELS}


def _metrics(matrix):
    result = {}
    for label in LABELS:
        true_positive = matrix[label][label]
        false_positive = sum(matrix[actual][label] for actual in LABELS if actual != label)
        false_negative = sum(matrix[label][predicted] for predicted in LABELS if predicted != label)
        result[label] = {
            "precision": true_positive / (true_positive + false_positive)
            if true_positive + false_positive else 0.0,
            "recall": true_positive / (true_positive + false_negative)
            if true_positive + false_negative else 0.0,
        }
    return result


def _expected_evidence(case):
    """Normalize single-claim and compound evidence lists to claim-indexed form."""
    raw = case.get("expected_evidence", [])
    count = case["expected_claim_count"]
    if count == 1:
        if not raw:
            return [[]]
        if all(isinstance(item, str) for item in raw):
            return [raw]
    return raw


def evaluate(data, dataset_sha256):
    case_matrix = _matrix()
    claim_matrix = _matrix()
    categories = {}
    misclassified = []
    exact_cases = case_verdict_correct = count_correct = 0
    aligned_claims = correct_claims = 0
    expected_evidence_count = retrieved_evidence_count = matching_evidence_count = 0

    for case in data["cases"]:
        report = verify(case["reference"], case["answer"])
        predicted_claims = [claim.verdict.value for claim in report.claims]
        expected_claims = case["expected_claim_verdicts"]
        predicted_overall = report.overall_verdict.value if report.overall_verdict else None
        expected_overall = case["expected_verdict"]
        count_matches = len(predicted_claims) == case["expected_claim_count"]
        overall_matches = predicted_overall == expected_overall

        case_matrix[expected_overall][predicted_overall] += 1
        case_verdict_correct += overall_matches
        count_correct += count_matches

        aligned = min(len(expected_claims), len(predicted_claims))
        claims_match = len(expected_claims) == len(predicted_claims)
        for index in range(aligned):
            expected, predicted = expected_claims[index], predicted_claims[index]
            claim_matrix[expected][predicted] += 1
            aligned_claims += 1
            correct_claims += expected == predicted
            claims_match = claims_match and expected == predicted

        expected_evidence = _expected_evidence(case)
        expected_evidence_count += sum(len(items) for items in expected_evidence)
        observed_evidence = [claim.evidence for claim in report.claims]
        retrieved_evidence_count += sum(len(items) for items in observed_evidence)
        for index in range(min(len(expected_evidence), len(observed_evidence))):
            expected_texts = Counter(expected_evidence[index])
            observed_texts = Counter(item.text for item in observed_evidence[index])
            matching_evidence_count += sum((expected_texts & observed_texts).values())

        exact = count_matches and overall_matches and claims_match
        group = categories.setdefault(case["category"], {"cases": 0, "exact_correct": 0, "verdict_correct": 0})
        group["cases"] += 1
        group["exact_correct"] += exact
        group["verdict_correct"] += overall_matches
        exact_cases += exact

        if not exact:
            misclassified.append({
                "id": case["id"],
                "category": case["category"],
                "expected_verdict": expected_overall,
                "predicted_verdict": predicted_overall,
                "expected_claim_count": case["expected_claim_count"],
                "predicted_claim_count": len(predicted_claims),
                "expected_claim_verdicts": expected_claims,
                "predicted_claim_verdicts": predicted_claims,
                "explanation": case["explanation"],
                "exact_case_match": False,
            })

    category_accuracy = {
        name: {
            "exact_case_accuracy": values["exact_correct"] / values["cases"],
            "case_verdict_accuracy": values["verdict_correct"] / values["cases"],
            "exact_correct_cases": values["exact_correct"],
            "cases": values["cases"],
        }
        for name, values in sorted(categories.items())
    }
    return {
        "dataset": data["title"],
        "dataset_sha256": dataset_sha256,
        "case_count": len(data["cases"]),
        "category_count": len(categories),
        "verdict_label_distribution": dict(Counter(case["expected_verdict"] for case in data["cases"])),
        "exact_case_accuracy": exact_cases / len(data["cases"]) if data["cases"] else 0.0,
        "case_verdict_accuracy": case_verdict_correct / len(data["cases"]) if data["cases"] else 0.0,
        "claim_count_accuracy": count_correct / len(data["cases"]) if data["cases"] else 0.0,
        "aligned_claim_accuracy": correct_claims / aligned_claims if aligned_claims else 0.0,
        "aligned_claim_count": aligned_claims,
        "case_confusion_matrix": case_matrix,
        "case_per_class_precision_recall": _metrics(case_matrix),
        "claim_confusion_matrix": claim_matrix,
        "claim_per_class_precision_recall": _metrics(claim_matrix),
        "evidence_retrieval": {
            "precision": matching_evidence_count / retrieved_evidence_count if retrieved_evidence_count else 0.0,
            "recall": matching_evidence_count / expected_evidence_count if expected_evidence_count else 0.0,
            "matching_snippets": matching_evidence_count,
            "retrieved_snippets": retrieved_evidence_count,
            "expected_snippets": expected_evidence_count,
        },
        "category_accuracy": category_accuracy,
        "misclassified_cases": misclassified,
    }


def main():
    raw = DATASET.read_bytes()
    actual_hash = hashlib.sha256(raw).hexdigest()
    recorded_hash = HASH_FILE.read_text(encoding="ascii").strip()
    if actual_hash != recorded_hash:
        raise SystemExit("Holdout hash does not match evaluations/final_holdout.sha256; evaluation aborted.")
    data = json.loads(raw.decode("utf-8"))
    result = evaluate(data, actual_hash)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
