# Baseline and preregistration snapshot

`prereg.json` freezes the input hashes, alignment gates, mapping-coverage gate,
model, smoothing, bootstrap seed, and predictive-gain threshold. It was committed
before the scorer was run.

The predictive baseline is the repository's identity-sign bigram with
`alpha=0.001`, refitted from each split's training file. The candidate is a
bigram over Yajnadevam's mapped values with the same alpha. Both are evaluated
on the same untouched test files and scored by mapped-value top-1 accuracy.

No validation or test outcome is used to select the candidate model.

## Amendment 1 (before accepted run)

The first execution was rejected because the two corpus exports use opposite
orientation conventions: `lipi` R/L rows must be reversed to match the
repository's corrected order. The alignment rule was corrected and the
bootstrap seed changed to `260417851`. No result from the invalid run is retained
in `object/`.
