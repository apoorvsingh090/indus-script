# L3-0001 — Yajnadevam published mapping vs held-out splits

**Status:** draft; preregistered before the first scored run.

## Question

Does Yajnadevam's published sign-to-value map add held-out predictive value over
the repository's identity-sign bigram when used as a fixed representation?

This is **not** a rerun of `ScriptDerivation`, and it is not a claim that the
Indus script is deciphered. It tests the published `xlits.csv` mapping from
`yajnadevam/lipi` as a fixed transformation of the repository's G-coded corpus.

## Method

1. Verify all pinned SHA256 inputs.
2. Join test records to `lipi/inscriptions.csv` by `S<n>` id and site.
3. Apply the aligned reading-order convention (reverse `lipi` R/L rows, keep
   L/R rows) and require exact sign-sequence agreement. Cross-scheme comparison
   is invalid if this fails.
4. Map each `G<n>` sign to the numeric code in `xlits.csv`, using the direct
   value or the declared canonical fallback. Unmapped signs retain their `G<n>`
   identity and count against coverage.
5. Fit a value bigram on training records only. Inverse value-to-sign frequencies
   are also estimated on training records only.
6. Compare mapped-value accuracy against the identity-sign bigram baseline on
   each fixed test split, using a paired text-length-weighted bootstrap.

## Frozen gate

See `baseline_snapshot/prereg.json`. In summary:

- input hashes match;
- alignment joins at least 80% of test records, with at least 99% exact sequence
  agreement and at least 1,000 joined tokens per split;
- mapping coverage is at least 98% of test tokens per split;
- mapped-value accuracy beats baseline by more than 0.01 with bootstrap 95% CI
  lower bound above zero on **both** v1 and v2.

Mapping collapse, exact-sign accuracy, and agreement with Yajnadevam's published
transliterations are reported but do not gate.

## Interpretation limit

Yajnadevam's key may have been derived using the full corpus. Therefore a pass
would show predictive utility of the fixed map, not independent validation of
the key. A failure would reject this preregistered mapped-bigram use, not every
possible reading or every possible use of Sanskrit.
