from groundcheck.models import EvidenceKind, Verdict
from groundcheck.verify import verify


def test_support_and_exact_evidence_are_returned():
    report = verify("Acme launched Atlas in 2022.", "Acme launched Atlas in 2022.")
    claim = report.claims[0]
    assert claim.verdict is Verdict.SUPPORTED
    assert claim.evidence[0].text == "Acme launched Atlas in 2022."
    assert "RELATION_MATCH" in claim.reason_codes


def test_numeric_and_polarity_conflicts_are_not_support():
    number = verify("Acme launched Atlas in 2022.", "Acme launched Atlas in 2023.").claims[0]
    negation = verify("Acme launched Atlas.", "Acme did not launch Atlas.").claims[0]
    assert number.verdict is Verdict.UNSUPPORTED
    assert {EvidenceKind.SUPPORTING, EvidenceKind.CONTRADICTING}.issubset(set(number.evidence[0].states))
    assert "NUMERIC_MISMATCH" in number.reason_codes
    assert negation.verdict is Verdict.UNSUPPORTED
    assert "POLARITY_CONFLICT" in negation.reason_codes
    assert negation.evidence[0].kind is EvidenceKind.CONTRADICTING


def test_clear_negative_release_remains_an_explicit_contradiction():
    claim = verify("Mira did not release the Orion report.", "Mira released the Orion report.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert claim.evidence[0].kind is EvidenceKind.CONTRADICTING
    assert EvidenceKind.INCOMPLETE not in claim.evidence[0].states


def test_keeps_supporting_and_contradicting_passages_independently():
    report = verify("Acme launched Atlas. Acme did not launch Atlas.", "Acme launched Atlas.")
    claim = report.claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert {e.kind for e in claim.evidence} == {EvidenceKind.SUPPORTING, EvidenceKind.CONTRADICTING}
    assert "CONFLICTING_EVIDENCE" in claim.reason_codes


def test_partial_when_claim_has_unsupported_date_qualifier():
    claim = verify("Acme launched Atlas.", "Acme launched Atlas in 2022.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert "INCOMPLETE_EVIDENCE" in claim.reason_codes
    assert "MISSING_REQUIRED_INFORMATION" in claim.reason_codes


def test_entity_mismatch_is_preserved_as_contradiction():
    claim = verify("Beta launched Atlas.", "Acme launched Atlas.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert "ENTITY_MISMATCH" in claim.reason_codes
    assert claim.evidence[0].kind is EvidenceKind.CONTRADICTING


def test_month_date_format_is_compared_consistently():
    claim = verify("Acme launched Atlas on March 3, 2020.", "Acme launched Atlas on March 3 2020.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED


def test_quantity_scale_conflict_is_detected():
    claim = verify("Acme invested 10 million dollars.", "Acme invested 10 billion dollars.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert "NUMERIC_MISMATCH" in claim.reason_codes


def test_decimal_quantity_conflict_survives_sentence_extraction():
    report = verify("Bex allocated 4.5 million credits.", "Bex allocated 4.6 million credits.")
    assert len(report.claims) == 1
    claim = report.claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert "NUMERIC_MISMATCH" in claim.reason_codes
    assert claim.evidence[0].text == "Bex allocated 4.5 million credits."


def test_8_point_5_quantity_conflict_survives_sentence_extraction():
    report = verify("Kite has 8.5 regional branches.", "Kite has 8.6 regional branches.")
    assert len(report.claims) == 1
    assert report.claims[0].verdict is Verdict.UNSUPPORTED
    assert "NUMERIC_MISMATCH" in report.claims[0].reason_codes


def test_numeric_ranges_are_compared_as_ranges():
    claim = verify("The safe range is 5 to 7 meters.", "The safe range is 6 to 8 meters.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert "NUMERIC_MISMATCH" in claim.reason_codes


def test_same_number_on_a_different_attribute_is_not_numeric_support():
    claim = verify("The archive holds 12 maps.", "The archive holds 12 years.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert "NUMERIC_MISMATCH" not in claim.reason_codes


def test_unit_conflict_for_same_measure_is_contradictory():
    claim = verify("The trail spans 9 kilometers.", "The trail spans 9 miles.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert "NUMERIC_MISMATCH" in claim.reason_codes


def test_missing_location_and_explicitly_conflicting_location_are_distinct():
    missing = verify("Luma has three offices.", "Luma has three offices in Bergen.").claims[0]
    conflicting = verify("Luma has three offices in Lima.", "Luma has three offices in Bergen.").claims[0]
    assert missing.verdict is Verdict.PARTIALLY_SUPPORTED
    assert missing.evidence[0].kind is EvidenceKind.PARTIAL
    assert EvidenceKind.INCOMPLETE in missing.evidence[0].states
    assert missing.evidence[0].text == "Luma has three offices."
    assert "MISSING_REQUIRED_INFORMATION" in missing.reason_codes
    assert conflicting.verdict is Verdict.UNSUPPORTED
    assert conflicting.evidence[0].kind is EvidenceKind.CONTRADICTING
    assert "ENTITY_MISMATCH" in conflicting.reason_codes


def test_missing_date_and_explicitly_conflicting_date_are_distinct():
    missing = verify("The board selected Nilo as chair.", "The board selected Nilo as chair on September 9, 2024.").claims[0]
    conflicting = verify("The board selected Nilo as chair on September 9, 2023.", "The board selected Nilo as chair on September 9, 2024.").claims[0]
    assert missing.verdict is Verdict.PARTIALLY_SUPPORTED
    assert missing.evidence[0].kind is EvidenceKind.PARTIAL
    assert EvidenceKind.INCOMPLETE in missing.evidence[0].states
    assert conflicting.verdict is Verdict.UNSUPPORTED
    assert conflicting.evidence[0].kind is EvidenceKind.CONTRADICTING
    assert "NUMERIC_MISMATCH" in conflicting.reason_codes


def test_missing_funder_preserves_relation_evidence_as_incomplete():
    claim = verify("Aster received funding for the archive.", "Aster received funding for the archive from North Coast Fund.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert claim.evidence[0].kind is EvidenceKind.PARTIAL
    assert EvidenceKind.INCOMPLETE in claim.evidence[0].states
    assert claim.evidence[0].text == "Aster received funding for the archive."


def test_missing_quantity_and_quantity_conflict_are_distinct():
    missing = verify("Luma has offices.", "Luma has three offices.").claims[0]
    conflicting = verify("Luma has three offices.", "Luma has four offices.").claims[0]
    assert missing.verdict is Verdict.PARTIALLY_SUPPORTED
    assert missing.evidence[0].kind is EvidenceKind.PARTIAL
    assert EvidenceKind.INCOMPLETE in missing.evidence[0].states
    assert conflicting.verdict is Verdict.UNSUPPORTED
    assert conflicting.evidence[0].kind is EvidenceKind.CONTRADICTING
    assert "NUMERIC_MISMATCH" in conflicting.reason_codes


def test_ambiguous_negation_is_indeterminate_not_contradictory():
    cases = [
        ("There is no evidence that Pavo failed to report the leak.", "Pavo reported the leak."),
        ("Pavo denied that the switch was not active.", "The switch was active."),
    ]
    for reference, answer in cases:
        claim = verify(reference, answer).claims[0]
        assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
        assert claim.evidence[0].kind is EvidenceKind.INDETERMINATE
        assert EvidenceKind.INDETERMINATE in claim.evidence[0].states
        assert EvidenceKind.CONTRADICTING not in claim.evidence[0].states
        assert "POLARITY_INDETERMINATE" in claim.reason_codes
        assert ("INCOMPLETE_EVIDENCE" in claim.reason_codes) == (EvidenceKind.INCOMPLETE in claim.evidence[0].states)


def test_recognized_not_false_construction_is_affirmative():
    claim = verify("It is not false that Pavo approved the plan.", "Pavo approved the plan.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED
    assert claim.evidence[0].kind is EvidenceKind.SUPPORTING


def test_mixed_incomplete_and_indeterminate_states_are_both_retained():
    claim = verify("There is no evidence that Pavo failed to report the leak.",
                   "Pavo reported the leak in 2023.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    states = set(claim.evidence[0].states)
    assert EvidenceKind.INCOMPLETE in states
    assert EvidenceKind.INDETERMINATE in states
    assert EvidenceKind.CONTRADICTING not in states


def test_explicit_numeric_conflict_and_missing_date_remain_separate_states():
    claim = verify("The reservoir contains 12 liters.",
                   "The reservoir contains 14 liters on May 1, 2024.").claims[0]
    states = set(claim.evidence[0].states)
    assert EvidenceKind.CONTRADICTING in states
    assert EvidenceKind.INCOMPLETE in states


def test_percentage_mismatch_is_an_explicit_numeric_conflict():
    claim = verify("Kite charges a service fee of 12%.", "Kite charges a service fee of 18%.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert claim.evidence[0].kind is EvidenceKind.CONTRADICTING
    assert "NUMERIC_MISMATCH" in claim.reason_codes


def test_equivalent_distance_units_are_normalized():
    claim = verify("The trail spans 1 kilometer.", "The trail spans 1000 meters.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED


def test_time_values_use_am_pm_marker_for_comparison():
    claim = verify("Rhea opened the gate at 8 a.m.", "Rhea opened the gate at 8 p.m.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert claim.evidence[0].kind is EvidenceKind.CONTRADICTING


def test_partial_date_precision_is_not_mistaken_for_a_conflict():
    broad_claim = verify("The bridge opened on November 9, 2019.", "The bridge opened in November 2019.").claims[0]
    detailed_claim = verify("The bridge opened in November 2019.", "The bridge opened on November 9, 2019.").claims[0]
    assert broad_claim.verdict is Verdict.SUPPORTED
    assert detailed_claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert EvidenceKind.INCOMPLETE in detailed_claim.evidence[0].states


def test_currency_units_remain_distinct():
    claim = verify("The project cost $5.", "The project cost €5.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert "NUMERIC_MISMATCH" in claim.reason_codes


def test_range_scale_applies_to_both_endpoints():
    claim = verify("The safe range is 5 to 7 million credits.",
                   "The safe range is between 5 million and 7 million credits.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED


def test_irrelevant_claim_has_no_relevant_evidence_reason():
    claim = verify("Acme launched Atlas.", "The moon is made of cheese.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert claim.reason_codes == ("NO_RELEVANT_EVIDENCE",)


def test_shared_subject_without_relation_match_stays_unsupported():
    claim = verify("Mora repaired the south elevator.", "Mora won a national poetry award.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert claim.evidence == ()
    assert claim.reason_codes == ("NO_RELEVANT_EVIDENCE",)
