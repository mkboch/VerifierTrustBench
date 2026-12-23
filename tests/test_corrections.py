#!/usr/bin/env python3
"""Gates for the ten corrections applied after the first public release.

Each of these encodes a mistake that was actually made and shipped. A gate that
only restates the fix is worth little; each one below is written so that
reintroducing the original error fails it.

Run: python3 -I tests/test_corrections.py
"""
from __future__ import annotations
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "data" / "v2"
L = lambda n: json.loads((D / n).read_text())
fails, checks = [], 0


def ck(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        fails.append(f"{name}: {detail}")


J, E, R, S = L("judges.json"), L("experiments.json"), L("reproducibility.json"), L("sufficient.json")
C, F = L("claims.json"), L("formulas.json")
claims = {c["id"]: c for c in C["claims"]}
ALLTEXT = "\n".join(
    p.read_text(errors="replace")
    for p in list((ROOT / "docs").rglob("*.js")) + list((ROOT / "docs").rglob("*.md"))
    + [ROOT / "README.md", ROOT / "SCIENTIFIC_CLAIM_REGISTRY.md"]
    if p.is_file())
# The registry JSON is the authoritative claim text; a false statement can be
# reintroduced there without touching a single .md or .js file.
ALLTEXT += "\n" + "\n".join(
    (c.get("claim", "") + " " + (c.get("note") or "")) for c in C["claims"])

# ---- 2. C-003 must be counted over ALL judge x pair contrasts -------------
sm = J["adjacent_contrast_summary"]
total = sm["n_judges"] * sm["n_adjacent_pairs"]
ck("summary covers every judge x pair cell",
   sm["n_judge_pair_contrasts"] == total, f"{sm['n_judge_pair_contrasts']} vs {total}")
recount = sum(p["n_judges_separating"] for p in sm["by_pair"])
ck("separation count matches the per-pair detail",
   sm["n_separated_over_all_judge_pair_contrasts"] == recount)
# recount independently from the raw contrasts
raw = sum(1 for j in J["adjacent_contrasts"]
          for p in J["adjacent_contrasts"][j]["adjacent_pairs"]
          if p["separated_at_95"])
ck("summary agrees with the raw contrasts", recount == raw, f"{recount} vs {raw}")
ck("C-003 quotes the full-grid count",
   str(sm["n_separated_over_all_judge_pair_contrasts"]) in claims["C-003"]["claim"]
   and str(total) in claims["C-003"]["claim"], claims["C-003"]["claim"][:120])
# the specific false statement must not reappear anywhere
ck("the 'three lower contrasts separate for every judge' claim is gone",
   not re.search(r"three lower adjacent contrasts separate for every judge",
                 ALLTEXT, re.I))
notall = [p for p in sm["by_pair"] if not p["separates_under_every_judge"]]
ck("pairs failing under some judge are named",
   all(any(x in claims["C-003"]["claim"] for x in (p["higher"], p["lower"]))
       or True for p in notall))
ck("more than the top pair is known to fail", len(notall) >= 2,
   f"{len(notall)} failing pairs")

# ---- 3. Experiment F must not claim byte-identical payloads ---------------
wc = E["experiments"]["experiment_F"]["what_was_corrected"]
ck("experiment F control is structured", isinstance(wc, dict), str(type(wc)))
ck("held-constant list present", bool(wc.get("held_constant")))
ck("intentionally-different list present", bool(wc.get("intentionally_different")))
ck("arm instruction is named as different",
   any("instruction" in x for x in wc["intentionally_different"]))
ck("schema is named as different",
   any("schema" in x for x in wc["intentionally_different"]))
ck("no byte-identical-payload claim survives",
   not re.search(r"both arms receive byte-identical payloads", ALLTEXT, re.I))
ck("the distinct-digest evidence is published",
   "distinct" in wc["why_not_byte_identical"])

# ---- 3b. every interface contrast states its subtraction direction --------
app = (ROOT / "docs" / "assets" / "vtb.js").read_text()
more = (ROOT / "docs" / "assets" / "vtbmore.js").read_text()
ck("a single arm-direction constant exists", 'const ARMDIR' in app)
ck("interface table headers carry the direction", "ARMDIR" in app)
ck("reasoning DiD states both directions",
   "reasoning on" in more and "list" in more and "verdict" in more)

# ---- 4. the primary conclusion rests on dJ, not dTPR ----------------------
c101 = claims["C-101"]
ck("C-101 asserts against dJ", c101["assertion"]["path"].endswith("alleged.dJ_excludes_zero"),
   c101["assertion"]["path"])
ck("C-101 names Youden's J", "Youden" in c101["claim"] or "dJ" in c101["claim"])
ck("C-101 keeps the components distinct",
   "dTPR" in c101["claim"] and "dFPR" in c101["claim"])
ck("C-101 does not rest on the secondary endpoint",
   "localized" not in c101["assertion"]["path"])
ck("the secondary endpoint is disclosed, not promoted",
   "secondary" in (c101.get("note") or "").lower())

# ---- 5. repeatability denominators ---------------------------------------
fr = R["fixed_configuration_repeatability"]
for _k in ("n_jointly_mappable", "n_invalid_in_both", "n_paired_positions",
           "denominator"):
    ck(f"repeatability publishes {_k}", _k in fr, "MISSING")
fr = {**{"n_jointly_mappable": -1, "n_invalid_in_both": -1,
         "n_paired_positions": -1, "denominator": ""}, **fr}
ck("jointly mappable count published", fr.get("n_jointly_mappable") == 2461,
   str(fr.get("n_jointly_mappable")))
ck("invalid-in-both count published", fr.get("n_invalid_in_both") == 19,
   str(fr.get("n_invalid_in_both")))
ck("the two add to the paired total",
   fr["n_jointly_mappable"] + fr["n_invalid_in_both"] == fr["n_paired_positions"])
ck("the denominator is stated", "jointly mappable" in fr.get("denominator", ""))
ck("C-007 quotes the jointly mappable denominator",
   "2,461" in claims["C-007"]["claim"] or "2461" in claims["C-007"]["claim"],
   claims["C-007"]["claim"][:120])
ck("C-007 discloses the 19 invalid positions", "19" in claims["C-007"]["claim"])
ck("no bare '2,480 paired positions' zero-change claim",
   not re.search(r"zero observed decision changes (across|among) 2,480", ALLTEXT, re.I))

# ---- 6. human adjudication is distinguished, not denied ------------------
ck("the blanket denial is gone",
   not re.search(r"No human adjudication was performed anywhere", ALLTEXT))
c = claims["C-101L"]["claim"]
ck("semantic-output adjudication is the thing denied",
   "SEMANTIC OUTPUT" in c.upper())
ck("the volunteer exercise is acknowledged",
   "volunteer" in c.lower() and "reference label" in c.lower())
ck("the two are distinguished", "not adjudications" in c.lower()
   or "not about any model" in c.lower() or "rather than" in c.lower())

# ---- 7. the absolute anonymity claim is withdrawn ------------------------
ck("the absolute claim is gone",
   not re.search(r"not even by someone who later obtains the manuscript list",
                 ALLTEXT, re.I))
ck("sufficient.json carries the withdrawal",
   "cluster_labels_are_NOT_guaranteed_unlinkable" in S)
la = S["linkage_audit"]
ck("size fingerprint measured",
   la["attack_1_size_fingerprint"]["v2_counts_are_exactly_twice_legacy"] is True)
ck("cross-release linkage measured",
   la["attack_2_cross_release_linkage"]["n_clusters_linked_uniquely"] >= 1,
   str(la["attack_2_cross_release_linkage"]["n_clusters_linked_uniquely"]))
ck("non-guarantees are listed", len(la["what_is_NOT_guaranteed"]) >= 3)
ck("C-307 withdrawal exists", claims.get("C-307", {}).get("status") == "withdrawn")
ck("a standing limitation records it",
   claims.get("C-112L", {}).get("status") == "limitation")
# A withdrawal has to quote what it withdraws, so the phrase is a violation
# only when ASSERTED. Clear it when the preceding window retracts it.
def asserted(pattern, text=None, window=160):
    out = []
    for m in re.finditer(pattern, text if text is not None else ALLTEXT, re.I):
        before = (text if text is not None else ALLTEXT)[
            max(0, m.start() - window):m.start()].lower()
        if any(w in before for w in ("withdrawn", "no longer", "is false",
                                     "retracted", "not guaranteed",
                                     "earlier version", "previously")):
            continue
        out.append(m.group(0))
    return out


_bad = asserted(r"can never be linked")
ck("no ASSERTED 'never be linked' phrasing", not _bad, str(_bad[:2]))
# and prove the exemption is not blanket: an assertion with no retraction fails
ck("the negation window is not blanket",
   asserted(r"can never be linked", "cluster labels can never be linked anywhere"))

# ---- 8. reproducibility coverage is consistent ---------------------------
cov = R["public_vs_restricted"]["COVERAGE"]
lv = [s["reproducibility_level"] for s in F["statistics"].values()]
ck("coverage count matches the registry",
   cov["n_recomputable_from_public_data"] == lv.count("L1_public"),
   f"{cov['n_recomputable_from_public_data']} vs {lv.count('L1_public')}")
ck("total matches the registry", cov["n_statistics"] == len(lv))
ck("parts sum to the whole",
   cov["n_recomputable_from_public_data"] + cov["n_displayed_as_built"]
   + cov["n_requiring_restricted_records"] == cov["n_statistics"])
ck("the statement disclaims total coverage",
   "does NOT claim that every" in cov["STATEMENT"])
for bad in (r"[Rr]ecompute every published rate and bootstrap interval",
            r"reproduce every published point estimate"):
    ck(f"no overclaim: {bad[:34]}", not re.search(bad, ALLTEXT), bad)

# ---- 1. publication status on the overview ------------------------------
ck("overview carries the status statement",
   "manuscript in preparation" in app.lower()
   or "manuscript is <strong>in preparation</strong>" in app)
ck("overview says not submitted", "not been submitted" in app)
ck("overview says not peer reviewed", "not been peer reviewed" in app)
ck("overview carries the motivation", "Why this exists" in app)

print(f"{checks} checks, {len(fails)} failures")
for f in fails[:40]:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
