#!/usr/bin/env python3
"""The synthetic fixtures must satisfy the same schema and privacy rules.

If a fixture can pass the gates while carrying something it should not, the
gates are too weak. This also proves the pipeline's checks run without any
access to restricted records.
"""
from __future__ import annotations
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
F = ROOT / "tests" / "fixtures"


def main():
    fails = []
    files = sorted(F.glob("*.json"))
    if not files:
        fails.append("no fixtures found")
    for p in files:
        raw = p.read_text()
        try:
            obj = json.loads(raw)
        except Exception as e:
            fails.append(f"{p.name}: invalid JSON: {e}"); continue
        if "NaN" in raw or "Infinity" in raw:
            fails.append(f"{p.name}: non-finite literal")
        if obj.get("SYNTHETIC") is not True:
            fails.append(f"{p.name}: fixtures must be explicitly marked SYNTHETIC")
        for rx, what in [(r"\bp\d{5}_[a-z]+_\d+\b", "relation identifier"),
                         (r"\b\d{4}\.\d{4,5}\b", "manuscript identifier"),
                         (r"\b[MR][0-9A-F]{8}\b", "pseudonym")]:
            if re.search(rx, raw):
                fails.append(f"{p.name}: {what} in a fixture")

    # the edge-case fixture must contain the shapes the UI has to survive
    edge = json.loads((F / "edge_cases.json").read_text())
    for k in ("null_rate", "zero_rate", "unit_rate", "degenerate_kappa",
              "empty_dict", "empty_list"):
        if k not in edge:
            fails.append(f"edge_cases.json: missing {k}")
    if edge["null_rate"]["value"] is not None:
        fails.append("edge_cases.json: null_rate must be null")

    for f in fails:
        print("FAIL", f)
    print(f"fixtures: {len(files)} files, {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
