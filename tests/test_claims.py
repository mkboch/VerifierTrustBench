#!/usr/bin/env python3
"""Every numeric claim in the registry is evaluated against the published data.

A claim that drifts away from the data fails here. This is the mechanism that
keeps documentation and playground text honest: prose is audited against the
registry, and the registry is audited against the numbers.
"""
from __future__ import annotations
import json, pathlib, sys

D = pathlib.Path(__file__).resolve().parent.parent / "docs" / "data" / "v2"


def resolve(path):
    """'file.json:a.b.c' -> value. Keys may contain dots if they are literal
    object keys (e.g. a judge id), so resolution prefers the longest key match."""
    fname, _, dotted = path.partition(":")
    obj = json.loads((D / fname).read_text())
    rest = dotted
    while rest:
        if not isinstance(obj, dict):
            raise KeyError(f"{path}: not an object at {rest!r}")
        for k in sorted(obj, key=len, reverse=True):
            if rest == k:
                return obj[k]
            if rest.startswith(k + "."):
                obj = obj[k]; rest = rest[len(k) + 1:]; break
        else:
            raise KeyError(f"{path}: no key for {rest!r}")
    return obj


def main():
    reg = json.loads((D / "claims.json").read_text())
    fails, checked = [], 0
    for c in reg["claims"]:
        a = c.get("assertion")
        if not a:
            continue
        checked += 1
        try:
            got = resolve(a["path"])
        except Exception as e:
            fails.append((c["id"], f"unresolvable: {e}")); continue
        op, want = a["op"], a["value"]
        ok = (got == want if op == "=="
              else abs(got - want) < 1e-9 if op == "~="
              else got > want if op == ">"
              else got < want if op == "<" else None)
        if ok is None:
            fails.append((c["id"], f"unknown op {op}"))
        elif not ok:
            fails.append((c["id"], f"{a['path']} == {got!r}, expected {op} {want!r}"))

    # structural requirements
    ids = [c["id"] for c in reg["claims"]]
    if len(ids) != len(set(ids)):
        fails.append(("REGISTRY", "duplicate claim ids"))
    vocab = set(reg["status_vocabulary"])
    for c in reg["claims"]:
        if c["status"] not in vocab:
            fails.append((c["id"], f"status {c['status']} not in vocabulary"))
        if not c.get("evidence"):
            fails.append((c["id"], "no evidence reference"))
    if not any(c["status"] == "withdrawn" for c in reg["claims"]):
        fails.append(("REGISTRY", "withdrawn claims must be retained, not deleted"))

    for cid, why in fails:
        print(f"FAIL {cid}: {why}")
    print(f"{checked} numeric assertions checked, {len(reg['claims'])} claims, "
          f"{len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
