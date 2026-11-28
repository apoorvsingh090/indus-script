#!/usr/bin/env python3
"""Fetch the two pinned Yajnadevam inputs without vendoring them in the repo."""
import hashlib
import sys
import urllib.request
from pathlib import Path

COMMIT = "fc8813a52e183d19c441631dc26c33a4dccbea39"
FILES = {
    "xlits.csv": "9beba97345ded4ccc17aa5a184f29473f24bcac3f8db713b7e6696ad5ce03825",
    "inscriptions.csv": "b8dcb325a2e2cd3cde12ac12e7a418b0348e45713c9ee28aad81b645d2ac5ee4",
}
BASE = f"https://raw.githubusercontent.com/yajnadevam/lipi/{COMMIT}/src/assets/data"


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        req = urllib.request.Request(f"{BASE}/{name}", headers={"User-Agent": "indus-script-L3-0001"})
        with urllib.request.urlopen(req, timeout=60) as response:
            data = response.read()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            print(f"FAIL {name}: {actual} != {expected}")
            return 1
        (out / name).write_bytes(data)
        print(f"OK {name}: {actual}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
