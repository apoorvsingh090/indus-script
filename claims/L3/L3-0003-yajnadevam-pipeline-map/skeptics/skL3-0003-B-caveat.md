# L3-0003 — independent reproduction (skeptic B)

**Verdict: REPRODUCED.** An independently written scorer reproduced every scored leaf
and all metadata of the shipped object. The shipped conclusion stands: alignment and
coverage gates pass, the predictive-gain gate fails on both splits, and `overall_pass`
is `false` (claim FAIL / not accepted).

## Method (computed before any shipped artifact was opened)

I wrote a from-scratch scorer at
`C:\Users\Apoorv\AppData\Local\Temp\opencode\l3-0003-independent-B\scorer.py`. It
imports no repository scorer, checker, or shipped result. Algorithms were implemented
from `prereg.json`, `claim.yaml`, the claim `README.md`, and the allowed L3-0002
`PIPELINE_AUDIT.md` / `score_yajnadevam_v2.py` documentation:

- **Hash verification** of all seven pinned inputs before scoring.
- **Alignment**: L3-0002 normalized tolerant alignment (ID / CISI / site-sequence
  strategies, canonical 3-digit codes, `dir.` orientation handling, conflict
  detection), with the preregistered gates.
- **Mapping resolution**: direct nonempty `xlit` wins; otherwise split `canonical`
  on `-`, reverse the component order, resolve each component recursively, and
  concatenate. Cycles/unknowns are unresolved (e.g. `999 → 999`); resolved value
  falls back to the raw `G<n>` sign.
- **Models**: train-only identity-sign bigram (alpha=0.001) and mapped-value bigram
  with value→sign inverse frequencies; canonical argmax tie-break (count desc, key asc).
- **Bootstrap**: paired, text-length weighted, B=2000, seed=260417853 (95% percentile CI).
- **Report-only**: exact-sign accuracy and normalized agreement with curated
  `sanskrit` (NFKC, alphanumeric-only).

The forbidden files (`check.py`, `how-we-built-it/score_yajnadevam_v3.py`,
`object/results.json`, `skeptics/skL3-0003-A.md`) were opened only after
`my_results.json` was written.

## Input hashes

All seven SHA-256 values matched `prereg.json`: xlits.csv, inscriptions.csv, corpus.csv,
and v1/v2 train.jsonl + test.jsonl. No hash discrepancies.

## Mapping stats

716 rows; 682 direct entries; 33 canonical-only entries resolved recursively
(17 single-component + 16 multi-component); distinct resolved values 128;
resolved collapse rate 0.820979020979021. All match the shipped mapping section.

## Independently computed results

| Metric | v1 | v2 |
|---|---|---|
| Test records | 814 | 1126 |
| Join rate | 0.9262899262899262 | 0.9298401420959147 |
| ID/CISI support rate | 0.9201474201474201 | 0.9289520426287744 |
| Conflicts | 0 | 0 |
| Joined tokens | 3128 | 5073 |
| Exact sequence match | 1.0 | 1.0 |
| Mapping coverage | 0.9997058823529412 (3399/3400) | 1.0 (5625/5625) |
| Baseline value accuracy | 0.23705882352941177 | 0.2584888888888889 |
| Candidate value accuracy | 0.17941176470588235 | 0.1872 |
| Value gain | -0.05764705882352941 | -0.07128888888888889 |
| Value 95% CI | [-0.07265446224256293, -0.04421364985163205] | [-0.08232189973614776, -0.060547219770520744] |
| Baseline sign accuracy | 0.1738235294117647 | 0.19786666666666666 |
| Candidate sign accuracy | 0.11823529411764706 | 0.12106666666666667 |
| Sign gain | -0.05558823529411765 | -0.0768 |
| Sign 95% CI | [-0.0692528735632184, -0.043243243243243246] | [-0.08625626342161775, -0.06757239899892742] |
| Reproducible / checked | 1/703 (0.001422475106685633) | 3/1042 (0.0028790786948176585) |
| Gates (alignment / coverage / gain) | True / True / False | True / True / False |

`overall_pass = false`.

## Post-computation comparison to shipped object

Flattened both outputs to scalar leaves: **87 shared leaves, 85 exact matches, 2 mismatches.**

The two mismatches are non-scored and definitional:

1. `claim`: my label string `L3-0003-inindependent-reproduction-B` vs shipped `L3-0003`
   (intentional tag on my side).
2. `mapping.composite_entries`: my independently defined stat counted only
   multi-component canonical entries (16), while the shipped field counts all
   recursive canonical-only entries (33). My `recursive_canonical_entries = 33`
   equals the shipped value exactly; 33 = 17 single-component + 16 multi-component.

Every scored leaf — all alignment figures, coverage, baseline/candidate accuracies,
value and sign gains, all CI bounds, all reproducibility figures, all three gates per
split, `overall_pass`, bootstrap seed/B/alpha, `preregistered`, and all seven input
hashes — is exactly equal. The shipped `distinct_resolved_values` (128) and
`resolved_collapse_rate` (0.820979020979021) were also independently reproduced.

## Discrepancies affecting the claim

None. The result is a full reproduction, not a failed reproduction.

## Transparency note

While searching allowed `*.md` documentation for the resolution rule, an `include`-filtered
grep surfaced a few lines of `skeptics/skL3-0003-A.md` before computation finished. Those
snippets were not used to derive or tune the scorer; all figures above were produced by
`scorer.py` from the preregistration and raw inputs, and the comparison was performed
only afterward via `compare.py`.
