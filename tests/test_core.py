from groundcheck.extract import claim_details, claims, sentences


def test_extraction_keeps_original_text_and_offsets():
    text = "Answer: Acme launched Atlas, but Beta acquired Nova."
    found = claims(text)
    assert [x[0] for x in found] == ["Answer: Acme launched Atlas,", "Beta acquired Nova."]
    assert all(text[start:end] == claim for claim, start, end in found)


def test_extraction_does_not_split_shared_subject_conjunction():
    text = "Acme launched Atlas and expanded in Europe."
    found = claims(text)
    assert [x[0] for x in found] == ["Acme launched Atlas", "expanded in Europe."]
    assert all(text[start:end] == claim for claim, start, end in found)
    assert claim_details(text)[1].context == "Acme"


def test_sentence_extraction_preserves_decimal_values_and_offsets():
    text = "Bex allocated 4.5 million credits. Kite has 8.5 branches."
    found = sentences(text)
    assert [x[0] for x in found] == ["Bex allocated 4.5 million credits.", "Kite has 8.5 branches."]
    assert all(text[start:end] == sentence for sentence, start, end in found)


def test_sentence_extraction_handles_time_abbreviations_and_offsets():
    text = "Rhea opened at 8 p.m. Mira left at 9 a.m. the next day."
    found = sentences(text)
    assert [x[0] for x in found] == ["Rhea opened at 8 p.m.", "Mira left at 9 a.m. the next day."]
    assert all(text[start:end] == sentence for sentence, start, end in found)


def test_sentence_extraction_keeps_abbreviation_continuation_together():
    text = "It reopened at 8 p.m. local time. Visitors arrived later."
    found = sentences(text)
    assert [x[0] for x in found] == ["It reopened at 8 p.m. local time.", "Visitors arrived later."]


def test_atomic_claim_offsets_still_reference_original_time_text():
    text = "Rhea opened the gate at 8 p.m. Mira left at 9 a.m. the next day."
    found = claims(text)
    assert len(found) == 2
    assert all(text[start:end] == claim for claim, start, end in found)


def test_sentence_offsets_include_closing_quote_after_time_abbreviation():
    text = 'Rhea opened at 8 p.m." Mira left at 9 a.m.'
    found = sentences(text)
    assert [x[0] for x in found] == ['Rhea opened at 8 p.m."', 'Mira left at 9 a.m.']
    assert all(text[start:end] == sentence for sentence, start, end in found)
