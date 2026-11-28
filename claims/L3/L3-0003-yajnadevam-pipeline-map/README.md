# L3-0003 — Yajnadevam canonical-composite map

**Status:** under skeptic review; preregistered before the first scored run.
The result is **FAIL** for the canonical-composite mapped-bigram use.

## Question

Does resolving `xlits.csv` the way `lipi`'s `mkregex()` does—direct value first,
otherwise reverse-concatenated canonical components—improve held-out prediction
over the identity-sign baseline?

## Scope

This is a per-sign mapping test. It does not model `xlitize()`'s inscription-level
default-vowel insertion, sandhi, or the full `ScriptDerivation` procedure.

## Result

- **v1:** alignment 92.63%; coverage 99.97%; mapped-value accuracy 0.1794 vs
  baseline 0.2371; gain -0.0576, 95% CI [-0.0727, -0.0442].
- **v2:** alignment 92.98%; coverage 100.00%; mapped-value accuracy 0.1872 vs
  baseline 0.2585; gain -0.0713, 95% CI [-0.0823, -0.0605].
- Exact-sign accuracy is also lower by 0.0556 and 0.0768.

Coverage and composite resolution are not the limiting factors. The resolved
map still underperforms the identity-sign baseline by a wide, bootstrap-negative
margin.

## Frozen gate

- L3-0002 alignment gates pass on both splits;
- resolved mapping coverage is at least 98% per split;
- mapped-value accuracy gain exceeds 0.01 with bootstrap 95% CI lower bound
  above zero on both v1 and v2.
