# Yajnadevam pipeline audit

Pinned source: `yajnadevam/lipi@fc8813a52e183d19c441631dc26c33a4dccbea39`.

## Findings

1. **`xlits.csv` is not a simple final sign-to-string table.**
   - `src/pages/index.vue` builds `xlitmap` from the CSV.
   - `mkregex()` resolves empty/composite canonical entries by concatenating
     component sign values in reverse canonical order.
   - Direct nonempty `xlit` values take precedence over composed canonical values.

2. **The mechanical transliterator is `xlitize()`, not direct concatenation.**
   - It extracts numeric signs and reverses their order.
   - It inserts default `a` vowels between signs under explicit conditions.
   - It appends a final `a` unless the string ends in `i`, `u`, `an`, or `as`.
   - Its primary outputs are `description` and `regex`; the UI displays the
     curated `sanskrit` field when one exists.

3. **`inscriptions.csv` `sanskrit` is a separate curated SLP1 field.**
   - The UI stores it as `sanskritSlp1`.
   - It renders Devanagari/IAST from that field and can optionally apply a
     sandhi engine.
   - It does not regenerate `sanskrit` from `xlits.csv`.

## Consequence for L3-0001 / L3-0002

The preregistered exact-normalized comparison between a direct/fallback map and
the curated `sanskrit` field is **not a valid pipeline-reproduction test**. The
near-zero exact-match rate is therefore expected and must not be interpreted as
evidence that the map is wrong.

The mapped-bigram experiment remains a valid test of one specific use: treating
the direct/fallback map as a fixed representation. It does not test Yajnadevam's
full transliteration or derivation pipeline.

## Post-hoc diagnostic

`how-we-built-it/audit_pipeline.py` ports the canonical resolution and `xlitize`
default-vowel/order logic. On the aligned rows with curated transliterations:

- v1: 1/703 exact normalized matches; mean sequence similarity 0.294.
- v2: 1/1042 exact normalized matches; mean sequence similarity 0.351.

The mechanical output is therefore not the curated `sanskrit` field. This is
consistent with the code path: curated SLP1 is stored separately and may be
rendered with optional sandhi.

## Next experiment

Implement `mkregex()` and `xlitize()` faithfully, compare their mechanical output
with the curated field as a diagnostic, and evaluate sandhi separately. A new
claim should preregister that pipeline before scoring it.
