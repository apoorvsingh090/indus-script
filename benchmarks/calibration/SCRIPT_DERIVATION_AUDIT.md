# ScriptDerivation audit

**Audit date:** 2026-11-28  
**Repository:** `C:\Users\Apoorv\AppData\Local\Temp\opencode\yajnadevam-scriptderivation-review`  
**Commit audited:** `5835e8b022106ed105e86c762fd64e1ec9875cce` (`Update README.md`, 2023-11-23)  
**Scope:** the committed `README.md`, `scripts/prove.pl`, `scripts/prove.sh`, `data/testcorpus.txt`, and `data/aux.txt`, read with `git show HEAD:<path>`. No checkout was made and no source repository was modified.

## Executive assessment

`ScriptDerivation` is a small, deterministic **human-assisted dictionary-filtering demonstration**, not an autonomous decipherment system. Its mechanical core applies a sequence of manually authored regular expressions to normalized Monier-Williams headwords plus auxiliary tokens, carries the preceding capture set into the next regex as alternatives, and emits the final capture set for each sign label.

The repository does not contain raw inscription transcriptions, a generic regex generator, a joint constraint solver over inscriptions, a held-out test set, or a correctness oracle. Sign semantics, sign grouping, regexes, row order, partial inscription references, and 36 auxiliary dictionary forms are supplied by humans. The inscription identifiers and numeric sign sequences are printed but are not used in resolution.

A temporary Python port reproduced all 32 final candidate lists from an independent upstream captured run exactly when supplied with a current Cologne dictionary proxy plus all 36 auxiliary entries. The baseline produced 31 singleton candidate sets and one two-way ambiguity (`003-d-bow: {an, da}`). Removing only the auxiliary list caused 16 sign blocks to end empty and 14 dead-end resets. This shows that the manual augmentation is materially load-bearing; it does not establish that any candidate is correct.

**L4 assessment:** the shipped demonstration is not a fair L4 calibration because its regexes and auxiliary words are manual, its labels expose proposed readings, and it has no hidden key or held-out synthetic evaluation. Section 9 specifies a preregistered hidden-key protocol that excludes hand-written key-conditioned regexes.

This report makes **no decipherment verdict**.

## 1. What the code actually does

### 1.1 `scripts/prove.sh`: dictionary preparation

The shell script performs these operations from the repository root:

1. If `mwall.txt` is absent, it downloads `mwxml.zip` from the 2020 Monier-Williams scan URL, unzips it if needed, and runs line-oriented `grep`/Perl extraction.
2. It removes lines matching GNU `grep` pattern `\<ls>L.</ls>`, keeps lines containing `<ls>`, extracts the greedy `key1` contents, then applies `sort | uniq` to create `mwall.txt`.
3. It extracts every `data/aux.txt` token preceding whitespace and `#` into `mwaux.txt`.
4. It transliterates both files with:

   ```text
   y/KGCJWQTDPBwqRYNMSzfFxX/kgcjwqtdpbtdnnnnssrrrr/
   s/A/aa/g; s/I/ii/g; s/U/uu/g; s/E/ai/g
   ```

   The exact character mapping is:

   ```text
   K→k G→g C→c J→j W→w Q→q T→t D→d P→p B→b
   w→t q→d R→n Y→n N→n M→n S→s z→s
   f→r F→r x→r X→r
   A→aa I→ii U→uu E→ai
   ```

5. It sorts and deduplicates the combined normalized words into `mw.txt`.
6. It invokes `scripts/prove.pl` with the optional argument.

Important discrepancies with the README:

- The code does not generate declined forms, conjugations, prefixes, or suffixes. The only augmentation is the 36 manually listed auxiliary tokens.
- “Unattested words” are not detected by a general test. The implementation only excludes matching `<ls>L.</ls>` lines and requires a line to contain `<ls>`.
- The XML processing is line-based, not a structured XML parse. Multiline records, markup variations, and greedy `key1` extraction can change the result.
- `mwall.txt` is never refreshed if it already exists. `mw.txt` is rebuilt only if absent or if `data/aux.txt` is newer. Changes to the extraction code, normalization, or upstream dictionary do not by themselves invalidate caches.
- The download is not checksum-pinned or version-pinned beyond a mutable `2020` path.

### 1.2 `scripts/prove.pl`: exact resolver

The resolver can be expressed by the following pseudocode; it is a close semantic port of the Perl code:

```text
read mw.txt into dictionary
parse testcorpus.txt into ordered sign blocks

for each sign block:
    options = []
    for each row in the manually supplied order:
        regex = row.regex
        if options is nonempty:
            alternatives = "(" + "|".join(options) + ")"
            regex = replace first textual match of \(\..*?\) with alternatives

        matches = every dictionary word matching ^regex$ in full
        options = capture group 1 from each matching word

    VALUES[sign label] = options

print sign labels and final option lists sorted by label
```

Specific behaviors:

- A sign block is keyed by its header string, such as `003-d-bow:`. The header is not parsed into a sign ID or a proposed phonetic value.
- The optional CLI argument is treated as a Perl regular-expression prefix. For example, `02` can select multiple `02x-...` blocks; it is not an exact sign selector.
- The nested Perl loops iterate each corpus row once; they do not implement a search over inscriptions.
- Previous options are inserted as **unescaped regex alternatives** into the first textual group beginning with `(` followed by `.`. This is not necessarily the intended capture group. The nested pattern `anan((.+)\2)` contains an inner `(.+)` that would be selected if prior options existed.
- Matching is against dictionary headwords, not raw inscription strings.
- The code takes capture `$1` from every match. It does not intersect option sets, backtrack across sign blocks, or enforce consistency between different uses of an inscription identifier.
- Only the last row's captures survive as the block result. Earlier rows influence the last row only through alternative injection.
- If a row has no matches, `options` becomes empty. A later row then starts unconstrained, so a dead end is forgotten rather than treated as a branch failure.
- The commented-out preference for `an` and the commented-out manual-selection loop are inactive. Multiple final candidates are retained.
- The first ten matches are printed for diagnostics, but all matches are retained.
- `cisi`, `inscr`, and the unused `$line` variable do not participate in matching. The numeric sign-sequence strings are display metadata only.
- There is no comparison between the output and the proposed value embedded in a sign header.

Thus the README's description of substituting a result “into the rest” is best understood as substituting it into the next regex for the **same sign**, with the dictionary—not other inscriptions—being filtered.

## 2. Manual information supplied to the method

The shipped corpus contains:

- **32 sign blocks** with human-written headers containing ordinals, proposed values, and semantic glosses.
- **83 constraint rows**: 82 have an explicit third-field regex; one is malformed and yields an empty regex in Perl.
- **54 rows** with a non-dot CISI/site reference, covering 52 distinct strings.
- **26 rows** with a non-dot inscription field; one of these is the malformed `j(..)a` field, leaving 25 ordinary numeric position strings.
- Only **26 rows** have both fields non-dot. The remaining rows are unattributed templates or partial references.
- **36 auxiliary dictionary tokens**, each with a human-written grammatical or attestation comment.

All regexes, their order, the grouping of rows under signs, the partial references, the auxiliary list, the normalization equivalences, and the semantic headers are manual inputs. The repository does not measure their information content or human authoring cost.

The headers themselves disclose proposed readings—for example, `001-an-cup:` and `020-y-grainmerchant:`. Those strings are not needed by the resolver, but their presence makes the shipped corpus unsuitable as a blind key-recovery test.

## 3. Dictionary construction and pilot proxy

The original dictionary is not committed; generated files are ignored. The official `mwxml.zip` endpoint could not be retrieved in this environment:

- Python's verified request failed because the presented certificate was expired.
- An unverified request returned HTTP 500.
- `curl` HEAD requests to the official 2020 and 2014 URLs returned HTTP 403.
- The official download page was reachable and still linked the 2020 XML artifact.

For the pilot only, I downloaded Cologne's current canonical `csl-orig` MW source text:

- URL: `https://raw.githubusercontent.com/sanskrit-lexicon/csl-orig/main/v02/mw/mw.txt`
- Size: 50,163,993 bytes
- SHA-256: `e4641dc4384de459408368a9b34b2a13c90a19b0ecd4671f92c055b7578d0129`

The harness converted `<L>...<LEND>` source blocks into a proxy for the shell script's line filters, applied the exact transliteration, and added the 36 auxiliary forms. Proxy counts were:

- 286,525 source blocks.
- 185,606 blocks accepted by the proxy `<ls>`/`L.` filters.
- 133,683 unique raw keys before normalization.
- 131,661 unique normalized dictionary keys.
- 36 unique normalized auxiliary tokens; 4 already occurred in the proxy dictionary and 32 were new.
- 131,693 unique final proxy dictionary entries.

These counts describe the **current-source proxy**, not a verified reproduction of the unavailable 2020 `mw.xml`. The proxy is nevertheless useful because its final resolver outputs matched the independent upstream captured run exactly.

## 4. Pilot implementation and results

### 4.1 Method

Because Perl and Bash are unavailable on this Windows host, I implemented a standard-library Python port in:

`C:\Users\Apoorv\AppData\Local\Temp\opencode\script_derivation_audit_pilot\pilot.py`

The harness:

- re-extracted all five committed inputs using `git show`, flattening filenames so Windows never encountered the reserved `data/aux.txt` path;
- preserved Perl's missing-field behavior for the malformed row;
- applied the exact transliteration and sequential alternative-injection algorithm;
- recorded every effective regex, prior-option count, match count, first ten matches, captures, and dead-end reset;
- ran the shipped corpus with the proxy dictionary plus auxiliary forms;
- ran a no-auxiliary ablation;
- ran three deterministic row-order shuffles as a diagnostic, not as an inferential experiment.

### 4.2 Baseline output

The baseline processed 32 blocks and 83 rows. There was one zero-match row, the malformed first row of `023-as-spider:`. No baseline row reset a previously nonempty option set. Final results were 31 singletons, one two-way ambiguity, and no empty blocks.

| Sign header | Final candidate set |
|---|---|
| `001-an-cup:` | `an` |
| `002-a-stick:` | `a` |
| `003-d-bow:` | `an`, `da` |
| `004-a-man:` | `a` |
| `005-i-grain:` | `ii` |
| `006-d-bow:` | `d` |
| `007-t-warrior:` | `ta` |
| `008-s-seed:` | `s` |
| `009-n-stalk:` | `n` |
| `010-ii-long-i:` | `ii` |
| `011-j-rain:` | `ja` |
| `012-r-chariot:` | `r` |
| `013-r-ratharvi:` | `ra` |
| `014-c-four:` | `ca` |
| `015-a-horn:` | `a` |
| `016-m-fish:` | `ma` |
| `017-v-two:` | `va` |
| `018-r-chariotwheel:` | `r` |
| `019-b-betelleaf:` | `b` |
| `020-y-grainmerchant:` | `ya` |
| `021-a-hornedman:` | `a` |
| `022-n-arrow:` | `n` |
| `023-as-spider:` | `as` |
| `024-ama-fishroof:` | `ama` |
| `025-n-reed:` | `na` |
| `026-n-boat:` | `n` |
| `027-t-rake:` | `t` |
| `028-s-ladder:` | `sa` |
| `029-k-dice:` | `ka` |
| `030-a-curve:` | `aa` |
| `031-a-curvebold:` | `a` |
| `032-a-curvedouble:` | `a` |

All 32 lists were identical to the summary lines in the upstream captured run posted in `yajnadevam/ScriptDerivation` issue #3 on 2026-09-17. This is a useful implementation cross-check, not independent linguistic validation.

### 4.3 Shipped data defect

`data/testcorpus.txt:81` contains only:

```text
    M-955   j(..)a
```

Perl list assignment therefore sets `cisi=M-955`, `inscr=j(..)a`, and leaves `regex` undefined. Interpolation produces an empty regex; `^$` matches no nonempty dictionary entry. The block continues with its next rows unconstrained. The upstream captured run shows the same blank `REGEX` and zero matches. A strict parser or a future port could fail here unless this behavior is deliberately preserved.

### 4.4 No-auxiliary ablation

Removing only the 36 manual auxiliary tokens, while keeping the same proxy dictionary and corpus, produced:

- 19 zero-match rows.
- 14 dead-end resets after a previously nonempty option set.
- 14 final singleton blocks.
- 2 final multi-option blocks.
- 16 final empty blocks.
- A maximum of 112 final candidates for one sign.

Nineteen blocks changed their final option set. For example, `001-an-cup:` changed from `{an}` to 112 candidates because its first row failed and its second row then ran without the intended auxiliary form. `003-d-bow:` changed from `{an, da}` to `{da}`. A singleton produced after ablation is not evidence of correctness; it only shows that dictionary contents and reset behavior can turn ambiguity into apparent uniqueness.

The 16 final-empty blocks were:

```text
002, 004, 005, 006, 007, 010, 011, 012,
014, 015, 016, 020, 022, 025, 026, 031
```

### 4.5 Row-order diagnostic

Three deterministic shuffles each changed one block's final result:

- Seed 0 changed `030-a-curve:` and left one final-empty block overall.
- Seed 1 changed `023-as-spider:` and raised the overall maximum final set to 75 candidates.
- Seed 2 changed `023-as-spider:` and left one final-empty block overall.

This is a small diagnostic, but it establishes that the manually chosen row order is part of the method's information supply. The algorithm is not order-invariant.

### 4.6 Search growth

The baseline's largest prior option set was 1,254 candidates. Injecting it produced a 10,443-character regex for `013-r-ratharvi:`. Other large intermediate sets included 961, 773, and 592 candidates. Each row still scans the dictionary. The implementation can therefore show substantial candidate and regex growth; the README's “essentially linear” characterization is not a demonstrated complexity result.

## 5. Reproducibility limits

1. **Unpinned external dictionary.** The generated dictionary is ignored, the URL is mutable, and no checksum or edition identifier is recorded.
2. **Cache behavior.** Existing `mwall.txt` can silently preserve stale extraction results; `mw.txt` does not track all build-input changes.
3. **Platform dependencies.** The original requires Bash, curl, unzip, GNU-style grep/sort, Perl, `List::Util`, and `Class::Struct`. It assumes the repository root as the current directory.
4. **Regex-dialect dependence.** Perl and Python regex semantics differ at the margins. The shipped patterns and normalized ASCII-like entries behaved equivalently in this pilot, but that is not a general compatibility guarantee.
5. **Locale and ordering.** `sort | uniq` ordering can depend on locale. Candidate order is inherited from dictionary order, and row order is semantically significant.
6. **No structured XML parsing.** The dictionary filter is sensitive to line layout and markup rather than XML record structure.
7. **No error policy.** Missing fields become undefined values; zero matches silently clear constraints; shell failures are not guarded by `set -e`.
8. **No held-out evaluation.** The same hand-authored corpus is used to derive and display candidates. There is no train/test split, blind key, or external ground truth in the repository.
9. **No raw epigraphic verification.** The repository does not provide the inscription text needed to independently check that a regex correctly abstracts an inscription, sandhi, word division, or sign classification.
10. **No unicity-distance analysis.** The README invokes information theory, but the code neither computes nor tests unicity distance, entropy, or the claimed impossibility of alternative values.

## 6. Mechanical versus human-authored components

| Component | Mechanical | Human-authored or external |
|---|---|---|
| Download, unzip, line filters, sort | Fixed shell commands | Choice of source, filters, and normalization |
| Transliteration | Fixed character substitutions | Linguistic equivalence decisions |
| Corpus parsing | Fixed Perl parser | 32 sign groupings and 83 rows |
| Regex construction | None | All nonempty regexes and their order |
| Inscription abstraction | None | Site references, numeric patterns, and unattributed templates |
| Auxiliary augmentation | Fixed extraction/normalization | 36 forms and their comments |
| Candidate filtering | Regex scan and capture extraction | Dictionary coverage and prior constraints |
| Ambiguity handling | Retain all final candidates | Manual checking described in README but not implemented |
| Correctness assessment | None | No independent ground truth or held-out test |

The core is mechanically repeatable **conditional on its manual inputs and an identical dictionary snapshot**. It is not mechanically derived from raw inscriptions alone.

## 7. What the pilot establishes—and what it does not

The pilot establishes that:

- the committed resolver is small and reproducible in a second language;
- the Python port matches an independent captured output on all 32 final lists;
- the malformed row and silent dead-end reset are real behaviors;
- auxiliary dictionary content and row order materially affect results;
- candidate sets can become large before later rows narrow them.

The pilot does not establish that:

- the regexes are correct abstractions of real inscriptions;
- the proposed sign classifications are correct;
- singleton candidates are true readings;
- the method generalizes to unseen inscriptions or another script;
- the repository's broader decipherment claims are correct or incorrect.

## 8. Fairness requirements for any L4 claim

A fair calibration should separate three things that the current repository combines:

1. **Mechanical solver capability:** inference from ciphertext and a public language model.
2. **Human-supplied linguistic information:** regexes, auxiliary words, semantic labels, and row selection.
3. **Independent validation:** performance on hidden keys and held-out data.

A score obtained with hand-written regexes must be reported as human-assisted performance. It must not be presented as autonomous key recovery. Uniqueness alone is also insufficient: dictionary omissions, resets, and constraint order can all create or remove singleton outputs.

## 9. Preregistered hidden-key/synthetic L4 calibration

### 9.1 Operational definition

For this proposal, **L4** means: recover an unknown one-to-one mapping from opaque ciphertext symbols to a fixed token alphabet, then decode held-out synthetic inscriptions, with the key generated and sealed by an independent evaluator. This is a controlled substitution benchmark, not a claim about the historical script.

### 9.2 Freeze before key generation

Publish and hash the following before creating any evaluation key:

- A 32-symbol inventory with opaque, randomly ordered identifiers and no semantic labels.
- A 32-token alphabet with a public tokenizer.
- A versioned dictionary snapshot and SHA-256; split lexemes into disjoint training and test pools.
- The plaintext/ciphertext generator, including word-boundary rules and inscription-length distribution.
- Training sizes, number of seeds, test sizes, compute limits, metrics, baselines, and pass rule.
- A development-key set separate from the sealed evaluation set.

Do not use any shipped `testcorpus.txt` regex, auxiliary list, or semantic header in calibration generation or scoring.

### 9.3 Key sealing and data generation

For each evaluation seed:

1. Generate a random bijection from tokens to symbols using an OS cryptographic random source.
2. Commit `SHA256(canonical_key_json)` before the solver runs. The evaluator retains the key and plaintext.
3. Sample training inscriptions only from the training lexeme pool and encode every token through the hidden bijection.
4. Give the solver only opaque ciphertext symbols, explicit word boundaries, the public training dictionary, and the preregistered compute budget.
5. Lock the solver's full or partial mapping and per-sign confidences before revealing the key or test ciphertext.
6. Decode a disjoint held-out test set only after the lock.

Use, for example, 50 sealed seeds at each of four training sizes (100, 300, 1,000, and 3,000 training word tokens), with 1,000 held-out words per seed. These values are a concrete starting protocol and should be frozen, not tuned after seeing evaluation results.

### 9.4 No-leak controls

- **No hand-written regex channel.** The solver receives raw ciphertext, not human-authored plaintext regexes.
- Generic length, repetition, or word-boundary features may be computed mechanically from ciphertext only. They must not contain decoded token strings.
- Prohibit auxiliary lexemes selected using the hidden key or test plaintext. Any allowed addition must be fixed in the public protocol before key generation.
- Prohibit semantic sign names, site labels that reveal readings, and test-set access.
- Require the solver to emit its key commitment and output hash before evaluator reveal.
- Log all human interventions. Report their count and information budget separately.
- A ScriptDerivation-style adapter is eligible only if its constraints are generated by a fixed ciphertext-only procedure. Reusing the shipped regexes would invalidate the autonomous L4 track.

### 9.5 Baselines and metrics

Preregister these baselines:

- Uniform random mapping.
- Unigram/frequency mapping.
- A generic substitution solver with no human-authored regexes.

Report per seed:

- Exact whole-key recovery rate.
- Per-sign mapping accuracy.
- Held-out token accuracy and exact word accuracy.
- Coverage/abstention rate.
- Confidence calibration (Brier score and expected calibration error).
- Runtime and peak memory.
- Number and type of human-supplied constraints.

Use paired per-seed comparisons and bootstrap confidence intervals. Do not treat individual signs as independent replicates.

### 9.6 Example pass rule to freeze in advance

A defensible starting rule is:

- At 1,000 training tokens, exact-key recovery in at least 45 of 50 sealed seeds.
- Held-out exact word accuracy of at least 80% at that setting.
- A paired improvement of at least 20 percentage points over the strongest preregistered generic baseline, with a 95% bootstrap interval excluding zero.
- No undisclosed human hints and complete output/key commitments for every scored seed.

These thresholds are policy choices, not facts established by this audit. They must be ratified before evaluation keys are generated.

### 9.7 Interpretation limit

Passing would show that a method can solve a controlled substitution task with explicit token boundaries and a fixed dictionary. It would not validate real sign segmentation, polyvalence, sandhi, missing dictionary coverage, semantic interpretation, or any historical decipherment claim. Failing would show failure under this protocol, not impossibility for every possible method or information setting.

## 10. Artifacts and verification

Report:

`C:\Users\Apoorv\AppData\Local\Temp\opencode\SCRIPT_DERIVATION_AUDIT.md`

Pilot artifacts:

- `C:\Users\Apoorv\AppData\Local\Temp\opencode\script_derivation_audit_pilot\pilot.py`
- `...\pilot_results.json`
- `...\pilot_trace.jsonl`
- `...\mw_proxy.txt`
- `...\csl_mw_source_proxy.txt`
- `...\upstream_issue_3_body.txt`

Verification performed:

- `pilot_results.json` parsed successfully.
- Baseline result count: **32 sign blocks**.
- Trace count: **83 rows across 32 labels**.
- Auxiliary input count: **36 entries**.
- Row-shuffle diagnostics: **3 seeds**.
- Baseline total final candidates: **33**.
- No-auxiliary total final candidates: **128**.
- Pilot script SHA-256: `fa2e181c5f011f6ba8d3fe873527387956d81dff15600f3a66e06094a1f52906`.
- Results JSON SHA-256: `a59af9d8506467efff3da037210f6ee8083b321e02defe9bdb86fe2b281114ab`.

Committed input hashes, computed directly from `git show` bytes:

| Path | SHA-256 |
|---|---|
| `README.md` | `de9936b85fb72087c0f0cf462fc732f1148e57d9e279a8f77295af15cdc6e81f` |
| `scripts/prove.pl` | `d65c1f2b77d6a9b453274a2ce79c69dd87b0e1f8f7d02437950ce95ef826443d` |
| `scripts/prove.sh` | `88ea52ee1276c8616f4be1bd7d27f483e57802f75221ed12e6159908c874d766` |
| `data/testcorpus.txt` | `896cb303dea81ec159b7d3b6062fe74bd6b96c334200b3ffb8fba41957420641` |
| `data/aux.txt` | `64cdc64b89c340b56f68e3c87dfe5cc8e0c2b3a10307c9061bb4f2032e0d0b24` |

**Unreadable/unavailable:** none of the five requested committed files. The original external `mwxml.zip` was unavailable; the current Cologne source proxy and its limitations are documented above. No claim in this report depends on treating that proxy as the exact 2020 XML artifact.
