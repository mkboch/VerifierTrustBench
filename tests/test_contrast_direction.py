#!/usr/bin/env python3
"""Every signed arm contrast must equal (verdict - list), and say so.

A contrast whose sign convention is mislabelled inverts the reading of every
figure that shows it, while every number stays correct - so no numerical test
catches it. This release shipped exactly that error: the contrasts were
computed as verdict minus list and labelled "list - verdict".

This gate closes it from both ends:

  * ARITHMETIC. For every published block that carries both arm rates and a
    signed contrast, the contrast is recomputed from the component rates and
    must match (verdict - list) and NOT (list - verdict). Degenerate cells,
    where the two arms are equal and the direction is therefore unobservable,
    are counted and excluded rather than silently passed.

  * LABELLING. No surface may state the opposite convention, and the single
    shared constant the playground renders from must carry the right one.

Run: python3 -I tests/test_contrast_direction.py
"""
from __future__ import annotations
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "data" / "v2"
L = lambda n: json.loads((D / n).read_text())
TOL = 1e-9
fails, checks = [], 0


def ck(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        fails.append(f"{name}: {detail}")


# ------------------------------------------------------------- arithmetic
PAIRS = (("TPR", "dTPR"), ("FPR", "dFPR"), ("J", "dJ"), ("BA", "dBA"))


def value_of(x):
    return x.get("value") if isinstance(x, dict) else x


def scan(node, path, out):
    """Collect every (path, metric, contrast, list_rate, verdict_rate)."""
    if isinstance(node, dict):
        if isinstance(node.get("L"), dict) and isinstance(node.get("V"), dict):
            for metric, key in PAIRS:
                if key not in node:
                    continue
                got = value_of(node[key])
                lv, vv = node["L"].get(metric), node["V"].get(metric)
                if got is None or lv is None or vv is None:
                    continue
                out.append((path, key, got, lv, vv))
        for k, v in node.items():
            scan(v, f"{path}.{k}" if path else k, out)


found = []
scan(L("experiments.json")["experiments"], "experiments", found)
ck("signed contrasts were found to check", len(found) >= 20, f"{len(found)}")

degenerate, checked = 0, 0
for path, key, got, lv, vv in found:
    vml, lmv = vv - lv, lv - vv
    if abs(vml) <= TOL:
        # The arms tie: both directions give the same number, so this cell
        # cannot witness the convention. Counted, not quietly skipped.
        degenerate += 1
        ck(f"{path}.{key} degenerate cell is still consistent", abs(got) <= TOL,
           f"{got}")
        continue
    checked += 1
    ck(f"{path}.{key} equals verdict minus list", abs(got - vml) <= TOL,
       f"got {got:+.9f}, V-L {vml:+.9f}, L-V {lmv:+.9f}")
    ck(f"{path}.{key} is NOT list minus verdict", abs(got - lmv) > TOL,
       f"got {got:+.9f} matches L-V")

ck("enough non-degenerate contrasts to establish the convention",
   checked >= 20, f"{checked} informative, {degenerate} degenerate")

# ---- the same check straight from the arm counts, where they are published
for name, blk in L("experiments.json")["experiments"].items():
    for ep, d in (blk.get("endpoints") or {}).items():
        need = ("list_e0", "list_e1", "verdict_e0", "verdict_e1", "n")
        if not all(d.get(k) is not None for k in need):
            continue
        n = d["n"]
        jl = (d["list_e0"] - d["list_e1"]) / n * 100
        jv = (d["verdict_e0"] - d["verdict_e1"]) / n * 100
        if "dJ" in d and abs(jv - jl) > TOL:
            checks += 1
            if abs(d["dJ"] - (jv - jl)) > 1e-6:
                fails.append(f"{name}.{ep} dJ from counts: got {d['dJ']:+.6f}, "
                             f"V-L {jv - jl:+.6f}")

# -------------------------------------------------------------- labelling
TEXT = {}
for p in list((ROOT / "docs").rglob("*.js")) + list((ROOT / "docs").rglob("*.md")) \
        + list((ROOT / "docs" / "data" / "v2").rglob("*.json")) \
        + [ROOT / "README.md", ROOT / "SCIENTIFIC_CLAIM_REGISTRY.md"]:
    if p.is_file():
        TEXT[p.relative_to(ROOT).as_posix()] = p.read_text(errors="replace")

WRONG = [
    (r"list\s*[-−]\s*verdict", "list - verdict"),
    (r"list\s+minus\s+verdict", "list minus verdict"),
    (r"list-minus-verdict", "list-minus-verdict"),
    (r"J\(list arm\)\s*-\s*J\(verdict arm\)", "J(list) - J(verdict)"),
    (r"list arm scored higher", "claims the list arm scored higher"),
    (r"list arm's advantage", "claims a list-arm advantage"),
]
for rel, t in TEXT.items():
    for rx, what in WRONG:
        hit = re.findall(rx, t, re.I)
        ck(f"{rel} does not state '{what}'", not hit, str(hit[:2]))

app = TEXT["docs/assets/vtb.js"]
m = re.search(r'const ARMDIR = "\(([^"]+)\)"', app)
ck("the shared arm-direction constant exists", m is not None)
if m:
    ck("the constant reads verdict minus list",
       "verdict" in m.group(1) and m.group(1).strip().startswith("verdict"),
       m.group(1))
ck("the positive-value reading names the verdict arm",
   "VERDICT arm scored higher" in app)

F = L("formulas.json")["statistics"]["interface_dJ"]
ck("the formula registry states the right subtraction",
   "J(verdict arm) - J(list arm)" in F["formula"], F["formula"])
ck("the formula registry names the right winner on a positive value",
   "VERDICT arm discriminated better" in F["formula"], F["formula"])
ck("the registry entry is titled with the right direction",
   "verdict minus list" in F["name"].lower(), F["name"])

c101 = [c for c in L("claims.json")["claims"] if c["id"] == "C-101"][0]["claim"]
ck("C-101 states the right direction", "verdict-minus-list" in c101, c101[:90])

print(f"{checks} checks, {len(fails)} failures "
      f"({checked} informative contrasts, {degenerate} degenerate)")
for f in fails[:40]:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
