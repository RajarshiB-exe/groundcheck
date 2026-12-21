# GroundCheck diagnostic evaluations

These datasets are diagnostic fixtures for examining GroundCheck's behavior. They are not independent tests of generalization and their results are not evidence of production readiness or general reliability.

The v1 and v2 datasets informed verifier development and subsequent changes. Their results must therefore be read as development diagnostics, not held-out estimates. The final holdout was authored later, but two of its cases overlap with patterns used in earlier evaluations; it is also diagnostic rather than independent.

## Final holdout

[`final_holdout.json`](final_holdout.json) contains 60 manually authored cases across 12 categories: ambiguous references, compound claims, conflicting passages, dates, frequency, irrelevant answers, negation and polarity, paraphrases, qualifiers and eligibility, quantities, ranges and thresholds, and temporal direction. The expected verdicts are reasonably balanced: 21 `SUPPORTED`, 22 `PARTIALLY_SUPPORTED`, and 17 `UNSUPPORTED`.

The dataset was hashed before evaluation. Its recorded SHA-256 is `62c8d14c870d8c2d457135a7f108d19518d55e54049a2e20d3f1906421e2788e` in [`final_holdout.sha256`](final_holdout.sha256). The runner verifies this hash before use and prints results without overwriting a report file:

```bash
source .venv/bin/activate
python -m evaluations.run_final_holdout
```

### Results

| Measure | Result |
|---|---:|
| Exact case accuracy | 40/60 (66.67%) |
| Case verdict accuracy | 40/60 (66.67%) |
| Aligned claim accuracy | 45/65 (69.23%) |
| Claim-count accuracy | 60/60 (100%) |
| Evidence retrieval precision | 58/60 (96.67%) |
| Evidence retrieval recall | 58/71 (81.69%) |

Evidence precision and recall count exact expected reference snippets. They measure retrieval overlap, not whether the evidence state was interpreted correctly.

Case-level confusion matrix (rows are expected, columns are predicted):

| Expected \\ Predicted | SUPPORTED | PARTIALLY_SUPPORTED | UNSUPPORTED |
|---|---:|---:|---:|
| SUPPORTED | 15 | 2 | 4 |
| PARTIALLY_SUPPORTED | 11 | 9 | 2 |
| UNSUPPORTED | 0 | 1 | 16 |

Aligned claim-level confusion matrix:

| Expected \\ Predicted | SUPPORTED | PARTIALLY_SUPPORTED | UNSUPPORTED |
|---|---:|---:|---:|
| SUPPORTED | 18 | 2 | 4 |
| PARTIALLY_SUPPORTED | 11 | 8 | 2 |
| UNSUPPORTED | 0 | 1 | 19 |

Case-level per-class precision and recall:

| Verdict | Precision | Recall |
|---|---:|---:|
| SUPPORTED | 57.69% | 71.43% |
| PARTIALLY_SUPPORTED | 75.00% | 40.91% |
| UNSUPPORTED | 72.73% | 94.12% |

Aligned claim-level per-class precision and recall:

| Verdict | Precision | Recall |
|---|---:|---:|
| SUPPORTED | 62.07% | 75.00% |
| PARTIALLY_SUPPORTED | 72.73% | 38.10% |
| UNSUPPORTED | 76.00% | 95.00% |

Category exact case accuracy:

| Category | Correct cases |
|---|---:|
| ambiguous_references | 3/5 |
| compound_claims | 5/5 |
| conflicting_passages | 2/5 |
| dates | 4/5 |
| frequency | 2/5 |
| irrelevant_answers | 4/5 |
| negation_and_polarity | 4/5 |
| paraphrases | 1/5 |
| qualifiers_and_eligibility | 5/5 |
| quantities | 4/5 |
| ranges_and_thresholds | 3/5 |
| temporal_direction | 3/5 |

### Main error patterns

The verifier often returned `SUPPORTED` when an answer omitted a minimum, maximum, frequency, exact date, or other qualifier. Some valid paraphrases were instead `UNSUPPORTED`; paraphrases were the weakest category at 1/5. Conflicting source passages were also difficult (2/5), with the answer sometimes treated as fully supported or unsupported. `PARTIALLY_SUPPORTED` recall was low at both case and claim level, showing that mixed or incomplete assertions often fell into another class. Claim extraction matched the expected claim count in all 60 cases.

All 20 misclassified cases had the expected claim count but a different verdict:

| ID | Expected → predicted |
|---|---|
| QTY04 | PARTIALLY_SUPPORTED → SUPPORTED |
| FQ02 | SUPPORTED → PARTIALLY_SUPPORTED |
| FQ03 | PARTIALLY_SUPPORTED → SUPPORTED |
| FQ04 | PARTIALLY_SUPPORTED → SUPPORTED |
| RNG03 | PARTIALLY_SUPPORTED → SUPPORTED |
| RNG04 | PARTIALLY_SUPPORTED → SUPPORTED |
| DAT03 | PARTIALLY_SUPPORTED → SUPPORTED |
| TMP02 | SUPPORTED → UNSUPPORTED |
| TMP03 | PARTIALLY_SUPPORTED → UNSUPPORTED |
| PAR01 | SUPPORTED → UNSUPPORTED |
| PAR02 | SUPPORTED → UNSUPPORTED |
| PAR03 | PARTIALLY_SUPPORTED → SUPPORTED |
| PAR04 | PARTIALLY_SUPPORTED → SUPPORTED |
| AMB01 | SUPPORTED → PARTIALLY_SUPPORTED |
| AMB05 | UNSUPPORTED → PARTIALLY_SUPPORTED |
| NEG02 | SUPPORTED → UNSUPPORTED |
| CFP01 | PARTIALLY_SUPPORTED → UNSUPPORTED |
| CFP02 | PARTIALLY_SUPPORTED → SUPPORTED |
| CFP04 | PARTIALLY_SUPPORTED → SUPPORTED |
| IRR05 | PARTIALLY_SUPPORTED → SUPPORTED |

### Holdout overlap disclosure

Two cases overlap with patterns from earlier evaluations:

- **NEG05** uses nested uncertainty about whether a replacement is approved, closely matching an earlier evaluation pattern.
- **AMB02** uses an unresolved tier pronoun with two tier-specific quantities, closely matching an earlier ambiguity pattern.

These overlaps limit the holdout's independence. The dataset is retained as authored and is not presented as an independent generalization test.

## Earlier evaluations

`adversarial_v1.json` contains 36 cases; `adversarial_v2.json` contains 50 cases. Both datasets informed development, so neither is an independent evaluation of the final implementation. Their checked-in report files are historical snapshots. Running the corresponding scripts rewrites those report files; preserve them by not rerunning those commands when the snapshots must remain unchanged.

The v1 runner reports exact case accuracy, aligned claim accuracy, claim-structure accuracy, per-verdict precision and recall, a confusion matrix, category results, and evidence exact-match results. The v2 runner reports similar verdict metrics plus evidence retrieval and evidence-state disagreements. These measurements describe behavior on those particular datasets only.

## Small development fixture

[`../examples/evaluation.json`](../examples/evaluation.json) is a small illustrative fixture for the `groundcheck-evaluate` command. Its score is not a benchmark of general accuracy.

```bash
groundcheck-evaluate examples/evaluation.json
# Or, without the installed entry point:
python -m groundcheck.evaluate examples/evaluation.json
```

## Limitations

All evaluations inherit the verifier's deterministic limits: lexical overlap and a small set of phrase rules can miss valid paraphrases, confuse related wording, or fail to resolve entities, pronouns, negation scope, and complex compound claims. Numeric, date, temporal, and qualifier comparisons cover selected patterns rather than unrestricted language. Dataset labels and evidence expectations are manually authored and may themselves be debatable. Small, familiar, or development-informed datasets cannot establish reliability on unseen customer-support policies.
