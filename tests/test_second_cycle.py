from groundcheck.extract import claim_details, claims
from groundcheck.match import assess_numeric
from groundcheck.models import EvidenceKind, Verdict
from groundcheck.verify import verify


def test_shared_subject_predicates_split_without_rewriting_source_spans():
    text = "Acme refunds late fees and sends confirmation emails."
    extracted = claim_details(text)
    assert [item.text for item in extracted] == ["Acme refunds late fees", "sends confirmation emails."]
    assert [item.context for item in extracted] == ["", "Acme"]
    assert all(text[item.start:item.end] == item.text for item in extracted)


def test_new_customer_support_verbs_split_independent_predicates():
    text = "Northstar replaces the sensor and retains the case notes."
    found = claims(text)
    assert [claim for claim, _, _ in found] == ["Northstar replaces the sensor", "retains the case notes."]
    assert all(text[start:end] == claim for claim, start, end in found)


def test_explicit_subject_clauses_split_but_keep_their_own_scope():
    text = "For app orders, Acme accepts returns, but Parcelly refunds postage."
    extracted = claim_details(text)
    assert [item.text for item in extracted] == ["For app orders, Acme accepts returns,", "Parcelly refunds postage."]
    assert extracted[0].context == ""
    assert extracted[1].context == ""
    assert all(text[item.start:item.end] == item.text for item in extracted)


def test_coordinated_objects_are_not_over_split():
    text = "PeakCart accepts returns and exchanges with a receipt."
    assert [claim for claim, _, _ in claims(text)] == [text]


def test_condition_and_qualifier_stay_attached_to_their_clause():
    text = "Acme refunds unused items bought from its store and sends a receipt."
    extracted = claim_details(text)
    assert len(extracted) == 2
    assert all(text[item.start:item.end] == item.text for item in extracted)
    assert extracted[1].context == "Acme"


def test_frequency_conflict_is_separate_from_supported_action():
    claim = verify("A FlexPass subscription may be paused once per billing year.",
                   "A FlexPass subscription may be paused twice per billing year.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    facets = claim.evidence[0].facets
    assert EvidenceKind.SUPPORTING in facets["action"]
    assert EvidenceKind.CONTRADICTING in facets["quantity"]
    assert {EvidenceKind.SUPPORTING, EvidenceKind.CONTRADICTING}.issubset(set(claim.evidence[0].states))


def test_billing_cycle_frequency_differs_from_annual_frequency():
    claim = verify("A FlexPass subscription may be paused twice per billing cycle.",
                   "A FlexPass subscription may be paused twice per year.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert EvidenceKind.CONTRADICTING in claim.evidence[0].states


def test_at_least_at_most_and_maximum_are_typed():
    assert assess_numeric("The account allows at least two pauses per billing year.",
                          "The account allows at most two pauses per billing year.")[0]
    claim = verify("The account allows at most five seats.", "The account allows six seats.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert "NUMERIC_MISMATCH" in claim.reason_codes


def test_numeric_point_inside_range_is_supported_outside_is_conflicting():
    inside = verify("A replacement normally ships in a range of 3 to 5 working days.",
                    "A replacement ships in 4 working days.").claims[0]
    outside = verify("A replacement normally ships in a range of 3 to 5 working days.",
                     "A replacement ships in 6 working days.").claims[0]
    assert inside.verdict is Verdict.SUPPORTED
    assert outside.verdict is Verdict.UNSUPPORTED
    assert EvidenceKind.CONTRADICTING in outside.evidence[0].states


def test_basis_points_and_percent_are_normalized():
    claim = verify("CloudQuarry charges 1.5 percent of the monthly storage bill.",
                   "CloudQuarry charges 150 basis points of the monthly storage bill.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED


def test_iso_and_written_dates_are_equal_but_different_date_is_a_conflicting_facet():
    equivalent = verify("The flow starts on 2025-04-01.", "The flow starts on April 1, 2025.").claims[0]
    different = verify("The flow starts on 2025-04-01.", "The flow starts on April 2, 2025.").claims[0]
    assert equivalent.verdict is Verdict.SUPPORTED
    assert different.verdict is Verdict.UNSUPPORTED
    assert EvidenceKind.CONTRADICTING in different.evidence[0].states


def test_deadline_inclusivity_is_compared():
    claim = verify("An invoice is late if payment arrives after the 15th calendar day of the month.",
                   "An invoice is late if payment arrives on or after the 15th calendar day of the month.").claims[0]
    assert EvidenceKind.CONTRADICTING in claim.evidence[0].states


def test_before_after_conflict_and_elapsed_vs_business_days_stay_distinct():
    directional = verify("A refund is issued after warehouse receipt.",
                          "A refund is issued before warehouse receipt.").claims[0]
    business_calendar = verify("A reply arrives within two business days.",
                               "A reply arrives within two calendar days.").claims[0]
    assert EvidenceKind.CONTRADICTING in directional.evidence[0].states
    assert directional.verdict is Verdict.UNSUPPORTED
    assert EvidenceKind.CONTRADICTING in business_calendar.evidence[0].states


def test_missing_qualifier_and_explicit_qualifier_conflict_are_distinct():
    missing = verify("The Bluejay warranty covers unused batteries bought directly.",
                     "The Bluejay warranty covers batteries bought directly.").claims[0]
    conflict = verify("The Bluejay warranty covers unused batteries bought directly.",
                      "The Bluejay warranty covers used batteries bought directly.").claims[0]
    assert missing.verdict is Verdict.PARTIALLY_SUPPORTED
    assert EvidenceKind.INCOMPLETE in missing.evidence[0].states
    assert conflict.verdict is Verdict.UNSUPPORTED
    assert EvidenceKind.CONTRADICTING in conflict.evidence[0].states


def test_mobile_app_scope_is_missing_when_claim_is_broad():
    claim = verify("For orders placed through the mobile app, returns are accepted for 14 days after delivery.",
                   "Returns are accepted for 14 days after delivery.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert EvidenceKind.SUPPORTING in claim.evidence[0].states
    assert EvidenceKind.INCOMPLETE in claim.evidence[0].states


def test_unstated_extra_courier_detail_is_incomplete_not_fully_supported():
    claim = verify("Northstar replaces a failed sensor during the first 18 months after installation.",
                   "Northstar replaces a failed sensor during the first 18 months after installation, including the courier charge.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert EvidenceKind.SUPPORTING in claim.evidence[0].states
    assert EvidenceKind.INCOMPLETE in claim.evidence[0].states


def test_unstated_description_and_audience_are_missing_material_qualifiers():
    claim = verify("Bex created a map of the wetlands.",
                   "Bex created a detailed map of the wetlands for children.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert EvidenceKind.SUPPORTING in claim.evidence[0].states
    assert EvidenceKind.INCOMPLETE in claim.evidence[0].states


def test_common_human_reply_paraphrase_is_supported_without_broad_synonyms():
    claim = verify("Helpdesk Harbor sends a human reply no later than the end of the second working day.",
                   "A person from Helpdesk Harbor will get back to you within two business days.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED
    false_friend = verify("The plan sends an automated receipt.",
                          "The plan sends a human reply.").claims[0]
    assert false_friend.verdict is Verdict.UNSUPPORTED


def test_return_phrase_mapping_is_narrow_and_preserves_conflict():
    equivalent = verify("PeakCart accepts sealed accessories returned with a receipt.",
                         "PeakCart will take back unopened add-ons with a receipt.").claims[0]
    opposite = verify("PeakCart excludes opened accessories from refunds.",
                      "PeakCart refunds opened accessories.").claims[0]
    assert equivalent.verdict is Verdict.SUPPORTED
    assert opposite.verdict is Verdict.UNSUPPORTED


def test_unresolved_pronouns_and_nested_negation_remain_indeterminate():
    reference = "The Solo tier includes two seats. The Studio tier includes eight seats."
    claim = verify(reference, "It includes eight seats.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert EvidenceKind.INDETERMINATE in claim.evidence[0].states

    cases = [
        ("We cannot confirm that a replacement is never approved when damage is reported.", "A replacement is approved when damage is reported."),
        ("The agent denied that the customer was not eligible for a courtesy credit.", "The customer is eligible for a courtesy credit."),
        ("There is no record that the delivery lock failed to engage.", "The delivery lock engaged."),
        ("It is not impossible to stop a shipment after a label is created.", "A shipment can be stopped after a label is created."),
        ("A cancellation will not be denied unless required identity documents are missing.", "Your cancellation is approved."),
    ]
    for ref, answer in cases:
        result = verify(ref, answer).claims[0]
        assert EvidenceKind.CONTRADICTING not in result.evidence[0].states
        assert EvidenceKind.INDETERMINATE in result.evidence[0].states


def test_semicolon_scope_ellipsis_is_indeterminate_not_a_polarity_conflict():
    result = verify("The desktop client supports the plug-in; the mobile client does not.",
                    "The client supports the plug-in.").claims[0]
    assert result.verdict is Verdict.PARTIALLY_SUPPORTED
    assert EvidenceKind.INDETERMINATE in result.evidence[0].states
    assert EvidenceKind.CONTRADICTING not in result.evidence[0].states


def test_absence_of_record_is_not_evidence_for_opposite_claim():
    claim = verify("There is no record that the delivery lock failed.",
                   "The delivery lock did not engage.").claims[0]
    assert EvidenceKind.INDETERMINATE in claim.evidence[0].states
    assert EvidenceKind.CONTRADICTING not in claim.evidence[0].states


def test_v2_subscription_access_paraphrase_is_supported():
    claim = verify("A canceled WaveDesk plan remains usable through the last day of its current paid cycle.",
                   "After cancellation, WaveDesk access continues until the current subscription period has run out.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED


def test_compound_claim_evidence_and_verdicts_remain_separate():
    reference = "HarborCare accepts sealed returns. Parcelly does not reimburse postage."
    answer = "HarborCare accepts sealed returns, but Parcelly reimburses postage."
    report = verify(reference, answer)
    assert len(report.claims) == 2
    assert report.claims[0].verdict is Verdict.SUPPORTED
    assert report.claims[1].verdict is Verdict.UNSUPPORTED
    assert all(answer[c.start:c.end] == c.claim for c in report.claims)


def test_v2_opened_accessory_clause_uses_its_matching_reference_clause():
    reference = "PeakCart refunds sealed accessories. PeakCart excludes opened accessories from refunds."
    answer = "PeakCart refunds sealed accessories but refunds opened accessories too."
    report = verify(reference, answer)
    assert len(report.claims) == 2
    assert report.claims[0].verdict is Verdict.SUPPORTED
    assert report.claims[1].verdict is Verdict.UNSUPPORTED
    assert all(answer[c.start:c.end] == c.claim for c in report.claims)


def test_v2_conflicting_policy_passages_are_both_preserved():
    reference = "Account page: a closed workspace can be restored for 14 days. Operations memo: restoration is available for 30 days."
    claim = verify(reference, "A closed workspace can be restored for 14 days.").claims[0]
    assert claim.verdict is Verdict.PARTIALLY_SUPPORTED
    assert len(claim.evidence) == 2
    assert any(EvidenceKind.SUPPORTING in evidence.states for evidence in claim.evidence)
    assert any(EvidenceKind.CONTRADICTING in evidence.states for evidence in claim.evidence)


def test_v2_invoice_retention_paraphrase_and_duration_normalization():
    claim = verify("CloudQuarry retains downloadable invoices for 24 months after an account closes.",
                   "After closure, invoices stay available to download for two years.").claims[0]
    assert claim.verdict is Verdict.SUPPORTED


def test_explicit_conflict_without_a_supported_facet_stays_unsupported():
    claim = verify("The CarePlus credit can be used only toward a future subscription renewal.",
                   "The CarePlus credit can be used toward any future purchase.").claims[0]
    assert claim.verdict is Verdict.UNSUPPORTED
    assert EvidenceKind.CONTRADICTING in claim.evidence[0].states
