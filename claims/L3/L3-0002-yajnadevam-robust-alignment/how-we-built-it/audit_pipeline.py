#!/usr/bin/env python3
"""Post-hoc diagnostic: port lipi's mkregex/xlitize and compare with curated text."""
import argparse
import csv
import difflib
import json
import re
from collections import defaultdict
from pathlib import Path


def load_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def normalize(value, casefold=False):
    value = "".join(ch for ch in (value or "") if ch.isalnum())
    return value.casefold() if casefold else value


class Pipeline:
    def __init__(self, rows):
        self.rows = {row["sign"].strip(): row for row in rows}
        self.cache = {}

    def resolve(self, sign, stack=()):
        sign = sign.strip()
        if sign in self.cache:
            return self.cache[sign]
        if sign in stack:
            return ""
        row = self.rows.get(sign)
        if not row:
            return ""
        direct = (row.get("xlit") or "").strip()
        if direct:
            self.cache[sign] = direct
            return direct
        canonical = (row.get("canonical") or "").strip()
        if not canonical:
            self.cache[sign] = ""
            return ""
        value = "".join(self.resolve(part, stack + (sign,)) for part in reversed(canonical.split("-")))
        self.cache[sign] = value
        return value

    def xlitize(self, text):
        signs = re.findall(r"\d+", text or "")
        signs.reverse()
        if not signs or signs[0] not in self.rows:
            return ""
        result = self.resolve(signs[0])
        for sign in signs[1:]:
            value = self.resolve(sign)
            if (
                re.search(r"(?:[iu]|an|as)$", result) is None
                and re.fullmatch(r"[aiu]", value) is None
                and not result.endswith(".")
            ):
                result += "a"
            result += "-" + value
        if re.search(r"(?:[iu]|an|as)$", result) is None:
            result += "a"
        return "-".join(reversed(result.split("-")))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--yajna-dir", required=True)
    parser.add_argument("--claim-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    yajna = Path(args.yajna_dir)
    claim = Path(args.claim_dir)
    pipeline = Pipeline(load_rows(yajna / "xlits.csv"))
    lipi = {row["id"]: row for row in load_rows(yajna / "inscriptions.csv")}
    report = {}
    for version in ("v1", "v2"):
        crosswalk = load_rows(claim / "object" / f"alignment_{version}.csv")
        exact = casefold = checked = 0
        ratios = []
        examples = []
        for row in crosswalk:
            if row["status"] != "joined":
                continue
            source = lipi.get(row["lipi_id"])
            if not source:
                continue
            curated = (source.get("sanskrit") or "").strip()
            if not curated:
                continue
            mechanical = pipeline.xlitize(source.get("text"))
            checked += 1
            exact += normalize(mechanical) == normalize(curated)
            casefold += normalize(mechanical, True) == normalize(curated, True)
            ratios.append(difflib.SequenceMatcher(None, normalize(mechanical, True), normalize(curated, True)).ratio())
            if normalize(mechanical) != normalize(curated) and len(examples) < 10:
                examples.append({"id": source["id"], "mechanical": mechanical, "curated": curated})
        report[version] = {
            "checked": checked,
            "exact_normalized_matches": exact,
            "casefold_normalized_matches": casefold,
            "mean_sequence_similarity": sum(ratios) / max(len(ratios), 1),
            "examples": examples,
        }
    report["note"] = "Post-hoc diagnostic only; curated sanskrit is a separate SLP1 field and may include sandhi/manual edits."
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
