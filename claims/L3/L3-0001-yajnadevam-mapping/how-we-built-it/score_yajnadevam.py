#!/usr/bin/env python3
"""Preregistered L3-0001 scorer for Yajnadevam's published mapping.

The candidate is a mapped-value bigram. The baseline is the repository's
identity-sign bigram. Both use alpha=0.001 and are fit on training records only.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "benchmarks" / "baselines"))
from models import Bigram, load_split, paired_bootstrap_ci  # noqa: E402

YAJNA_HASHES = {
    "xlits.csv": "9beba97345ded4ccc17aa5a184f29473f24bcac3f8db713b7e6696ad5ce03825",
    "inscriptions.csv": "b8dcb325a2e2cd3cde12ac12e7a418b0348e45713c9ee28aad81b645d2ac5ee4",
}
SPLIT_HASHES = {
    "v1": {
        "train.jsonl": "a3f48438296033f32f117b4398de91dcedd6c2bd2a6a955b9adf6ebb9476ccb2",
        "test.jsonl": "1c2637e229fef91359b4f942b3acf772cc98c0057844a33e279e4b43cbc162b9",
    },
    "v2": {
        "train.jsonl": "58a96555ee35b581878e5357d6eae8dcda82650daf80a997aff97d159c544d4a",
        "test.jsonl": "8afe200b653da9e0863ad53e1d5dad008b6242a3a3ddb347ae28b0e3f91922f4",
    },
}
ALPHA = 0.001
BOOT_SEED = 260417851
BOOT_B = 2000


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def norm_code(value):
    value = (value or "").strip()
    return value.zfill(3) if value.isdigit() else value


class Mapping:
    def __init__(self, path):
        direct = {}
        rows = []
        with open(path, encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                sign = norm_code(row.get("sign"))
                value = (row.get("xlit") or "").strip()
                canonical = norm_code(row.get("canonical"))
                rows.append((sign, value, canonical))
                if sign and value:
                    if sign in direct and direct[sign] != value:
                        raise ValueError(f"conflicting direct mapping for {sign}")
                    direct[sign] = value
        fallback = {}
        for sign, value, canonical in rows:
            if sign and canonical in direct:
                fallback[sign] = direct[canonical]
        self.direct = direct
        self.fallback = fallback

    def code(self, sign):
        if not sign.startswith("G") or not sign[1:].isdigit():
            raise ValueError(f"non-G sign in split: {sign}")
        return sign[1:].zfill(3)

    def value(self, sign):
        code = self.code(sign)
        return self.direct.get(code) or self.fallback.get(code) or sign

    def covered(self, sign):
        code = self.code(sign)
        return code in self.direct or code in self.fallback

    def stats(self):
        values = set(self.direct.values())
        return {
            "direct_entries": len(self.direct),
            "canonical_fallback_entries": len(set(self.fallback) - set(self.direct)),
            "distinct_direct_values": len(values),
            "direct_collapse_rate": 1.0 - len(values) / max(len(self.direct), 1),
        }


def parse_lipi_text(value):
    text = (value or "").strip()
    if not text:
        return None
    text = text.lstrip("+]").rstrip("+")
    parts = text.split("-")
    if parts and all(re.fullmatch(r"\d{3}", part) for part in parts):
        return parts
    return None


def orient(codes, direction):
    # The lipi CSV stores text in the opposite orientation convention from the
    # joyboseroy conversion used by indus-script: lipi R/L must be reversed to
    # match the repository's corrected order, while lipi L/R is already aligned.
    d = (direction or "").replace(" ", "").upper()
    if d in {"R/L", "RL", "R-L"}:
        return list(reversed(codes))
    if d in {"L/R", "LR", "L-R"}:
        return list(codes)
    return None


def load_lipi(path):
    by_id = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            ident = (row.get("id") or "").strip()
            if "." not in ident:
                continue
            prefix = ident.split(".", 1)[0]
            if prefix.isdigit():
                by_id[f"S{prefix}"].append(row)
    return by_id


def align(records, lipi):
    joined = {}
    missing = ambiguous = unparseable = duplicate_matches = 0
    for rec in records:
        candidates = lipi.get(rec["id"], [])
        matches = []
        for row in candidates:
            if (row.get("site") or "").strip().casefold() != (rec.get("site") or "").strip().casefold():
                continue
            codes = parse_lipi_text(row.get("text"))
            if codes is None:
                unparseable += 1
                continue
            codes = orient(codes, row.get("dir."))
            if codes is None:
                unparseable += 1
                continue
            if [f"G{int(code)}" for code in codes] == rec["signs"]:
                matches.append(row)
        if len(matches) == 1:
            joined[rec["id"]] = matches[0]
        elif len(matches) > 1:
            sequences = {tuple(parse_lipi_text(row.get("text")) or []) for row in matches}
            if len(sequences) == 1:
                joined[rec["id"]] = matches[0]
                duplicate_matches += len(matches) - 1
            else:
                ambiguous += 1
        else:
            missing += 1
    tokens = sum(len(rec["signs"]) for rec in records if rec["id"] in joined)
    return joined, {
        "test_records": len(records),
        "joined_records": len(joined),
        "join_rate": len(joined) / max(len(records), 1),
        "missing_records": missing,
        "ambiguous_records": ambiguous,
        "unparseable_candidate_rows": unparseable,
        "duplicate_matches_collapsed": duplicate_matches,
        "joined_tokens": tokens,
        "exact_sequence_match_rate": 1.0 if joined else 0.0,
    }


def normalize(value):
    value = unicodedata.normalize("NFKC", value or "")
    return "".join(ch for ch in value if ch.isalnum())


def reproducibility(records, joined, mapping):
    checked = exact = 0
    for rec in records:
        row = joined.get(rec["id"])
        if row is None:
            continue
        published = (row.get("sanskrit") or "").strip()
        if not published:
            continue
        checked += 1
        mapped = "".join(mapping.value(sign) for sign in rec["signs"])
        if normalize(mapped) == normalize(published):
            exact += 1
    return {
        "rows_with_published_transliteration": checked,
        "exact_normalized_matches": exact,
        "exact_normalized_match_rate": exact / max(checked, 1),
    }


class MappedBigram:
    def __init__(self, mapping, fallback, alpha=ALPHA):
        self.mapping = mapping
        self.fallback = fallback
        self.alpha = alpha

    def fit(self, records):
        self.uni = Counter()
        self.bi = defaultdict(Counter)
        self.inverse = defaultdict(Counter)
        for rec in records:
            values = [self.mapping.value(sign) for sign in rec["signs"]]
            for sign, value in zip(rec["signs"], values):
                self.uni[value] += 1
                self.inverse[value][sign] += 1
            for a, b in zip(values, values[1:]):
                self.bi[a][b] += 1
        self.vocab = set(self.uni)
        self.top = self._argmax(self.uni)

    @staticmethod
    def _argmax(counter):
        return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    def predict_value(self, prefix):
        if not prefix:
            return self.top
        previous = self.mapping.value(prefix[-1])
        if previous in self.bi and self.bi[previous]:
            return self._argmax(self.bi[previous])
        return self.top

    def predict_sign(self, prefix, pos, length):
        value = self.predict_value(prefix)
        if value in self.inverse and self.inverse[value]:
            return self._argmax(self.inverse[value])
        return self.fallback.predict(prefix, pos, length)


def evaluate(baseline, candidate, mapping, records):
    base_value_per, cand_value_per = [], []
    base_sign_per, cand_sign_per = [], []
    weights = [len(rec["signs"]) for rec in records]
    totals = Counter()
    for rec in records:
        signs = rec["signs"]
        counts = Counter()
        for i, true_sign in enumerate(signs):
            prefix = signs[:i]
            base_sign = baseline.predict(prefix, i, len(signs))
            cand_sign = candidate.predict_sign(prefix, i, len(signs))
            true_value = mapping.value(true_sign)
            counts["n"] += 1
            counts["base_value"] += mapping.value(base_sign) == true_value
            counts["cand_value"] += mapping.value(cand_sign) == true_value
            counts["base_sign"] += base_sign == true_sign
            counts["cand_sign"] += cand_sign == true_sign
        base_value_per.append(counts["base_value"] / counts["n"])
        cand_value_per.append(counts["cand_value"] / counts["n"])
        base_sign_per.append(counts["base_sign"] / counts["n"])
        cand_sign_per.append(counts["cand_sign"] / counts["n"])
        totals.update(counts)
    n = totals["n"]
    vlo, vhi, vdiff = paired_bootstrap_ci(
        cand_value_per, base_value_per, weights, seed=BOOT_SEED, b=BOOT_B
    )
    slo, shi, sdiff = paired_bootstrap_ci(
        cand_sign_per, base_sign_per, weights, seed=BOOT_SEED, b=BOOT_B
    )
    return {
        "tokens": n,
        "baseline_value_accuracy": totals["base_value"] / n,
        "candidate_value_accuracy": totals["cand_value"] / n,
        "value_gain": vdiff,
        "value_ci95": [vlo, vhi],
        "baseline_sign_accuracy": totals["base_sign"] / n,
        "candidate_sign_accuracy": totals["cand_sign"] / n,
        "sign_gain": sdiff,
        "sign_ci95": [slo, shi],
        "alpha": ALPHA,
        "bootstrap_seed": BOOT_SEED,
        "bootstrap_B": BOOT_B,
    }


def run(repo_root, yajna_dir):
    repo_root = Path(repo_root)
    yajna_dir = Path(yajna_dir)
    input_hashes = {}
    for name, expected in YAJNA_HASHES.items():
        path = yajna_dir / name
        actual = sha256(path)
        input_hashes[f"yajnadevam/{name}"] = actual
        if actual != expected:
            raise ValueError(f"hash mismatch for {path}: {actual} != {expected}")
    for version, files in SPLIT_HASHES.items():
        for name, expected in files.items():
            path = repo_root / "benchmarks" / "splits" / version / name
            actual = sha256(path)
            input_hashes[f"splits/{version}/{name}"] = actual
            if actual != expected:
                raise ValueError(f"hash mismatch for {path}: {actual} != {expected}")

    mapping = Mapping(yajna_dir / "xlits.csv")
    lipi = load_lipi(yajna_dir / "inscriptions.csv")
    splits = {}
    for version in ("v1", "v2"):
        split_dir = repo_root / "benchmarks" / "splits" / version
        train = load_split(split_dir / "train.jsonl")
        test = load_split(split_dir / "test.jsonl")
        joined, alignment = align(test, lipi)
        coverage = sum(mapping.covered(sign) for rec in test for sign in rec["signs"])
        tokens = sum(len(rec["signs"]) for rec in test)
        baseline = Bigram(alpha=ALPHA)
        baseline.fit(train)
        candidate = MappedBigram(mapping, baseline, alpha=ALPHA)
        candidate.fit(train)
        prediction = evaluate(baseline, candidate, mapping, test)
        splits[version] = {
            "alignment": alignment,
            "mapping_coverage": coverage / max(tokens, 1),
            "covered_tokens": coverage,
            "total_tokens": tokens,
            "prediction": prediction,
            "reproducibility": reproducibility(test, joined, mapping),
        }

    gates = {}
    for version, result in splits.items():
        a = result["alignment"]
        p = result["prediction"]
        gates[version] = {
            "alignment": (
                a["join_rate"] >= 0.8
                and a["exact_sequence_match_rate"] >= 0.99
                and a["joined_tokens"] >= 1000
            ),
            "mapping_coverage": result["mapping_coverage"] >= 0.98,
            "predictive_gain": p["value_gain"] > 0.01 and p["value_ci95"][0] > 0,
        }
    overall = all(all(g.values()) for g in gates.values())
    return {
        "claim": "L3-0001",
        "preregistered": True,
        "inputs_sha256": input_hashes,
        "mapping": mapping.stats(),
        "splits": splits,
        "gates": gates,
        "overall_pass": overall,
        "interpretation": (
            "Diagnostic only: the published key may have been derived on the full corpus; "
            "a pass would not independently validate the decipherment."
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", default=str(ROOT))
    parser.add_argument("--yajna-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.repo_root, args.yajna_dir)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["overall_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
