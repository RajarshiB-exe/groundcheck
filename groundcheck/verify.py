"""Claim verification and verdict/reason aggregation."""

from .extract import claim_details, sentences
from .match import match_claim
from .models import ClaimResult, EvidenceKind, Verdict, VerificationReport


def verify(reference: str, answer: str) -> VerificationReport:
    ref_sents = sentences(reference)
    results = []
    for extracted in claim_details(answer):
        claim, start, end = extracted.text, extracted.start, extracted.end
        evidence = tuple(match_claim(claim, ref_sents, extracted.context))
        states = [set(e.states) if e.states else ({EvidenceKind.INCOMPLETE} if e.kind is EvidenceKind.PARTIAL else {e.kind}) for e in evidence]
        supporting = any(EvidenceKind.SUPPORTING in state for state in states)
        incomplete = any(EvidenceKind.INCOMPLETE in state for state in states)
        indeterminate = any(EvidenceKind.INDETERMINATE in state for state in states)
        contradicting = any(EvidenceKind.CONTRADICTING in state for state in states)
        def facet_state(index, facet, kind):
            facets = evidence[index].facets or {}
            return kind in facets.get(facet, ())

        # A separately documented, complete policy disagreement is different
        # from a single passage that matches the action but contradicts its value.
        clean_support = [i for i, state in enumerate(states)
                         if EvidenceKind.SUPPORTING in state
                         and EvidenceKind.CONTRADICTING not in state
                         and EvidenceKind.INDETERMINATE not in state]
        central_facets = ("subject", "action", "quantity", "temporal_relation",
                          "polarity", "qualifiers")
        central_conflicts = [i for i in range(len(evidence))
                             if not facet_state(i, "reference", EvidenceKind.INDETERMINATE) and any(
            facet_state(i, facet, EvidenceKind.CONTRADICTING) for facet in central_facets)]
        independent_policy_conflict = any(
            support_i != conflict_i
            and any(facet_state(conflict_i, facet, EvidenceKind.CONTRADICTING)
                    for facet in ("quantity", "temporal_relation", "polarity", "qualifiers"))
            for support_i in clean_support for conflict_i in central_conflicts)

        if not evidence:
            verdict = Verdict.UNSUPPORTED
            codes = ["NO_RELEVANT_EVIDENCE"]
            score = 0.0
        elif independent_policy_conflict:
            verdict = Verdict.PARTIALLY_SUPPORTED
            codes = ["RELATION_MATCH", "CONFLICTING_EVIDENCE"]
            if incomplete:
                codes.append("INCOMPLETE_EVIDENCE")
            if indeterminate:
                codes.append("POLARITY_INDETERMINATE")
            score = max(e.score for e in evidence)
        elif indeterminate and not central_conflicts:
            # Unresolved scope cannot be promoted to an explicit contradiction.
            verdict = Verdict.PARTIALLY_SUPPORTED
            codes = ["POLARITY_INDETERMINATE"]
            score = max(e.score for e in evidence)
        elif central_conflicts or contradicting:
            # A central asserted value/condition conflict wins over matching
            # subject or action facets from the same evidence passage.
            verdict = Verdict.UNSUPPORTED
            codes = sorted({code for e in evidence for code in e.reason_codes})
            score = max(e.score for e in evidence)
        elif incomplete or indeterminate:
            verdict = Verdict.PARTIALLY_SUPPORTED
            codes = ["RELATION_MATCH"]
            if incomplete:
                codes.append("INCOMPLETE_EVIDENCE")
            if indeterminate:
                codes.append("POLARITY_INDETERMINATE")
            score = max(e.score for e in evidence)
        elif supporting:
            verdict = Verdict.SUPPORTED
            codes = ["SUBJECT_MATCH", "RELATION_MATCH"]
            score = max(e.score for e in evidence if e.kind is EvidenceKind.SUPPORTING)
        else:
            verdict = Verdict.UNSUPPORTED
            codes = sorted({code for e in evidence for code in e.reason_codes})
            score = max(e.score for e in evidence)
        # Always expose conflict/mismatch codes, including when another passage supports.
        codes.extend(code for e in evidence for code in e.reason_codes if code in {"POLARITY_CONFLICT", "POLARITY_INDETERMINATE", "NUMERIC_MISMATCH", "ENTITY_MISMATCH", "MISSING_REQUIRED_INFORMATION"})
        results.append(ClaimResult(claim, start, end, verdict, round(score, 4), tuple(dict.fromkeys(codes)), evidence))
    if not results:
        overall = None
    elif all(result.verdict is Verdict.SUPPORTED for result in results):
        overall = Verdict.SUPPORTED
    elif all(result.verdict is Verdict.UNSUPPORTED for result in results):
        overall = Verdict.UNSUPPORTED
    else:
        overall = Verdict.PARTIALLY_SUPPORTED
    return VerificationReport(tuple(results), overall)
