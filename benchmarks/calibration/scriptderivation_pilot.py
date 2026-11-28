#!/usr/bin/env python3
"""Isolated Python port of ScriptDerivation's resolver plus a dictionary proxy.

The committed files are obtained with `git show HEAD:<path>`; no checkout is made.
The official mwxml.zip endpoint returned HTTP 403 in this environment, so the
pilot uses Cologne's current csl-orig MW source text as an explicitly labeled
proxy. It is not asserted to equal the mutable 2020 XML artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

REPO = Path(r"C:\Users\Apoorv\AppData\Local\Temp\opencode\yajnadevam-scriptderivation-review")
HERE = Path(__file__).resolve().parent
REQUIRED = ["README.md", "scripts/prove.pl", "scripts/prove.sh", "data/testcorpus.txt", "data/aux.txt"]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_committed() -> dict[str, str]:
    hashes = {}
    for src in REQUIRED:
        data = subprocess.check_output(["git", "-C", str(REPO), "show", f"HEAD:{src}"])
        # Flatten names so Windows never sees the reserved data/aux.txt path.
        dst = HERE / ("committed_" + src.replace("/", "_"))
        dst.write_bytes(data)
        hashes[src] = sha256_bytes(data)
    return hashes


@dataclass
class Row:
    cisi: str
    inscr: str
    regex: str
    line: int


@dataclass
class Block:
    label: str
    rows: list[Row]


def parse_corpus(text: str) -> list[Block]:
    blocks: list[Block] = []
    label: str | None = None
    rows: list[Row] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        # Perl: s/(.*?)\#.*/$1/  => discard the first # and everything after it.
        line = raw.split("#", 1)[0]
        if not line.strip():
            continue
        if ":" in line:  # Perl: /^.*\:/
            if label:
                blocks.append(Block(label, rows))
            label = line
            rows = []
        else:
            fields = line.strip().split()
            if len(fields) < 2:
                raise ValueError(f"line {lineno}: expected at least 2 fields, got {fields!r}")
            # Perl list assignment leaves a missing third field undef. Interpolating
            # it later yields an empty regex (with warnings), as seen for M-955.
            rows.append(Row(fields[0], fields[1], fields[2] if len(fields) >= 3 else "", lineno))
    if label:
        blocks.append(Block(label, rows))
    return blocks


# Exact source/target alphabets from prove.sh's perl y/.../.../ command.
TRANSLIT = str.maketrans({
    "K": "k", "G": "g", "C": "c", "J": "j", "W": "w", "Q": "q",
    "T": "t", "D": "d", "P": "p", "B": "b", "w": "t", "q": "d",
    "R": "n", "Y": "n", "N": "n", "M": "n", "S": "s", "z": "s",
    "f": "r", "F": "r", "x": "r", "X": "r",
})


def normalize(word: str) -> str:
    # Exact order from prove.sh: transliteration, then A/I/U/E expansions.
    return word.translate(TRANSLIT).replace("A", "aa").replace("I", "ii").replace("U", "uu").replace("E", "ai")


def parse_aux(text: str) -> list[str]:
    words = []
    for lineno, line in enumerate(text.splitlines(), 1):
        # Perl: print $1 if /(.*?)\s+\#/
        m = re.match(r"(.*?)\s+#", line)
        if m:
            words.append(m.group(1))
    return words


def proxy_mwall(source_text: str) -> tuple[list[str], dict]:
    """Approximate prove.sh's line filters against generated MW XML.

    csl-orig stores each entry as an <L>...<LEND> block. The generated XML used
    by prove.sh places an entry's key1 and body on one line. Thus block-level
    '<ls>' tests approximate its two grep stages. This is a proxy, not a claim
    of byte-for-byte reproduction of mw.xml extraction.
    """
    lines = source_text.splitlines()
    blocks: list[str] = []
    current: list[str] | None = None
    for line in lines:
        if line.startswith("<L>"):
            if current is not None:
                raise ValueError("nested <L> in proxy source")
            current = [line]
        elif line.startswith("<LEND>"):
            if current is None:
                continue
            current.append(line)
            blocks.append("\n".join(current))
            current = None
        elif current is not None:
            current.append(line)

    stats = Counter()
    keys: list[str] = []
    for block in blocks:
        stats["source_blocks"] += 1
        header = block.splitlines()[0]
        km = re.search(r"<k1>(.*?)(?:<|$)", header)
        if not km:
            stats["blocks_without_k1"] += 1
            continue
        stats["blocks_with_k1"] += 1
        # Keep BRE semantics for the dot in the committed grep pattern.
        if re.search(r"<ls>L.</ls>", block):
            stats["L_marked_blocks_excluded"] += 1
            continue
        if "<ls>" not in block:
            stats["blocks_without_ls_excluded"] += 1
            continue
        stats["blocks_accepted"] += 1
        keys.append(km.group(1))
    stats["raw_key_occurrences"] = len(keys)
    stats["unique_raw_keys"] = len(set(keys))
    return sorted(set(keys)), dict(stats)


@dataclass
class Step:
    row_index: int
    line: int
    cisi: str
    inscr: str
    regex_original: str
    regex_effective: str
    prior_count: int
    substituted_prior_options: bool
    match_count: int
    first_10_matches: list[str]
    captures: list[str | None]
    reset_after_dead_end: bool


@dataclass
class BlockResult:
    label: str
    options: list[str]
    steps: list[Step]


def resolve(blocks: list[Block], dictionary: list[str], which: str | None = None,
            row_order_seed: int | None = None) -> tuple[list[BlockResult], dict]:
    results: list[BlockResult] = []
    stats = Counter()
    for block_index, original in enumerate(blocks):
        if which and not re.match(f"^{which}", original.label):
            continue
        rows = list(original.rows)
        if row_order_seed is not None:
            random.Random(f"{row_order_seed}:{block_index}").shuffle(rows)
        options: list[str] = []
        steps: list[Step] = []
        for row_index, row in enumerate(rows, 1):
            effective = row.regex
            substituted = False
            if options:
                optset = "(" + "|".join(options) + ")"
                # Perl: $re =~ s/\(\..*?\)/$optset/;  first such group only.
                effective, n = re.subn(r"\(\..*?\)", lambda _m: optset, effective, count=1)
                substituted = n == 1
                if not substituted:
                    stats["rows_without_substitutable_group"] += 1
            try:
                match_objects = [m for word in dictionary if (m := re.fullmatch(effective, word))]
            except re.error as exc:
                raise ValueError(f"{block.label} row {row_index}: invalid effective regex {effective!r}: {exc}") from exc
            matches = [m.group(0) for m in match_objects]
            captures = [m.group(1) if m.lastindex and m.lastindex >= 1 else None for m in match_objects]
            reset = bool(options and not matches)
            if reset:
                stats["dead_end_resets"] += 1
            if not matches:
                stats["zero_match_rows"] += 1
            stats["rows"] += 1
            steps.append(Step(
                row_index=row_index, line=row.line, cisi=row.cisi, inscr=row.inscr,
                regex_original=row.regex, regex_effective=effective,
                prior_count=len(options), substituted_prior_options=substituted,
                match_count=len(matches), first_10_matches=matches[:10], captures=captures,
                reset_after_dead_end=reset,
            ))
            # Perl takes capture $1 from every match and discards the prior set.
            options = captures
        results.append(BlockResult(original.label, options, steps))
    stats["blocks"] = len(results)
    stats["final_singletons"] = sum(len(r.options) == 1 for r in results)
    stats["final_multi"] = sum(len(r.options) > 1 for r in results)
    stats["final_zero"] = sum(len(r.options) == 0 for r in results)
    stats["max_final_options"] = max((len(r.options) for r in results), default=0)
    return results, dict(stats)


def compact_result(r: BlockResult) -> dict:
    return {
        "label": r.label,
        "option_count": len(r.options),
        "options": r.options,
        "zero_match_rows": [s.row_index for s in r.steps if s.match_count == 0],
        "dead_end_resets": [s.row_index for s in r.steps if s.reset_after_dead_end],
        "final_step": asdict(r.steps[-1]) if r.steps else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shuffle-seeds", type=int, default=0)
    args = ap.parse_args()
    hashes = extract_committed()
    corpus_text = (HERE / "committed_data_testcorpus.txt").read_text(encoding="utf-8")
    aux_text = (HERE / "committed_data_aux.txt").read_text(encoding="utf-8")
    source_path = HERE / "csl_mw_source_proxy.txt"
    if not source_path.exists():
        raise FileNotFoundError(source_path)
    source_bytes = source_path.read_bytes()
    source_text = source_bytes.decode("utf-8")
    blocks = parse_corpus(corpus_text)
    aux = parse_aux(aux_text)
    raw_keys, extraction_stats = proxy_mwall(source_text)
    mwall = sorted({normalize(w) for w in raw_keys})
    aux_norm = sorted({normalize(w) for w in aux})
    dictionary = sorted(set(mwall) | set(aux_norm))
    no_aux_dictionary = mwall

    corpus_stats = {
        "blocks": len(blocks),
        "rows": sum(len(b.rows) for b in blocks),
        "rows_with_cisi_not_dot": sum(r.cisi != "." for b in blocks for r in b.rows),
        "rows_with_inscription_not_dot": sum(r.inscr != "." for b in blocks for r in b.rows),
        "rows_with_both_identifiers_not_dot": sum(r.cisi != "." and r.inscr != "." for b in blocks for r in b.rows),
        "unique_cisi_values": sorted({r.cisi for b in blocks for r in b.rows if r.cisi != "."}),
        "rows_per_block": {b.label: len(b.rows) for b in blocks},
    }
    dictionary_stats = {
        "committed_file_sha256": hashes,
        "proxy_source": "https://raw.githubusercontent.com/sanskrit-lexicon/csl-orig/main/v02/mw/mw.txt",
        "proxy_source_bytes": len(source_bytes),
        "proxy_source_sha256": sha256_bytes(source_bytes),
        "proxy_extraction": extraction_stats,
        "normalized_mwall_unique": len(mwall),
        "aux_words": len(aux),
        "aux_normalized_unique": len(aux_norm),
        "aux_overlap_with_mwall": len(set(aux_norm) & set(mwall)),
        "aux_not_in_mwall": sorted(set(aux_norm) - set(mwall)),
        "final_dictionary_unique": len(dictionary),
    }

    baseline, baseline_stats = resolve(blocks, dictionary)
    no_aux, no_aux_stats = resolve(blocks, no_aux_dictionary)
    baseline_by_label = {r.label: r for r in baseline}
    no_aux_by_label = {r.label: r for r in no_aux}
    no_aux_changed = [label for label in baseline_by_label if baseline_by_label[label].options != no_aux_by_label[label].options]

    shuffles = []
    for seed in range(args.shuffle_seeds):
        shuffled, shuffle_stats = resolve(blocks, dictionary, row_order_seed=seed)
        changed = [r.label for r in shuffled if r.options != baseline_by_label[r.label].options]
        shuffles.append({"seed": seed, "stats": shuffle_stats, "changed_blocks": changed})

    results = {
        "environment": {
            "python": __import__("sys").version,
            "note": "Perl and Bash unavailable; this is a Python port, not an original-script execution.",
            "official_zip_attempt": "Python TLS verification failed (expired certificate); unverified request then HTTP 500; curl HEAD HTTP 403.",
        },
        "corpus": corpus_stats,
        "dictionary": dictionary_stats,
        "baseline": {
            "stats": baseline_stats,
            "results": [compact_result(r) for r in baseline],
        },
        "no_aux_ablation": {
            "stats": no_aux_stats,
            "changed_blocks": no_aux_changed,
            "results": [compact_result(r) for r in no_aux],
        },
        "row_shuffle_diagnostic": shuffles,
    }
    (HERE / "pilot_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    (HERE / "pilot_trace.jsonl").write_text(
        "".join(json.dumps({"label": r.label, **asdict(s)}, ensure_ascii=False) + "\n" for r in baseline for s in r.steps),
        encoding="utf-8",
    )
    (HERE / "mw_proxy.txt").write_text("\n".join(dictionary) + "\n", encoding="utf-8")
    (HERE / "mwall_proxy.txt").write_text("\n".join(mwall) + "\n", encoding="utf-8")
    (HERE / "mwaux_proxy.txt").write_text("\n".join(aux_norm) + "\n", encoding="utf-8")
    print(json.dumps({
        "corpus": corpus_stats,
        "dictionary_counts": {k: v for k, v in dictionary_stats.items() if isinstance(v, int)},
        "baseline_stats": baseline_stats,
        "baseline_outputs": {r.label: r.options for r in baseline},
        "no_aux_stats": no_aux_stats,
        "no_aux_changed_blocks": no_aux_changed,
        "shuffle_summary": [{"seed": s["seed"], "changed_count": len(s["changed_blocks"]), "changed_blocks": s["changed_blocks"]} for s in shuffles],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
