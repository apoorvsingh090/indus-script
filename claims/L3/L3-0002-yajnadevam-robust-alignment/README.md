# L3-0002 — Yajnadevam mapping with robust alignment

**Status:** under skeptic review; preregistered before the first scored run.
The result is **FAIL**, specifically for the mapped-bigram use.

## Why this exists

L3-0001 used a strict join and compared unpadded `G33`-style codes with
three-digit CSV codes. This follow-up normalizes codes and handles damaged or
alternative notation before retesting the same fixed mapping.

## Method

1. Verify pinned input hashes.
2. Normalize `G<n>` to a zero-padded three-digit numeric code.
3. Parse `lipi` sign strings by expanding slash alternatives and stripping
   damage markers.
4. Orient known directions using the aligned convention; try both directions
   only when the source direction is unknown.
5. Match by S-id+site, then CISI+site, then unique site+oriented-sequence.
6. Require unique matches, report conflicts, and measure ID/CISI support.
7. Retest the mapped-value bigram against the identity-sign bigram on the same
   untouched v1/v2 test splits.

## Frozen gate

- input hashes match;
- at least 90% of test records join per split;
- at least 85% are supported by ID or CISI;
- conflicts at most 1%;
- at least 2,500 joined tokens per split;
- exact sequence agreement among joined rows is 100%;
- mapping coverage at least 98%;
- mapped-value accuracy gain exceeds 0.01 with bootstrap 95% CI lower bound
  above zero on both splits.

## Result

- **v1:** 754/814 records joined (92.63%); 92.01% ID-supported; zero
  conflicts; 3,128 joined tokens. Coverage 98.35%. Mapped-value accuracy
  0.1794 vs baseline 0.2371; gain -0.0576, 95% CI [-0.0710, -0.0430].
- **v2:** 1,047/1,126 records joined (92.98%); 92.90% ID-supported; zero
  conflicts; 5,073 joined tokens. Coverage 97.12%. Mapped-value accuracy
  0.1876 vs baseline 0.2585; gain -0.0709, 95% CI [-0.0818, -0.0598].
- Published-transliteration exact normalized reproduction was 1/703 and 3/1042.

Alignment is no longer the limiting factor. The fixed mapped-bigram candidate
underperforms the identity-sign baseline by a wide, bootstrap-negative margin.

## Pipeline audit

See [`PIPELINE_AUDIT.md`](PIPELINE_AUDIT.md). The direct/fallback map is not the
full UI transliterator, and the curated `sanskrit` field is generated separately.
The exact-normalized reproduction number is therefore descriptive only, not a
valid pipeline-fidelity gate.

## Interpretation limit

The published key may be corpus-derived. A pass would therefore be diagnostic,
not independent proof. A clean predictive failure after alignment passes would
reject this mapped-bigram use, not every possible decipherment claim.
