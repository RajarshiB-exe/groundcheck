"""Regression examples for the approved central-assertion verdict policy."""

import pytest

from groundcheck.models import EvidenceKind, Verdict
from groundcheck.verify import verify


# Each pair holds context constant and changes the central asserted value,
# material qualifier, or claim scope. These check outcomes, not score heuristics.
PAIRED_EXAMPLES = [
    ("four seats", "The plan includes four seats.", "The plan includes eight seats.", "The plan includes four seats."),
    ("maximum", "A plan allows at most three devices.", "A plan allows at most four devices.", "A plan allows at most three devices."),
    ("frequency", "A subscription may be paused once per year.", "A subscription may be paused twice per year.", "A subscription may be paused once per year."),
    ("percentage", "The fee is 12% of the monthly bill.", "The fee is 18% of the monthly bill.", "The fee is 12% of the monthly bill."),
    ("date", "Coverage continues through June 30, 2025.", "Coverage continues through June 29, 2025.", "Coverage continues through June 30, 2025."),
    ("direction", "A refund is issued after warehouse receipt.", "A refund is issued before warehouse receipt.", "A refund is issued after warehouse receipt."),
    ("qualifier addition", "Northstar replaces a failed sensor during the first 18 months after installation.", "Northstar replaces a failed sensor during the first 18 months after installation, including the courier charge.", "Northstar replaces a failed sensor during the first 18 months after installation."),
    ("explicit audience", "International customers do not receive priority support.", "International customers receive priority support.", "International customers do not receive priority support."),
    ("missing scope", "For orders placed through the mobile app, returns are accepted for 14 days after delivery.", "Returns are accepted for 14 days after delivery.", "For orders placed through the mobile app, returns are accepted for 14 days after delivery."),
    ("compound", "The plan includes four seats. The store excludes opened accessories from refunds.", "The plan includes four seats. The store refunds opened accessories.", "The plan includes four seats. The store excludes opened accessories from refunds."),
    ("conflicting policy", "Account page: a closed workspace can be restored for 14 days. Operations memo: restoration is available for 30 days.", "A closed workspace can be restored for 14 days.", "Account page: a closed workspace can be restored for 14 days. A closed workspace can be restored for 14 days."),
    ("nested uncertainty", "We cannot confirm that a replacement is never approved.", "A replacement is approved.", "A replacement is approved."),
    ("ambiguous reference", "The Solo tier includes two seats. The Studio tier includes eight seats.", "It includes eight seats.", "The Studio tier includes eight seats."),
    ("irrelevant", "The plan includes four seats.", "The moon is made of cheese.", "The plan includes four seats."),
    ("all facts", "The plan includes four seats and priority support.", "The plan includes four seats and priority support.", "The plan includes four seats and priority support."),
]


@pytest.mark.parametrize("name,reference,challenged,control", PAIRED_EXAMPLES)
def test_fifteen_paired_policy_examples(name, reference, challenged, control):
    challenged_report = verify(reference, challenged)
    control_report = verify(reference, control)
    if name == "qualifier addition":
        assert challenged_report.claims[0].verdict is Verdict.PARTIALLY_SUPPORTED
        assert EvidenceKind.INCOMPLETE in challenged_report.claims[0].evidence[0].states
        assert control_report.claims[0].verdict is Verdict.SUPPORTED
    elif name == "missing scope":
        assert challenged_report.claims[0].verdict is Verdict.PARTIALLY_SUPPORTED
        assert control_report.claims[0].verdict is Verdict.SUPPORTED
    elif name == "conflicting policy":
        assert challenged_report.claims[0].verdict is Verdict.PARTIALLY_SUPPORTED
        assert len(challenged_report.claims[0].evidence) >= 2
        assert verify(challenged, challenged).claims[0].verdict is Verdict.SUPPORTED
    elif name == "explicit audience":
        assert challenged_report.claims[0].verdict is Verdict.UNSUPPORTED
        assert control_report.claims[0].verdict is Verdict.SUPPORTED
    elif name == "nested uncertainty":
        result = challenged_report.claims[0]
        assert result.verdict is Verdict.PARTIALLY_SUPPORTED
        assert any(EvidenceKind.INDETERMINATE in evidence.states for evidence in result.evidence)
        assert all(EvidenceKind.CONTRADICTING not in evidence.states for evidence in result.evidence)
        assert verify("A replacement is approved.", control).claims[0].verdict is Verdict.SUPPORTED
    elif name == "ambiguous reference":
        result = challenged_report.claims[0]
        assert result.verdict is Verdict.PARTIALLY_SUPPORTED
        assert any(EvidenceKind.INDETERMINATE in evidence.states for evidence in result.evidence)
        assert all(EvidenceKind.CONTRADICTING not in evidence.states for evidence in result.evidence)
        assert verify("The Studio tier includes eight seats.", control).claims[0].verdict is Verdict.SUPPORTED
    elif name == "compound":
        assert [c.verdict for c in challenged_report.claims] == [Verdict.SUPPORTED, Verdict.UNSUPPORTED]
        assert challenged_report.overall_verdict is Verdict.PARTIALLY_SUPPORTED
        assert control_report.overall_verdict is Verdict.SUPPORTED
    elif name == "irrelevant":
        assert challenged_report.overall_verdict is Verdict.UNSUPPORTED
        assert control_report.overall_verdict is Verdict.SUPPORTED
    elif name == "all facts":
        assert challenged_report.overall_verdict is Verdict.SUPPORTED
        assert control_report.overall_verdict is Verdict.SUPPORTED
    else:
        assert challenged_report.claims[0].verdict is Verdict.UNSUPPORTED, name
        assert control_report.claims[0].verdict is Verdict.SUPPORTED, name
        if challenged_report.claims[0].evidence:
            assert any(EvidenceKind.CONTRADICTING in e.states for e in challenged_report.claims[0].evidence)


def test_compound_all_unsupported_aggregates_unsupported_and_retains_claims():
    report = verify("Acme does not accept sealed returns. Acme does not reimburse postage.",
                    "Acme accepts sealed returns. Acme reimburses postage.")
    assert len(report.claims) == 2
    assert all(claim.verdict is Verdict.UNSUPPORTED for claim in report.claims)
    assert report.overall_verdict is Verdict.UNSUPPORTED
    assert all(claim.evidence for claim in report.claims)


def test_mixed_compound_claims_keep_exact_original_offsets():
    answer = "The plan includes four seats. The plan allows eight devices."
    report = verify("The plan includes four seats. The plan allows at most three devices.", answer)
    assert [answer[c.start:c.end] for c in report.claims] == [c.claim for c in report.claims]
    assert [c.verdict for c in report.claims] == [Verdict.SUPPORTED, Verdict.UNSUPPORTED]
    assert report.overall_verdict is Verdict.PARTIALLY_SUPPORTED


def test_central_values_dates_and_directional_relations_are_unsupported():
    examples = [
        ("The event occurs on 2025-04-01.", "The event occurs on 2025-04-02."),
        ("At most five seats are included.", "At most six seats are included."),
        ("A refund is sent before dispatch.", "A refund is sent after dispatch."),
    ]
    for reference, answer in examples:
        result = verify(reference, answer).claims[0]
        assert result.verdict is Verdict.UNSUPPORTED
        assert any(EvidenceKind.CONTRADICTING in e.states for e in result.evidence)


def test_empty_answer_has_no_aggregate_verdict():
    assert verify("Reference facts exist.", "").overall_verdict is None


def test_independent_policy_conflict_survives_an_incomplete_source_qualifier():
    reference = (
        "The legacy guide says priority support is available 24 hours a day. "
        "The current service notice says priority support is available 12 hours a day."
    )
    result = verify(reference, "Priority support is available 24 hours a day.").claims[0]
    assert result.verdict is Verdict.PARTIALLY_SUPPORTED
    assert len(result.evidence) == 2
    assert any(EvidenceKind.SUPPORTING in evidence.states for evidence in result.evidence)
    assert any(EvidenceKind.CONTRADICTING in evidence.states for evidence in result.evidence)
