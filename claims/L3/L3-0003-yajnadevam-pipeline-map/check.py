#!/usr/bin/env python3
"""Recompute L3-0003 and enforce the preregistered gate."""
import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "how-we-built-it"))
from score_yajnadevam_v3 import run  # noqa: E402


def close(a, b, tol=1e-9):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=tol, abs_tol=tol)
    return a == b


def compare(shipped, fresh):
    if shipped.get("inputs_sha256") != fresh.get("inputs_sha256"):
        return "input hashes differ"
    if shipped.get("mapping") != fresh.get("mapping"):
        return "mapping stats differ"
    if shipped.get("gates") != fresh.get("gates"):
        return "gate verdicts differ"
    if shipped.get("overall_pass") != fresh.get("overall_pass"):
        return "overall verdict differs"
    for version in ("v1", "v2"):
        a = shipped["splits"][version]
        b = fresh["splits"][version]
        if a["alignment"] != b["alignment"]:
            return f"{version} alignment differs"
        if a["reproducibility"] != b["reproducibility"]:
            return f"{version} reproducibility differs"
        for key in ("mapping_coverage", "covered_tokens", "total_tokens"):
            if not close(a[key], b[key]):
                return f"{version} {key} differs"
        for key, value in b["prediction"].items():
            if not close(a["prediction"][key], value):
                return f"{version} prediction {key} differs"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", default=str(HERE.parents[2]))
    parser.add_argument("--yajna-dir", required=True)
    parser.add_argument("--corpus-csv", required=True)
    parser.add_argument("--object", required=True)
    args = parser.parse_args()
    shipped = json.loads(Path(args.object).read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        fresh = run(args.repo_root, args.yajna_dir, args.corpus_csv, tmp)
    mismatch = compare(shipped, fresh)
    if mismatch:
        print(f"FAIL: recompute differs from shipped: {mismatch}")
        return 1
    for version in ("v1", "v2"):
        a = fresh["splits"][version]["alignment"]
        p = fresh["splits"][version]["prediction"]
        print(
            f"{version}: join={a['join_rate']:.3f} support={a['id_or_cisi_support_rate']:.3f} "
            f"value acc {p['baseline_value_accuracy']:.4f} -> {p['candidate_value_accuracy']:.4f}; "
            f"gain={p['value_gain']:.4f} CI=[{p['value_ci95'][0]:.4f},{p['value_ci95'][1]:.4f}]"
        )
    if fresh["overall_pass"]:
        print("PASS")
        return 0
    print("FAIL: preregistered gate not met (negative result reproduced)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
