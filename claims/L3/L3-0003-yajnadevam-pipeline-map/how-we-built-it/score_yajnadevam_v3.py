#!/usr/bin/env python3
"""Preregistered L3-0003 scorer: canonical-composite map with L3-0002 alignment."""
import argparse
import csv
import hashlib
import itertools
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
CORPUS_HASH = "7258075509684e008aea3d9726417de86a135c1a4325e2e633e0cb98598392c8"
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
BOOT_SEED = 260417853
BOOT_B = 2000


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def norm_code(value):
    value = (value or "").strip()
    return value.zfill(3) if value.isdigit() else value


def sign_code(sign):
    if not sign.startswith("G") or not sign[1:].isdigit():
        raise ValueError(f"non-G sign in split: {sign}")
    return sign[1:].zfill(3)


class Mapping:
    def __init__(self, path):
        self.rows = {}
        with open(path, encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                sign = norm_code(row.get("sign"))
                if sign:
                    self.rows[sign] = {
                        "xlit": (row.get("xlit") or "").strip(),
                        "canonical": (row.get("canonical") or "").strip(),
                    }
        self.cache = {}
        for sign in self.rows:
            self.resolve(sign)

    def resolve(self, sign, stack=()):
        if sign in self.cache:
            return self.cache[sign]
        if sign in stack:
            return ""
        row = self.rows.get(sign)
        if not row:
            return ""
        if row["xlit"]:
            self.cache[sign] = row["xlit"]
            return row["xlit"]
        canonical = row["canonical"]
        if not canonical:
            self.cache[sign] = ""
            return ""
        parts = [norm_code(part) for part in canonical.split("-")]
        value = "".join(self.resolve(part, stack + (sign,)) for part in reversed(parts))
        self.cache[sign] = value
        return value

    def value(self, sign):
        code = sign_code(sign)
        return self.resolve(code) or sign

    def covered(self, sign):
        return bool(self.resolve(sign_code(sign)))

    def stats(self):
        resolved = {sign: value for sign, value in self.cache.items() if value}
        values = set(resolved.values())
        direct = sum(bool(row["xlit"]) for row in self.rows.values())
        return {
            "rows": len(self.rows),
            "direct_entries": direct,
            "composite_entries": len(resolved) - direct,
            "distinct_resolved_values": len(values),
            "resolved_collapse_rate": 1.0 - len(values) / max(len(resolved), 1),
        }


def candidate_sequences(text):
    text = (text or "").strip()
    if not text or text.lower().startswith("ref:"):
        return []
    text = text.lstrip("+]").rstrip("+")
    options = []
    for segment in text.split("-"):
        segment = segment.replace("[", "").replace("]", "")
        alternatives = [a.strip() for a in segment.split("/")]
        good = [a for a in alternatives if re.fullmatch(r"\d{3}", a)]
        if not good:
            return []
        options.append(good)
    return [tuple(codes) for codes in itertools.product(*options)]


def orientations(codes, direction):
    d = (direction or "").replace(" ", "").upper()
    if d in {"R/L", "RL", "R-L"}:
        return [(tuple(reversed(codes)), False)]
    if d in {"L/R", "LR", "L-R"}:
        return [(tuple(codes), False)]
    return [(tuple(codes), True), (tuple(reversed(codes)), True)]


def load_lipi(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for index, row in enumerate(csv.DictReader(handle)):
            row["_idx"] = index
            rows.append(row)
    by_id = defaultdict(list)
    by_cisi = defaultdict(list)
    by_site_seq = defaultdict(list)
    for row in rows:
        ident = (row.get("id") or "").strip()
        if "." in ident and ident.split(".", 1)[0].isdigit():
            by_id[f"S{ident.split('.', 1)[0]}"].append(row)
        site = (row.get("site") or "").strip().casefold()
        cisi = (row.get("cisi") or "").strip()
        if cisi and cisi != "-":
            by_cisi[(site, cisi.casefold())].append(row)
        for codes in candidate_sequences(row.get("text")):
            for oriented, _inferred in orientations(codes, row.get("dir.")):
                by_site_seq[(site, oriented)].append(row)
    return rows, by_id, by_cisi, by_site_seq


def load_corpus(path):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return {row["inscription_id"]: row for row in csv.DictReader(handle)}


def matching_rows(records, target, site):
    matches = {}
    for row in records:
        if (row.get("site") or "").strip().casefold() != site:
            continue
        for codes in candidate_sequences(row.get("text")):
            for oriented, inferred in orientations(codes, row.get("dir.")):
                if oriented == target:
                    prior = matches.get(row["_idx"])
                    matches[row["_idx"]] = (row, inferred and not (prior and not prior[1]))
                    break
    return list(matches.values())


def align(records, corpus, by_id, by_cisi, by_site_seq):
    joined = {}
    crosswalk = []
    stats = Counter()
    for rec in records:
        target = tuple(sign_code(sign) for sign in rec["signs"])
        site = rec["site"].strip().casefold()
        raw = corpus.get(rec["id"], {})
        cisi = (raw.get("cisi_number") or "").strip()
        strategies = {
            "id": matching_rows(by_id.get(rec["id"], []), target, site),
            "cisi": matching_rows(by_cisi.get((site, cisi.casefold()), []), target, site)
            if cisi and cisi != "unknown"
            else [],
            "site_seq": matching_rows(by_site_seq.get((site, target), []), target, site),
        }
        unique = {name: matches[0] for name, matches in strategies.items() if len(matches) == 1}
        distinct = {match[0]["_idx"] for match in unique.values()}
        row = inferred = None
        strategy = "missing"
        status = "missing"
        if len(distinct) > 1:
            status = "conflict"
            stats["conflicts"] += 1
        else:
            for name in ("id", "cisi", "site_seq"):
                if name in unique:
                    row, inferred = unique[name]
                    strategy = name
                    status = "joined"
                    joined[rec["id"]] = row
                    stats[name + "_supported"] += 1
                    stats["inferred_orientations"] += int(inferred)
                    break
            if row is None:
                stats["ambiguous"] += 1
                status = "ambiguous"
        stats[status] += 1
        crosswalk.append(
            {
                "repo_id": rec["id"],
                "site": rec["site"],
                "status": status,
                "strategy": strategy,
                "lipi_id": row.get("id") if row else "",
                "cisi": row.get("cisi") if row else "",
                "direction": row.get("dir.") if row else "",
                "orientation_inferred": bool(inferred) if row else "",
            }
        )
    tokens = sum(len(rec["signs"]) for rec in records if rec["id"] in joined)
    total = len(records)
    high_confidence = stats["id_supported"] + stats["cisi_supported"]
    summary = {
        "test_records": total,
        "joined_records": stats["joined"],
        "join_rate": stats["joined"] / max(total, 1),
        "id_supported": stats["id_supported"],
        "cisi_supported": stats["cisi_supported"],
        "site_seq_supported": stats["site_seq_supported"],
        "id_or_cisi_support_rate": high_confidence / max(total, 1),
        "missing_records": stats["missing"],
        "ambiguous_records": stats["ambiguous"],
        "conflict_records": stats["conflict"],
        "conflict_rate": stats["conflict"] / max(total, 1),
        "inferred_orientations": stats["inferred_orientations"],
        "joined_tokens": tokens,
        "exact_sequence_match_rate": 1.0 if joined else 0.0,
    }
    return joined, summary, crosswalk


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
        exact += normalize(mapped) == normalize(published)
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
        n = counts["n"]
        base_value_per.append(counts["base_value"] / n)
        cand_value_per.append(counts["cand_value"] / n)
        base_sign_per.append(counts["base_sign"] / n)
        cand_sign_per.append(counts["cand_sign"] / n)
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


def write_crosswalk(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(repo_root, yajna_dir, corpus_csv, object_dir):
    repo_root = Path(repo_root)
    yajna_dir = Path(yajna_dir)
    corpus_csv = Path(corpus_csv)
    object_dir = Path(object_dir)
    input_hashes = {}
    for name, expected in YAJNA_HASHES.items():
        path = yajna_dir / name
        actual = sha256(path)
        input_hashes[f"yajnadevam/{name}"] = actual
        if actual != expected:
            raise ValueError(f"hash mismatch for {path}: {actual} != {expected}")
    actual = sha256(corpus_csv)
    input_hashes["corpus/indus_website_real_corpus.csv"] = actual
    if actual != CORPUS_HASH:
        raise ValueError(f"hash mismatch for {corpus_csv}: {actual} != {CORPUS_HASH}")
    for version, files in SPLIT_HASHES.items():
        for name, expected in files.items():
            path = repo_root / "benchmarks" / "splits" / version / name
            actual = sha256(path)
            input_hashes[f"splits/{version}/{name}"] = actual
            if actual != expected:
                raise ValueError(f"hash mismatch for {path}: {actual} != {expected}")

    mapping = Mapping(yajna_dir / "xlits.csv")
    _rows, by_id, by_cisi, by_site_seq = load_lipi(yajna_dir / "inscriptions.csv")
    corpus = load_corpus(corpus_csv)
    splits = {}
    for version in ("v1", "v2"):
        split_dir = repo_root / "benchmarks" / "splits" / version
        train = load_split(split_dir / "train.jsonl")
        test = load_split(split_dir / "test.jsonl")
        joined, alignment, crosswalk = align(test, corpus, by_id, by_cisi, by_site_seq)
        write_crosswalk(object_dir / f"alignment_{version}.csv", crosswalk)
        covered = sum(mapping.covered(sign) for rec in test for sign in rec["signs"])
        tokens = sum(len(rec["signs"]) for rec in test)
        baseline = Bigram(alpha=ALPHA)
        baseline.fit(train)
        candidate = MappedBigram(mapping, baseline, alpha=ALPHA)
        candidate.fit(train)
        splits[version] = {
            "alignment": alignment,
            "mapping_coverage": covered / max(tokens, 1),
            "covered_tokens": covered,
            "total_tokens": tokens,
            "prediction": evaluate(baseline, candidate, mapping, test),
            "reproducibility": reproducibility(test, joined, mapping),
        }

    gates = {}
    for version, result in splits.items():
        a = result["alignment"]
        p = result["prediction"]
        gates[version] = {
            "alignment": (
                a["join_rate"] >= 0.9
                and a["id_or_cisi_support_rate"] >= 0.85
                and a["conflict_rate"] <= 0.01
                and a["joined_tokens"] >= 2500
                and a["exact_sequence_match_rate"] >= 1.0
            ),
            "mapping_coverage": result["mapping_coverage"] >= 0.98,
            "predictive_gain": p["value_gain"] > 0.01 and p["value_ci95"][0] > 0,
        }
    return {
        "claim": "L3-0003",
        "preregistered": True,
        "inputs_sha256": input_hashes,
        "mapping": mapping.stats(),
        "splits": splits,
        "gates": gates,
        "overall_pass": all(all(g.values()) for g in gates.values()),
        "interpretation": (
            "Diagnostic only: the published key may have been derived on the full corpus; "
            "a pass would not independently validate the decipherment."
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", default=str(ROOT))
    parser.add_argument("--yajna-dir", required=True)
    parser.add_argument("--corpus-csv", required=True)
    parser.add_argument("--object-dir", required=True)
    args = parser.parse_args()
    object_dir = Path(args.object_dir)
    object_dir.mkdir(parents=True, exist_ok=True)
    result = run(args.repo_root, args.yajna_dir, args.corpus_csv, object_dir)
    output = object_dir / "results.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["overall_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
