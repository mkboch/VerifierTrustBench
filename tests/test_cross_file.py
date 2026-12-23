#!/usr/bin/env python3
"""Cross-file consistency and checksum integrity for the public data layer.

These catch the class of bug where one file is regenerated and another is not,
leaving the website internally contradictory.
"""
from __future__ import annotations
import hashlib, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "data" / "v2"
L = lambda n: json.loads((D / n).read_text())


def main():
    fails = []
    def ck(name, cond, detail=""):
        if not cond:
            fails.append(f"{name}: {detail}")

    V, J, C, I, E, R, CL, M = (L("verifiers.json"), L("judges.json"),
                               L("calibration.json"), L("independence.json"),
                               L("experiments.json"), L("reproducibility.json"),
                               L("claims.json"), L("MANIFEST.json"))

    # ---- checksums ----
    for name, meta in M["outputs"].items():
        p = D / name
        ck(f"checksum {name} file exists", p.exists())
        if p.exists():
            got = hashlib.sha256(p.read_bytes()).hexdigest()
            ck(f"checksum {name} matches MANIFEST", got == meta["sha256"],
               f"{got[:16]} vs {meta['sha256'][:16]}")
            ck(f"byte count {name}", p.stat().st_size == meta["bytes"])

    # ---- model/judge key agreement ----
    models = set(V["per_model"])
    ck("verifier ordering covers every model", set(V["ordering"]) == models,
       f"{set(V['ordering']) ^ models}")
    ck("deterministic baseline covers every model",
       set(J["deterministic_baseline"]) == models,
       f"{set(J['deterministic_baseline']) ^ models}")
    for j, d in J["per_judge"].items():
        ck(f"{j} scores every verifier",
           set(d["per_verifier_identification_E0"]) == models)
        ck(f"{j} appears in the independence matrix", j in I["per_judge"])
        ck(f"{j} appears in calibration", j in C["per_judge"])
        ck(f"{j} relations cover every verifier",
           set(I["per_judge"][j]["relations"]) == models)

    # ---- the deterministic baseline must agree between files ----
    for m in models:
        a = V["per_model"][m]["detection_E0"]["value"]
        b = J["deterministic_baseline"][m]["detection_E0"]
        ck(f"detection agrees across files for {m}", abs(a - b) < 1e-9, f"{a} vs {b}")

    # ---- internal arithmetic ----
    for m, d in V["per_model"].items():
        tpr, fpr = d["detection_E0"]["value"], d["false_alarm_E1"]["value"]
        ck(f"Youden J arithmetic for {m}",
           abs(d["youden_j"]["value"] - (tpr - fpr)) < 1e-9)
        ck(f"balanced accuracy arithmetic for {m}",
           abs(d["balanced_accuracy"]["value"] - (tpr + 1 - fpr) / 2) < 1e-9)
        for k in ("detection_E0", "false_alarm_E1", "youden_j", "balanced_accuracy"):
            lo, hi = d[k]["ci95"]
            ck(f"{m} {k} CI ordered", lo is None or lo <= hi, f"{lo} > {hi}")
            ck(f"{m} {k} point inside CI",
               lo is None or (lo - 1e-9) <= d[k]["value"] <= (hi + 1e-9),
               f"{d[k]['value']} not in [{lo},{hi}]")

    # ---- separation counts must match the contrast list ----
    ck("verifier separation count matches contrasts",
       V["n_adjacent_separated"] == sum(a["separated"] for a in V["adjacent_contrasts"]))
    ck("verifier pair count matches contrasts",
       V["n_adjacent_pairs"] == len(V["adjacent_contrasts"]))
    for j, d in J["adjacent_contrasts"].items():
        ck(f"{j} separation count matches its pairs",
           d["n_adjacent_pairs_separated"] ==
           sum(p["separated_at_95"] for p in d["adjacent_pairs"]))

    # ---- calibration denominators ----
    for j, d in C["per_judge"].items():
        ck(f"{j} decided <= valid", d["n_decided"] <= d["n_keyed_valid"])
        ck(f"{j} correct <= decided", d["n_correct"] <= d["n_decided"])
        if d["n_decided"]:
            ck(f"{j} accuracy arithmetic",
               abs(d["accuracy_on_decided"] - d["n_correct"] / d["n_decided"]) < 1e-9)
        per = sum(v["n_decided"] for v in d["per_class"].values())
        ck(f"{j} per-class decided sums to total", per == d["n_decided"],
           f"{per} vs {d['n_decided']}")

    # ---- judge coverage ----
    for j, d in J["per_judge"].items():
        ck(f"{j} valid + invalid = requested",
           d["n_valid"] + d["n_invalid"] == d["n_requested"])
        ck(f"{j} schema validity arithmetic",
           abs(d["schema_validity"] - d["n_valid"] / d["n_requested"]) < 1e-9)

    # ---- claims must reference files that exist ----
    for c in CL["claims"]:
        a = c.get("assertion")
        if a:
            f = a["path"].split(":")[0]
            ck(f"claim {c['id']} references an existing file", (D / f).exists(), f)

    # ---- the withdrawn claims must still be present ----
    ck("withdrawn claims retained", CL["counts"].get("withdrawn", 0) >= 6,
       str(CL["counts"]))

    for f in fails:
        print("FAIL", f)
    print(f"cross-file consistency: {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
