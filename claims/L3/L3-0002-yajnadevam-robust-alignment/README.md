# L3-0002 — Yajnadevam mapping with robust alignment

**Status:** draft; preregistered before the first scored run.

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

## Interpretation limit

The published key may be corpus-derived. A pass would therefore be diagnostic,
not independent proof. A clean predictive failure after alignment passes would
reject this mapped-bigram use, not every possible decipherment claim.
