# calibration/ — L4 gate

Synthetic Indus-sized scripts from known languages + hidden-key runs on known
scripts (Linear B, Ugaritic, proto-Elamite via CDLI). Publishes the minimum data
size at which each method recovers the key. No L3 from an uncalibrated method.

## ScriptDerivation audit

[`SCRIPT_DERIVATION_AUDIT.md`](SCRIPT_DERIVATION_AUDIT.md) audits
`yajnadevam/ScriptDerivation` as a human-assisted regex/dictionary filter and
specifies a no-leak hidden-key L4 protocol. The local Python pilot and its result
object are included as `scriptderivation_pilot.py` and
`scriptderivation_pilot_results.json`; the pilot expects a local clone of the
upstream repository and the documented Cologne dictionary proxy.
