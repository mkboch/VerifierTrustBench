#!/usr/bin/env python3
"""The released sufficient statistics must REDERIVE the released results.

If this fails, the public layer contains a figure a reader cannot check, which
is exactly the situation the sufficient-statistics release exists to prevent.
Independent of the build: it reads only the public JSON.

Run: python3 -I tests/test_sufficient_recompute.py
"""
from __future__ import annotations
import json, pathlib, random, sys

D = pathlib.Path(__file__).resolve().parent.parent / "docs" / "data" / "v2"
L = lambda n: json.loads((D / n).read_text())
S, V, J, C = L("sufficient.json"), L("verifiers.json"), L("judges.json"), L("calibration.json")
BOOT, SEED = S["recompute"]["resamples"], S["recompute"]["seed"]
CL = S["cluster_ids"]
fails, checks = [], 0


def ck(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        fails.append(f"{name}: {detail}")


def boot(clusters, stat):
    """Exactly the build's procedure, from the published description alone."""
    keys = sorted(clusters)
    rng = random.Random(SEED)
    vals = []
    for _ in range(BOOT):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        v = stat([clusters[k] for k in pick])
        if v is not None:
            vals.append(v)
    vals.sort()
    return [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals))]]


def ratio(num, den):
    return lambda cs: (sum(c[num] for c in cs) / sum(c[den] for c in cs)
                       if sum(c[den] for c in cs) else None)


# ---------------------------------------------------- verifier endpoint
for m, blk in S["verifier_deterministic"]["per_model"].items():
    cl = blk["clusters"]
    ck(f"{m}: cluster ids complete", sorted(cl) == CL)
    want = V["per_model"][m]
    det = sum(c["E0_detected"] for c in cl.values()) / sum(c["E0_n"] for c in cl.values())
    fpr = sum(c["E1_false_alarm"] for c in cl.values()) / sum(c["E1_n"] for c in cl.values())
    ck(f"{m}: detection point", abs(det - want["detection_E0"]["value"]) < 1e-12,
       f"{det} vs {want['detection_E0']['value']}")
    ck(f"{m}: false alarm point", abs(fpr - want["false_alarm_E1"]["value"]) < 1e-12)
    ck(f"{m}: J point", abs((det - fpr) - want["youden_j"]["value"]) < 1e-12)
    ck(f"{m}: BA point",
       abs((det + (1 - fpr)) / 2 - want["balanced_accuracy"]["value"]) < 1e-12)
    ck(f"{m}: n_E0 total", sum(c["E0_n"] for c in cl.values()) == want["n_E0"])
    ck(f"{m}: n_E1 total", sum(c["E1_n"] for c in cl.values()) == want["n_E1"])
    # intervals, endpoint for endpoint
    for key, num, den in (("detection_E0", "E0_detected", "E0_n"),
                          ("false_alarm_E1", "E1_false_alarm", "E1_n")):
        got = boot(cl, ratio(num, den))
        ck(f"{m}: {key} CI", all(abs(a - b) < 1e-12 for a, b in zip(got, want[key]["ci95"])),
           f"{got} vs {want[key]['ci95']}")
    # J and BA need the JOINT resample
    keys = sorted(cl)
    rng = random.Random(SEED)
    js, bas = [], []
    for _ in range(BOOT):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        cs = [cl[k] for k in pick]
        d = sum(c["E0_detected"] for c in cs) / sum(c["E0_n"] for c in cs)
        f = sum(c["E1_false_alarm"] for c in cs) / sum(c["E1_n"] for c in cs)
        js.append(d - f); bas.append((d + (1 - f)) / 2)
    js.sort(); bas.sort()
    for key, arr in (("youden_j", js), ("balanced_accuracy", bas)):
        got = [arr[int(0.025 * len(arr))], arr[int(0.975 * len(arr))]]
        ck(f"{m}: {key} CI", all(abs(a - b) < 1e-12 for a, b in zip(got, want[key]["ci95"])),
           f"{got} vs {want[key]['ci95']}")

# ---------------------------------------------------- judge endpoint
for j, blk in S["judge_identification_E0"]["per_judge"].items():
    for m, cl in blk["clusters_by_model"].items():
        want = J["per_judge"][j]["per_verifier_identification_E0"][m]
        num = sum(c["n_identified"] for c in cl.values())
        den = sum(c["n_decided"] for c in cl.values())
        ck(f"{j}/{m}: n", den == want["n"], f"{den} vs {want['n']}")
        ck(f"{j}/{m}: rate", abs(num / den - want["value"]) < 1e-12,
           f"{num / den} vs {want['value']}")
        got = boot(cl, ratio("n_identified", "n_decided"))
        ck(f"{j}/{m}: CI", all(abs(a - b) < 1e-12 for a, b in zip(got, want["ci95"])),
           f"{got} vs {want['ci95']}")

# ---------------------------------------------------- control calibration
KEYED = set(S["control_calibration"]["keyed_classes"])
for j, blk in S["control_calibration"]["per_judge"].items():
    want = C["per_judge"][j]
    n_dec = sum(v["n_keyed_decided"] for k, v in blk["by_class"].items() if k in KEYED)
    n_cor = sum(v["n_correct"] for k, v in blk["by_class"].items() if k in KEYED)
    ck(f"{j}: keyed decided", n_dec == want["n_decided"], f"{n_dec} vs {want['n_decided']}")
    ck(f"{j}: keyed correct", n_cor == want["n_correct"], f"{n_cor} vs {want['n_correct']}")
    ck(f"{j}: accuracy", abs(n_cor / n_dec - want["accuracy_on_decided"]) < 1e-12)
    for k, v in blk["by_class"].items():
        ck(f"{j}/{k}: no key means no score", k in KEYED or v["n_correct"] == 0)

print(f"{checks} checks, {len(fails)} failures")
for f in fails[:30]:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
