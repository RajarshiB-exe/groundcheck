from groundcheck.match import match_claim, numbers
from groundcheck.models import EvidenceKind


def test_retrieves_exact_source_sentence_and_offsets():
    reference = "Acme launched Atlas in 2022. A second sentence follows."
    sentence = reference.split(" A second")[0]
    evidence = match_claim("Acme introduced Atlas in 2022.", [(sentence, 0, len(sentence))])
    assert evidence
    assert evidence[0].text == "Acme launched Atlas in 2022."
    assert reference[evidence[0].start:evidence[0].end] == evidence[0].text
    assert evidence[0].kind is EvidenceKind.SUPPORTING


def test_matching_does_not_return_unrelated_passage():
    assert match_claim("Acme acquired Orion in 2020", [("Gardens need water in summer.", 0, 30)]) == []


def test_numeric_parser_normalizes_percent_and_magnitude():
    assert numbers("50 percent") == numbers("50%")
    assert numbers("1.5 million") == numbers("1,500,000")


def test_purchase_synonyms_keep_role_slots_aligned():
    from groundcheck.verify import verify
    claim = verify("Mora purchased the Alder press.", "Mora bought the Alder press.").claims[0]
    assert claim.verdict.value == "SUPPORTED"
