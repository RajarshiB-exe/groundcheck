"""Evaluate the manually labeled v2 holdout against the current verifier."""

import json
from collections import Counter
from pathlib import Path

from groundcheck.models import EvidenceKind, Verdict
from groundcheck.verify import verify

HERE = Path(__file__).resolve().parent
DATASET = HERE / "adversarial_v2.json"
OUTPUT = HERE / "adversarial_v2_report.json"
LABELS = [label.value for label in Verdict]


def _observed_state_set(evidence):
    if evidence.states:
        return {state.value for state in evidence.states}
    if evidence.kind is EvidenceKind.PARTIAL:
        return {EvidenceKind.INCOMPLETE.value}
    return {evidence.kind.value}


def evaluate(data):
    matrix = {truth: {prediction: 0 for prediction in LABELS} for truth in LABELS}
    categories = {}
    details, false_positives, false_negatives = [], [], []
    state_confusion = Counter()
    state_disagreements = []
    evidence_expected_total = evidence_retrieved_total = evidence_overlap_total = 0
    exact_evidence_claims = evidence_claims_compared = 0
    case_correct = aligned_claims = aligned_correct = structure_correct = 0

    for case in data["cases"]:
        report = verify(case["reference"], case["answer"])
        predicted = [claim.verdict.value for claim in report.claims]
        expected = case["expected"]
        structure_ok = len(predicted) == len(expected)
        structure_correct += structure_ok
        group = categories.setdefault(case["category"], {"cases": 0, "correct": 0})
        group["cases"] += 1
        case_ok = structure_ok
        aligned = min(len(predicted), len(expected))

        if not structure_ok:
            details.append({"id": case["id"], "category": case["category"],
                            "type": "claim_count_mismatch", "expected_count": len(expected),
                            "predicted_count": len(predicted),
                            "predicted_claims": [item.claim for item in report.claims]})

        for index in range(aligned):
            result = report.claims[index]
            truth, guess = expected[index], predicted[index]
            matrix[truth][guess] += 1
            aligned_claims += 1
            aligned_correct += truth == guess
            case_ok = case_ok and truth == guess

            expected_items = case["expected_evidence"][index]
            expected_texts = Counter(item["text"] for item in expected_items)
            observed_texts = Counter(item.text for item in result.evidence)
            overlap = sum((expected_texts & observed_texts).values())
            evidence_expected_total += sum(expected_texts.values())
            evidence_retrieved_total += sum(observed_texts.values())
            evidence_overlap_total += overlap
            evidence_claims_compared += 1
            exact_evidence_claims += expected_texts == observed_texts
            for item in expected_items:
                if item["text"] not in observed_texts:
                    continue
                observed = next(e for e in result.evidence if e.text == item["text"])
                for observed_state in _observed_state_set(observed):
                    state_confusion[(item["state"], observed_state)] += 1
                if item["state"] not in _observed_state_set(observed):
                    state_disagreements.append({"id": case["id"], "claim": result.claim,
                        "passage": item["text"], "expected_state": item["state"],
                        "observed_states": sorted(_observed_state_set(observed)),
                        "incomplete_as_indeterminate": item["state"] == "incomplete"
                            and "incomplete" not in _observed_state_set(observed)
                            and "indeterminate" in _observed_state_set(observed)})

            expected_pairs = Counter(item["text"] for item in expected_items)
            missing = list((expected_pairs - observed_texts).elements())
            extraneous = list((observed_texts - expected_pairs).elements())
            if truth != guess or missing or extraneous:
                detail = {"id": case["id"], "category": case["category"],
                          "claim": result.claim, "expected": truth, "predicted": guess,
                          "rationale": case["rationale"][index],
                          "expected_evidence": expected_items,
                          "observed_evidence": [{"text": e.text,
                              "states": sorted(_observed_state_set(e)), "kind": e.kind.value}
                              for e in result.evidence],
                          "missing_evidence_text": missing,
                          "extra_evidence_text": extraneous,
                          "reason_codes": list(result.reason_codes)}
                details.append(detail)
                if truth != guess and guess == Verdict.SUPPORTED.value:
                    false_positives.append(detail)
                if truth != guess and truth == Verdict.SUPPORTED.value:
                    false_negatives.append(detail)

        if case_ok:
            case_correct += 1
            group["correct"] += 1

    per_verdict = {}
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[other][label] for other in LABELS if other != label)
        fn = sum(matrix[label][other] for other in LABELS if other != label)
        per_verdict[label] = {"precision": tp / (tp + fp) if tp + fp else 0.0,
                              "recall": tp / (tp + fn) if tp + fn else 0.0}
    category_report = {name: {"accuracy": value["correct"] / value["cases"],
                              "correct_cases": value["correct"], "cases": value["cases"]}
                       for name, value in categories.items()}
    evidence_precision = evidence_overlap_total / evidence_retrieved_total if evidence_retrieved_total else 0.0
    evidence_recall = evidence_overlap_total / evidence_expected_total if evidence_expected_total else 0.0
    return {
        "dataset": data["title"], "case_count": len(data["cases"]),
        "overall_case_accuracy": case_correct / len(data["cases"]) if data["cases"] else 0.0,
        "correct_cases": case_correct,
        "claim_level_accuracy": aligned_correct / aligned_claims if aligned_claims else 0.0,
        "aligned_claims": aligned_claims,
        "claim_structure_accuracy": structure_correct / len(data["cases"]) if data["cases"] else 0.0,
        "confusion_matrix": matrix, "per_verdict": per_verdict,
        "category_wise_accuracy": category_report,
        "evidence_retrieval": {"precision": evidence_precision, "recall": evidence_recall,
            "exact_passage_set_accuracy": exact_evidence_claims / evidence_claims_compared if evidence_claims_compared else 0.0,
            "claims_compared": evidence_claims_compared,
            "expected_passages": evidence_expected_total, "retrieved_passages": evidence_retrieved_total,
            "matching_passages": evidence_overlap_total},
        "evidence_state_confusion": {expected: {observed: count for (truth, observed), count in state_confusion.items() if truth == expected}
            for expected in sorted({truth for truth, _ in state_confusion})},
        "evidence_state_disagreements": state_disagreements,
        "incomplete_returned_as_indeterminate": [item for item in state_disagreements if item["incomplete_as_indeterminate"]],
        "false_positives_supported_class": false_positives,
        "false_negatives_supported_class": false_negatives,
        "incorrect_or_evidence_mismatched_claims": details,
    }


def main():
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    result = evaluate(data)
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
