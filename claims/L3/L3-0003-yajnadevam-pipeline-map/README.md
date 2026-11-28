# L3-0003 — Yajnadevam canonical-composite map

**Status:** draft; preregistered before the first scored run.

## Question

Does resolving `xlits.csv` the way `lipi`'s `mkregex()` does—direct value first,
otherwise reverse-concatenated canonical components—improve held-out prediction
over the identity-sign baseline?

## Scope

This is a per-sign mapping test. It does not model `xlitize()`'s inscription-level
default-vowel insertion, sandhi, or the full `ScriptDerivation` procedure.

## Frozen gate

- L3-0002 alignment gates pass on both splits;
- resolved mapping coverage is at least 98% per split;
- mapped-value accuracy gain exceeds 0.01 with bootstrap 95% CI lower bound
  above zero on both v1 and v2.
