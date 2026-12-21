# GroundCheck

GroundCheck is a small Python tool that compares answer claims with a plain text reference. It uses deterministic lexical rules only: no AI APIs, network calls, paid services, or runtime dependencies.

## Install

Use Python 3.9 or newer. From the project directory, create and activate a virtual environment, then install GroundCheck with its test dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test]'
```

On Windows PowerShell, create the environment with `py -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1`. To run the reproducible test suite from the activated environment:

```bash
python -m pytest
```

## Use

Put the reference and answer in UTF-8 text files:

```bash
groundcheck reference.txt answer.txt
groundcheck reference.txt answer.txt --json
```

The JSON report includes the aggregate answer verdict and each claim's verdict, score, reason codes, and all matching evidence sentences with character offsets into the reference. Evidence carries explicit `states`: `supporting`, `incomplete`, `contradicting`, and `indeterminate`. Incomplete, contradictory, and indeterminate states remain separate; one passage may carry more than one state. `kind` retains the legacy `partially_supporting` value for incomplete evidence.

You can also run it from a checkout without installing the entry point:

```bash
python -m groundcheck.cli reference.txt answer.txt --json
```

## Claim extraction and matching

Sentence extraction protects decimal points and common `a.m.`/`p.m.` abbreviations and preserves original half-open spans. Claim extraction recognizes common support-policy predicates and splits repeated-subject clauses and selected shared-subject conjunctions when the second clause begins with a recognized predicate. A claim's displayed text is always the exact source substring; inherited subject context is carried as separate matching metadata and never changes its offsets. Coordinated objects such as “returns and exchanges” remain together. This remains a conservative rule-based splitter, not a general parser.

Matching has two conceptual steps. First, lexical/relation overlap retrieves potentially relevant reference sentences. Retrieval relevance is not treated as proof. Then the verifier compares separate facets: subject/entity, action, quantity, temporal relation, polarity, and material qualifiers. A reference sentence containing multiple independent predicates is analyzed against the matching clause while its original full sentence and offsets remain the returned evidence snippet. Evidence may retain several states at once; for example, a matching action and conflicting numeric limit are exposed as both `supporting` and `contradicting` facets.

Deterministic quantity checks cover numeric values, simple number words, ranges, maximum/minimum operators, once/twice frequency, recognized units, and dates. ISO and written calendar dates normalize to numeric year/month/day fields. Hours and elapsed days normalize to elapsed hours; business/working days remain a separate unit and are never equated with calendar days. Percent and basis-point values normalize to percent. Explicit `before`, `after`, `within`, `by`, and related temporal cues are compared separately. A few narrow phrase mappings cover support-policy expressions such as “get back to you”/“reply” and “unopened add-on”/“sealed accessory”; there is no unrestricted synonym replacement or pronoun resolution. Common epistemic and nested-negation templates remain indeterminate when the rule set cannot establish polarity safely.

For claim token set **C** and analyzed passage token set **R**, lexical coverage is `|C ∩ R| / |C|`. Retrieval requires at least one shared content token. A candidate with an entity mismatch is ignored below **0.65** coverage. If predicates are present, differing predicates require at least **0.50** lexical coverage; predicate-free lexical fallback requires at least **0.60** coverage. A matching predicate can qualify a low-overlap candidate, provided it shares a content token. The deterministic matching score remains:

`score = 0.70 × lexical_coverage + 0.15 × entity_match + 0.10 × numeric_match + 0.05 × polarity_match`

The score components are values from 0 to 1; `retrieval_relevance` repeats the lexical coverage component. Entity/numeric components count as a match when there is no corresponding fact to check. Clear polarity agreement scores 1, conflict scores 0, and indeterminate polarity scores 0.5. Scores are rounded to four decimal places. They are heuristic matching scores, not probabilities, calibrated confidence, or the verdict threshold.

Verdicts are derived from facet states with central-assertion priority. An explicit contradiction of a claim's central value or condition (including quantity, date, threshold, polarity, or temporal relation) is `UNSUPPORTED`, even when the same passage supports the subject and action. A separately evidenced policy conflict remains `PARTIALLY_SUPPORTED` when one passage supports the claim's core and another independently contradicts it. Missing material qualifiers or indeterminate meaning can produce `PARTIALLY_SUPPORTED` when the supported core remains valid. Ambiguous-reference mismatches remain `INDETERMINATE` at the evidence level. Compound answers classify each extracted claim independently, then aggregate: all supported yields `SUPPORTED`, all unsupported yields `UNSUPPORTED`, and a mixture or partial claim yields `PARTIALLY_SUPPORTED`. Each subclaim and its evidence remain in the report. No relevant candidate evidence produces `NO_RELEVANT_EVIDENCE`. Scores remain heuristic matching scores, not probabilities.

## Reason codes

- `SUBJECT_MATCH`: at least one capitalized entity-like token matches.
- `RELATION_MATCH`: at least one normalized content token overlaps.
- `NUMERIC_MISMATCH`: a numeric/date/time fact conflicts in a comparable relation context and unit dimension.
- `POLARITY_CONFLICT`: clear, scoped polarity differs.
- `POLARITY_INDETERMINATE`: negation or embedding prevents a safe polarity decision.
- `INCOMPLETE_EVIDENCE`: a candidate passage does not satisfy the full support threshold.
- `CONFLICTING_EVIDENCE`: separate passages support and contradict the same claim.
- `MISSING_REQUIRED_INFORMATION`: a claimed entity or numeric/date detail is absent from a candidate passage.
- `ENTITY_MISMATCH`: a comparable named subject, object, location, or source slot has a different explicit value.
- `NO_RELEVANT_EVIDENCE`: no reference sentence passes the candidate relevance threshold.

Reason codes from every evidence passage are kept on the result where relevant; the `evidence` list is authoritative for passage-specific outcomes.

## Evaluation and tests

The self-written evaluation fixture covers direct support, a synonym-based paraphrase, number conflict, negation, partial support, irrelevant claims, mixed support and contradiction, and separate claims joined with contrastive wording.

```bash
python -m pytest
groundcheck-evaluate examples/evaluation.json
# Without installing the entry point:
python -m groundcheck.evaluate examples/evaluation.json
```

The evaluator reports overall accuracy, per-verdict precision and recall, a confusion matrix, and supported-class false positives/false negatives. The checked-in fixture is intentionally small and illustrative; its scores are not a benchmark of general accuracy.

## Limitations and failure analysis

This is a lexical baseline, not a semantic fact checker. Token overlap can miss valid paraphrases and match sentences that share vocabulary but express different relations. The synonym table is intentionally small and may conflate senses. Capitalization is a weak entity detector and can miss lowercase names, aliases, pronouns, and multiword identity. Numeric context uses a small verb and unit vocabulary, so indirect attributes and unfamiliar units can be missed. Date parsing covers common month-name and ISO-style dates, not all calendars or formats.

Negation rules recognize a few clear forms and mark known nested/uncertain patterns indeterminate. They do not parse arbitrary scope, conditionals, quotations, modality, or every double-negative construction. Sentence splitting protects decimal values and `a.m.`/`p.m.`, but other abbreviations may still be split. Numeric facts are tied to a small set of relation and unit patterns; unfamiliar units, indirect attributes, or multiple values in complex sentences may be missed. Entity slots use capitalization and simple word patterns, so lowercase places, aliases, pronouns, and unusual grammatical constructions remain difficult. Compound clauses with shared subjects are conservatively handled and may still yield a partial result for a combined statement. A missing detail is detectable only when it appears in the claim and can be compared with a candidate passage; the tool cannot infer unstated user requirements from reference text alone.

When reviewing a wrong result, inspect the claim split and all retained evidence first, then the listed reason codes and score components. False positives usually come from shared vocabulary, weak entity guesses, or unrelated numeric values in one sentence. False negatives usually come from paraphrases outside the synonym table, aliases, complex dates, or low lexical overlap. Add a focused fixture for each observed failure before changing a rule, and record the expected verdict and evidence behavior explicitly.
