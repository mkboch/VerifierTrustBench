#!/usr/bin/env python3
"""Reproduce the study's published numerical results from the public release alone.

    python -m reproducibility.verify_all [--out DIR] [--draws N] [--no-figures]

Runs eight stages and prints a PASS/FAIL line for every assertion it checks:

  1  checksums          every published data file matches docs/data/SHA256SUMS.txt
  2  schema             the per-cell table is structurally sound and self-consistent
  3  counts             rung-level numerators and denominators
  4  estimators         balanced accuracy and log-linear d' per rung
  5  contrasts          the six paired contrasts under BOTH weightings
  6  intervals          manuscript-cluster bootstrap, frozen generator and seed
  7  other experiments  broader benchmark, three-state task, agentic, transfer, frontier,
                        scorer audits
  8  outputs            result tables, and figures when matplotlib is installed

Every assertion is compared against reproducibility/manuscript_targets.json, which is read
ONLY for comparison. No analysis function reads it. A disagreement is reported as a
disagreement; nothing is nudged to make a line pass.

Requires no private path, no environment variable, no GPU and no paid model API.
"""
from __future__ import annotations
import argparse, collections, csv, json, math, sys
from pathlib import Path

from . import contrasts as C
from . import data as D
from .estimators import aggregate, rates, wilson

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TARGETS_PATH = HERE / "manuscript_targets.json"
ARCHIVE_PATH = HERE / "manuscript_targets_archive.json"
TARGETS = json.loads(TARGETS_PATH.read_text())
ARCHIVE = json.loads(ARCHIVE_PATH.read_text()) if ARCHIVE_PATH.exists() else None

ROWS = []       # (stage, item, expected, got, tol, status, note)
_fail = 0


def rnd(x, nd):
    """Round half away from zero, the manuscript's convention."""
    if x is None:
        return None
    f = 10 ** nd
    return math.floor(abs(x) * f + 0.5) / f * (1 if x >= 0 else -1)


OVERRIDE = TARGETS.get("canonical_overrides", {})


def check(stage, item, expected, got, tol=0.0, note="", nd=None):
    """Compare one computed value against its target.

    Where the manuscript's printed value is known to disagree with the frozen record, the
    CANONICAL value is asserted instead and the manuscript's value is reported as a
    discrepancy. A known display error must not be able to look like a reproduction
    failure, and must not be able to hide either.
    """
    global _fail
    ov = OVERRIDE.get(item)
    if ov and isinstance(ov, dict):
        ms = expected
        expected, nd, tol = ov["canonical"], ov.get("nd", nd), ov.get("tol", tol)
        note = (note + " " if note else "") + \
            f"canonical asserted; manuscript prints {ms} (see {ov['discrepancy']})"
    if expected is None or got is None:
        ok = expected is None and got is None
        diff = ""
    elif isinstance(expected, bool) or isinstance(got, bool):
        ok, diff = bool(expected) == bool(got), ""
    elif isinstance(expected, (int, float)) and isinstance(got, (int, float)):
        g = rnd(got, nd) if nd is not None else got
        ok = abs(g - expected) <= tol + 1e-12
        diff = f"{g - expected:+.6g}"
    else:
        ok, diff = str(expected) == str(got), ""
    if not ok:
        _fail += 1
    ROWS.append({"stage": stage, "item": item, "expected": expected,
                 "got": rnd(got, nd) if (nd is not None and isinstance(got, float)) else got,
                 "tolerance": tol, "difference": diff,
                 "status": "PASS" if ok else "FAIL", "note": note})
    return ok


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "reproduction_output"))
    ap.add_argument("--draws", type=int, default=10000,
                    help="bootstrap draws; the frozen analysis used 10000. Lowering this "
                         "changes interval endpoints and is for smoke-testing only.")
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--targets", default=None,
                    help="an alternative manuscript target file. The default is the "
                         "CURRENT corrected manuscript; the superseded draft's targets "
                         "are in reproducibility/manuscript_targets_archive.json.")
    a = ap.parse_args(argv)
    if a.targets:
        global TARGETS, OVERRIDE
        TARGETS = json.loads(Path(a.targets).read_text())
        OVERRIDE = TARGETS.get("canonical_overrides", {})
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    exact = a.draws == 10000

    print(__doc__.strip().splitlines()[0])
    print(f"\nmanuscript targets: {TARGETS.get('manuscript_version', 'unversioned')}"
          f"  ({a.targets or TARGETS_PATH.name})")
    print(f"\nbootstrap draws: {a.draws}" + ("" if exact else
          "   *** NOT the frozen 10000: intervals will not match the manuscript ***"))

    # ---------------------------------------------------------------- 1 checksums
    print("\n[1] checksums")
    sums, ok = D.verify_checksums()
    for name, st, detail in sums:
        check("checksums", name, "PASS", st, note=detail)
        print(f"    {st}  {name}  {detail}")

    # ---------------------------------------------------------------- 2 schema
    print("\n[2] schema")
    doc, cells = D.load_cells()
    errs = D.validate_cells(doc, cells)
    check("schema", "per-cell table structurally valid", 0, len(errs), note="; ".join(errs))
    print(f"    {'PASS' if not errs else 'FAIL'}  {len(cells)} cells, "
          f"{doc['n_clusters']} clusters, {doc['n_relations']} relations")
    OW = [s["id"] for s in doc["systems"] if s["id"] != "gpt-5.2"]
    ds = TARGETS["dataset"]
    check("schema", "held-out manuscripts", ds["held_out_selected"], doc["n_clusters"])
    check("schema", "relations per system", ds["relations_per_system_extension"],
          doc["n_relations"])
    check("schema", "open-weight systems in the extension",
          ds["open_weight_systems_extension"], len(OW))
    check("schema", "defect families", ds["defect_families"], len(doc["families"]))
    check("schema", "domains", ds["domains"], len(doc["domains"]))

    # ------------------------------------------------- 3,4 counts and estimators
    print("\n[3] rung counts        [4] estimators")
    lad = {r["rung"]: r for r in C.ladder(cells, OW)}
    # the current manuscript's own per-rung figures, checked against recomputed outcomes
    for t in TARGETS["ladder_e0"]:
        r = lad[t["rung"]]
        check("counts", f"manuscript {t['rung']} E0 hits", t["hits"], r["hits"])
        check("counts", f"manuscript {t['rung']} E0 n", t["n"], r["n_e0"])
        check("counts", f"manuscript {t['rung']} E0 rate %", t["rate_pct"],
              100 * r["sensitivity"], tol=0.05, nd=1)
    for t in TARGETS["ladder_e1_false_alarms"]:
        r = lad[t["rung"]]
        check("counts", f"manuscript {t['rung']} E1 false alarms", t["fas"],
              r["false_alarms"])
        check("counts", f"manuscript {t['rung']} E1 n", t["n"], r["n_e1"])
        check("counts", f"manuscript {t['rung']} E1 FA rate %", t["rate_pct"],
              100 * r["false_alarm_rate"], tol=0.05, nd=1)
    for rung, v in TARGETS["ladder_pooled_balanced_accuracy_pct"].items():
        check("estimators", f"manuscript {rung} balanced accuracy %", v,
              100 * lad[rung]["balanced_accuracy"], tol=0.05, nd=1)
    for rung, v in TARGETS["ladder_pooled_dprime"].items():
        check("estimators", f"manuscript {rung} d' (2dp)", v, lad[rung]["dprime"],
              tol=0.005, nd=2)
    for t in TARGETS["canonical_ladder"]["rows"]:
        r = lad[t["rung"]]
        check("counts", f"{t['rung']} complete-case n", t["n"], r["n_e0"])
        check("counts", f"{t['rung']} E0 hits", t["hits"], r["hits"])
        check("counts", f"{t['rung']} E1 false alarms", t["false_alarms"],
              r["false_alarms"])
        check("counts", f"{t['rung']} E0 sensitivity %", t["sensitivity_pct"],
              100 * r["sensitivity"], tol=0.05, nd=1)
        check("counts", f"{t['rung']} E1 false-alarm rate %", t["false_alarm_rate_pct"],
              100 * r["false_alarm_rate"], tol=0.05, nd=1)
        check("estimators", f"{t['rung']} balanced accuracy %",
              t["balanced_accuracy_pct"], 100 * r["balanced_accuracy"], tol=0.05, nd=1)
        check("estimators", f"{t['rung']} d'", t["dprime"], r["dprime"],
              tol=0.0005, nd=3)
    for k in ("counts", "estimators"):
        n = sum(1 for r in ROWS if r["stage"] == k)
        f = sum(1 for r in ROWS if r["stage"] == k and r["status"] == "FAIL")
        print(f"    {'PASS' if not f else 'FAIL'}  {k}: {n - f}/{n}")

    # ------------------------------------------------- 5,6 contrasts, intervals
    print("\n[5] six paired contrasts   [6] cluster-bootstrap intervals")
    table = []
    for row in TARGETS["contrasts_table1"]["rows"]:
        a_, b_ = row["from"], row["to"]
        ba = C.contrast(cells, a_, b_, OW, "balanced_accuracy", "pooled", draws=a.draws)
        dp = C.contrast(cells, a_, b_, OW, "dprime", "pooled", draws=a.draws)
        bb = C.contrast(cells, a_, b_, OW, "balanced_accuracy", "system_balanced",
                        draws=a.draws)
        db = C.contrast(cells, a_, b_, OW, "dprime", "system_balanced", draws=a.draws)
        name = f"{a_}->{b_}"
        check("contrasts", f"{name} paired n", row["n"], ba["n_pairs"])
        check("contrasts", f"{name} balanced accuracy pp", row["balanced_accuracy_pp"],
              ba["point"], tol=0.005, nd=2)
        check("contrasts", f"{name} d'", row["dprime"], dp["point"], tol=0.005, nd=2)
        if exact:
            check("intervals", f"{name} BA CI lo", row["ba_ci"][0], ba["ci95_lo"],
                  tol=0.005, nd=2)
            check("intervals", f"{name} BA CI hi", row["ba_ci"][1], ba["ci95_hi"],
                  tol=0.005, nd=2)
            check("intervals", f"{name} d' CI lo", row["dp_ci"][0], dp["ci95_lo"],
                  tol=0.005, nd=2)
            check("intervals", f"{name} d' CI hi", row["dp_ci"][1], dp["ci95_hi"],
                  tol=0.005, nd=2)
        table.append({"contrast": name, "n_pairs": ba["n_pairs"],
                      "ba_pooled": ba["point"], "ba_pooled_lo": ba["ci95_lo"],
                      "ba_pooled_hi": ba["ci95_hi"],
                      "ba_balanced": bb["point"], "ba_balanced_lo": bb["ci95_lo"],
                      "ba_balanced_hi": bb["ci95_hi"],
                      "dp_pooled": dp["point"], "dp_pooled_lo": dp["ci95_lo"],
                      "dp_pooled_hi": dp["ci95_hi"],
                      "dp_balanced": db["point"], "dp_balanced_lo": db["ci95_lo"],
                      "dp_balanced_hi": db["ci95_hi"],
                      "pooled_excludes_zero_ba": ba["excludes_zero"],
                      "pooled_excludes_zero_dp": dp["excludes_zero"],
                      "balanced_excludes_zero_dp": db["excludes_zero"]})
    u = TARGETS["unrounded_central_result"]
    ba = C.contrast(cells, "relation", "binary", OW, "balanced_accuracy", "pooled",
                    draws=a.draws)
    dp = C.contrast(cells, "relation", "binary", OW, "dprime", "pooled", draws=a.draws)
    cr = C.contrast(cells, "category", "relation", OW, "dprime", "pooled", draws=a.draws)
    check("contrasts", "unrounded central balanced accuracy pp",
          u["balanced_accuracy_pp"], ba["point"], tol=0.0005, nd=3)
    check("contrasts", "unrounded central d'", u["dprime"], dp["point"],
          tol=0.0005, nd=3)
    check("contrasts", "unrounded category->relation d'",
          u["category_to_relation_dprime"], cr["point"], tol=0.0005, nd=3)
    if exact:
        for lbl, want, got in [("BA CI lo", u["ba_ci"][0], ba["ci95_lo"]),
                               ("BA CI hi", u["ba_ci"][1], ba["ci95_hi"]),
                               ("d' CI lo", u["dp_ci"][0], dp["ci95_lo"]),
                               ("d' CI hi", u["dp_ci"][1], dp["ci95_hi"]),
                               ("cat->rel d' CI lo", u["category_to_relation_dp_ci"][0],
                                cr["ci95_lo"]),
                               ("cat->rel d' CI hi", u["category_to_relation_dp_ci"][1],
                                cr["ci95_hi"])]:
            check("intervals", f"unrounded {lbl}", want, got, tol=0.0005, nd=3)
    rp = TARGETS.get("relation_to_verdict_paired_pooled")
    if rp:
        pr = C.eligible(cells, "relation", "binary", OW)
        rh = sum(x["a"]["e0_hit"] for x in pr)
        vh = sum(x["b"]["e0_hit"] for x in pr)
        check("estimand", "paired pooled n", rp["n"], len(pr))
        check("estimand", "paired pooled raw difference pp", rp["raw_difference_pp"],
              100 * (vh - rh) / len(pr), tol=0.0005, nd=4)
        ba = C.contrast(cells, "relation", "binary", OW, "balanced_accuracy", "pooled",
                        draws=a.draws)
        dp = C.contrast(cells, "relation", "binary", OW, "dprime", "pooled", draws=a.draws)
        check("estimand", "paired pooled balanced-accuracy pp",
              rp["balanced_accuracy_pp"], ba["point"], tol=0.0005, nd=4)
        check("estimand", "paired pooled d'", rp["dprime"], dp["point"],
              tol=0.0005, nd=3)
        if exact:
            check("intervals", "paired pooled BA CI lo", rp["balanced_accuracy_ci"][0],
                  ba["ci95_lo"], tol=0.0005, nd=3)
            check("intervals", "paired pooled BA CI hi", rp["balanced_accuracy_ci"][1],
                  ba["ci95_hi"], tol=0.0005, nd=3)
            check("intervals", "paired pooled d' CI lo exact",
                  rp["dprime_ci_lo_exact"], dp["ci95_lo"], tol=5e-9)
            # the rounding convention itself, not only the value
            check("intervals", "paired pooled d' CI lo displayed at 2dp",
                  rp["dprime_ci_lo_display_2dp"], dp["ci95_lo"], tol=1e-9, nd=2)
            check("intervals", "paired pooled d' CI hi", rp["dprime_ci_hi"],
                  dp["ci95_hi"], tol=0.0005, nd=3)
    for t in TARGETS["weighting_sensitive_dprime"]:
        r = C.contrast(cells, t["from"], t["to"], OW, "dprime", t["weighting"],
                       draws=a.draws)
        nm = f"{t['from']}->{t['to']} {t['weighting']}"
        check("weighting", f"{nm} d'", t["dprime"], r["point"], tol=0.005, nd=2)
        if exact:
            check("weighting", f"{nm} CI lo", t["ci"][0], r["ci95_lo"], tol=0.005, nd=2)
            check("weighting", f"{nm} CI hi", t["ci"][1], r["ci95_hi"], tol=0.005, nd=2)
            check("weighting", f"{nm} excludes zero", t["excludes_zero"],
                  r["excludes_zero"])
    for k in ("contrasts", "intervals", "weighting"):
        n = sum(1 for r in ROWS if r["stage"] == k)
        f = sum(1 for r in ROWS if r["stage"] == k and r["status"] == "FAIL")
        if n:
            print(f"    {'PASS' if not f else 'FAIL'}  {k}: {n - f}/{n}")

    # ---------------------------------------------------------- 7 other experiments
    print("\n[7] other experiments")
    stats = D.load("public_sufficient_statistics.json")
    rr = D.load("research_results.json")
    sa = D.load("scorer_audit_items.json")

    bb_ = TARGETS["broader_benchmark"]
    dv = stats["experiments"]["discovery_vs_localized"]["pooled"]
    check("experiments", "broader blind x", bb_["blind"]["x"], dv["blind"]["x"])
    check("experiments", "broader blind n", bb_["blind"]["n"], dv["blind"]["n"])
    check("experiments", "broader localized x", bb_["relation_localized"]["x"],
          dv["targeted"]["x"])
    check("experiments", "broader localized n", bb_["relation_localized"]["n"],
          dv["targeted"]["n"])
    diff = 100 * (dv["targeted"]["x"] - dv["blind"]["x"]) / dv["blind"]["n"]
    check("experiments", "broader difference pp", bb_["difference_pp"], diff,
          tol=0.05, nd=1)

    ts = TARGETS["three_state_localized"]
    tr = rr["three_state_localized"]
    for k, key in [("E0", "E0_defective"), ("E1", "E1_as_published"),
                   ("E2", "E2_alternate"), ("all_three", "correct_in_all_three")]:
        check("experiments", f"three-state {k} x", ts[k]["x"], tr[key]["x"])
        check("experiments", f"three-state {k} n", ts[k]["n"], tr[key]["n"])
        check("experiments", f"three-state {k} %", ts[k]["pct"],
              100 * tr[key]["x"] / tr[key]["n"], tol=0.05, nd=1)
    check("experiments", "cited relation but wrong verdict",
          ts["cited_relation_but_wrong_verdict"], tr["cited_relation_but_wrong_verdict"])

    ag, at = TARGETS["agentic"], stats["experiments"]["agentic"]
    check("experiments", "agentic direct x", ag["direct"]["x"], at["direct_blind"]["x"])
    check("experiments", "agentic agentic x", ag["agentic"]["x"], at["agentic_blind"]["x"])
    check("experiments", "agentic difference pp", ag["difference_pp"],
          100 * (at["agentic_blind"]["x"] - at["direct_blind"]["x"]) / at["n_paired_cases"],
          tol=0.05, nd=1)

    fz = stats["experiments"]["information_transfer"]["frozen_contrasts"]
    ti = TARGETS["information_transfer"]
    for key in ("relevant_vs_irrelevant_rationale", "relevant_vs_filler"):
        spec = ti[key]
        fc = fz[spec["contrast"]]
        # paired discordant cells: (b - c) / n, never a difference of two arm rates
        pp = 100 * (fc["b"] - fc["c"]) / fc["n"]
        check("experiments", f"transfer {key} pp", spec["manuscript_pp"], pp,
              tol=0.05, nd=1, note="paired (b-c)/n on the frozen contrast")

    an = rr["frontier"]["anthropic"]
    fc = TARGETS["frontier_claude_sonnet_5_5"]
    acc = an["accuracy"]["primary_strict_parser"]
    check("experiments", "Claude strict verdicts", fc["strict_parsed_verdicts"],
          acc["n_scored"])
    check("experiments", "Claude strict correct", fc["strict_correct"], acc["n_correct"])
    check("experiments", "Claude strict accuracy %", fc["strict_accuracy_pct"],
          acc["accuracy_pct"], tol=0.05, nd=1)
    check("experiments", "Claude refusals are not scored as errors", True,
          acc["n_scored"] < 60, note="strict denominator excludes refused/unparseable")

    # The scorer assessments came from language-model chat sessions, not human reviewers
    # (corrected 2026-11-16). They no longer support any claim, so what is asserted here is
    # only that the published counts are internally consistent and correctly LABELLED --
    # never that they validate the scorer.
    t = sa["audits"]["targeted"]; b = sa["audits"]["blind"]
    LV = ["Yes", "Partially", "No", "Ambiguous / Cannot determine"]
    tot = {k: sum(i["counts"][k] for i in t["items"]) for k in LV}
    nj = sum(tot.values())
    check("provenance", "targeted assessment judgements are internally consistent",
          t["total_judgments"], nj)
    check("provenance", "blind assessment judgements are internally consistent",
          b["total_judgments"], sum(sum(i["counts"].values()) for i in b["items"]))
    check("provenance", "assessments are labelled as AI sessions, not reviewers", True,
          "n_sessions" in t["items"][0] and "n_reviewers" not in t["items"][0])
    check("provenance", "the file states it is not human validation", True,
          "not_human_validation" in sa)
    check("provenance", "the scorer-validity verdict is withdrawn", "WITHDRAWN_2026_11_16",
          D.load("fair_scoring_support.json")["scorer_audit"]["verdict"]["status"])
    check("provenance", "the correction scenarios are labelled exploratory",
          "EXPLORATORY_NOT_EMPIRICALLY_SUPPORTED",
          rr["scorer_correction_scenarios"]["status"])

    # The gold-label exercise is a genuine human assessment, verified against the private
    # records on 2026-11-22. It is NOT one of the two AI-session scorer screens, and the
    # published block must keep the two distinct.
    gl = rr["gold_label_validation"]
    glt = TARGETS["gold_label_validation"]
    check("provenance", "gold-label status", glt["status"], gl["status"])
    check("provenance", "gold-label volunteers", glt["n_volunteers"], gl["n_volunteers"])
    check("provenance", "gold-label relations assessed",
          glt["n_relations_assessed"], gl["n_relations_assessed"])
    check("provenance", "gold-label assigned judgments",
          glt["assigned_judgments"], gl["assigned_judgments"])
    check("provenance", "gold-label completed judgments",
          glt["completed_judgments"], gl["completed_judgments"])
    check("provenance", "gold-label agreement x",
          glt["agreement"]["x"], gl["agreement_overall"]["x"])
    check("provenance", "gold-label agreement n",
          glt["agreement"]["n"], gl["agreement_overall"]["n"])
    check("provenance", "gold-label agreement %", glt["agreement"]["pct"],
          100 * gl["agreement_overall"]["x"] / gl["agreement_overall"]["n"],
          tol=0.05, nd=1)
    check("provenance", "gold-label defective x",
          glt["defective_e0"]["x"], gl["agreement_defective_items"]["x"])
    check("provenance", "gold-label valid x",
          glt["valid_e1"]["x"], gl["agreement_control_items"]["x"])
    check("provenance", "gold-label false alarms on valid",
          glt["false_alarms_on_valid"], gl["false_alarms_on_controls"]["x"])
    # completed + skipped must equal assigned, so no count can drift unnoticed
    check("provenance", "gold-label judgments reconcile", glt["assigned_judgments"],
          gl["completed_judgments"] + gl["skipped_judgments"])
    # the two exercises must stay distinct, and the scope limit must stay stated
    check("provenance", "gold-label kept distinct from the AI scorer screens", True,
          "distinct_from_the_scorer_assessments" in gl)
    check("provenance", "gold-label scope limit is stated", True,
          "scope_limit" in gl and "does NOT establish human performance" in gl["scope_limit"])

    n = sum(1 for r in ROWS if r["stage"] == "experiments")
    f = sum(1 for r in ROWS if r["stage"] == "experiments" and r["status"] == "FAIL")
    print(f"    {'PASS' if not f else 'FAIL'}  experiments: {n - f}/{n}")

    # ---------------------------------------------------------------- 8 outputs
    print("\n[8] outputs")
    with open(out / "table1_contrasts.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0]))
        w.writeheader(); w.writerows(table)
    with open(out / "ladder_table.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["rung", "n_e0", "hits", "sensitivity_pct", "n_e1", "false_alarms",
                    "false_alarm_pct", "balanced_accuracy_pct", "dprime"])
        for r in C.ladder(cells, OW):
            w.writerow([r["rung"], r["n_e0"], r["hits"], f"{100*r['sensitivity']:.1f}",
                        r["n_e1"], r["false_alarms"], f"{100*r['false_alarm_rate']:.1f}",
                        f"{100*r['balanced_accuracy']:.1f}", f"{r['dprime']:.3f}"])
    print(f"    PASS  wrote table1_contrasts.csv, ladder_table.csv")
    figs = 0
    if not a.no_figures:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            lad2 = C.ladder(cells, OW)
            fig, ax = plt.subplots(figsize=(7, 3.6), constrained_layout=True)
            x = range(len(lad2))
            ax.bar([i - 0.2 for i in x], [100 * r["sensitivity"] for r in lad2], 0.4,
                   label="E0 sensitivity")
            ax.bar([i + 0.2 for i in x], [100 * r["false_alarm_rate"] for r in lad2], 0.4,
                   label="E1 false-alarm rate")
            ax.set_xticks(list(x))
            ax.set_xticklabels([r["rung"] for r in lad2])
            ax.set_ylabel("per cent")
            ax.set_title("Four-rung ladder: detection and false alarms (descriptive)")
            ax.legend(frameon=False)
            fig.savefig(out / "fig_ladder.png", dpi=150); plt.close(fig)
            fig, ax = plt.subplots(figsize=(7, 4), constrained_layout=True)
            ys = list(range(len(table)))[::-1]
            ax.errorbar([r["ba_pooled"] for r in table], ys, fmt="o",
                        xerr=[[r["ba_pooled"] - r["ba_pooled_lo"] for r in table],
                              [r["ba_pooled_hi"] - r["ba_pooled"] for r in table]],
                        capsize=3)
            ax.axvline(0, color="k", lw=0.8)
            ax.set_yticks(ys)
            ax.set_yticklabels([r["contrast"] for r in table])
            ax.set_xlabel("balanced-accuracy difference (pp), pooled")
            ax.set_title("Six paired contrasts, manuscript-cluster bootstrap")
            fig.savefig(out / "fig_contrasts.png", dpi=150); plt.close(fig)
            figs = 2
            print(f"    PASS  wrote fig_ladder.png, fig_contrasts.png")
        except ImportError:
            print("    SKIP  matplotlib not installed; figures not regenerated")

    # ---------------------------------------------------------- GPT-5.2 (stage 7b)
    #
    # The previous release excluded GPT-5.2 from every cell-level test, which is why an
    # export bug that collapsed its blind E0 outcomes from 18 hits to 2 survived a full
    # audit. These assertions check the cell table itself, and cross-check it against the
    # canonical frontier aggregates carried in research_results.json, so the two can never
    # silently disagree again.
    print("\n[7b] GPT-5.2")
    G = ["gpt-5.2"]
    gt = TARGETS["gpt_5_2"]
    glad = {r["rung"]: r for r in C.ladder(cells, G)}
    canon_rungs = (rr.get("frontier", {}).get("openai", {}) or {}).get("rungs", {})
    RUNG_KEY = {"blind": "BLIND_FINDING_LIST",
                "category": "CATEGORY_TARGETED_FINDING_LIST",
                "relation": "RELATION_TARGETED_FINDING_LIST",
                "binary": "RELATION_LOCALIZED_BINARY_VERDICT"}
    for t in gt["ladder"]:
        r = glad[t["rung"]]
        check("gpt", f"{t['rung']} E0 hits", t["hits"], r["hits"])
        check("gpt", f"{t['rung']} E0 n", t["n"], r["n_e0"])
        check("gpt", f"{t['rung']} E0 rate %", t["rate_pct"],
              100 * r["sensitivity"], tol=0.05, nd=1)
        check("gpt", f"{t['rung']} E1 false alarms", t["false_alarms"], r["false_alarms"])
        check("gpt", f"{t['rung']} E1 n", t["n"], r["n_e1"])
        check("gpt", f"{t['rung']} E1 FA rate %", t["fa_rate_pct"],
              100 * r["false_alarm_rate"], tol=0.05, nd=1)
        check("gpt", f"{t['rung']} balanced accuracy %",
              (t["rate_pct"] + (100.0 - t["fa_rate_pct"])) / 2.0,
              100 * r["balanced_accuracy"], tol=0.1, nd=1,
              note="balanced accuracy implied by the asserted counts")
        # the cell table must agree with the canonical frontier aggregate, independently
        ck = canon_rungs.get(RUNG_KEY[t["rung"]], {})
        check("gpt", f"{t['rung']} cell table agrees with canonical aggregate",
              ck.get("detected"), r["hits"],
              note="research_results.json frontier.openai.rungs")
        check("gpt", f"{t['rung']} canonical aggregate n_scored",
              ck.get("n_scored"), r["n_e0"])

    rv = gt["relation_to_verdict"]
    pairs = C.eligible(cells, "relation", "binary", G)
    rh = sum(p["a"]["e0_hit"] for p in pairs)
    vh = sum(p["b"]["e0_hit"] for p in pairs)
    check("gpt", "relation->verdict paired n", rv["paired_n"], len(pairs))
    # the corrected manuscript states this to two decimals; compare at its own precision
    check("gpt", "relation->verdict raw difference pp", rv["raw_difference_pp"],
          100 * (vh - rh) / len(pairs), tol=0.005, nd=2)
    for metric, key, cikey, tol, nd in (
            ("balanced_accuracy", "balanced_accuracy_pp", "balanced_accuracy_ci", 0.005, 2),
            ("dprime", "dprime", "dprime_ci", 1e-6, 7)):
        for w in ("pooled", "system_balanced"):
            r = C.contrast(cells, "relation", "binary", G, metric, w, draws=a.draws)
            check("gpt", f"relation->verdict {metric} {w}", rv[key], r["point"],
                  tol=tol, nd=nd)
            if exact and w == "pooled":
                check("gpt", f"relation->verdict {metric} CI lo", rv[cikey][0],
                      r["ci95_lo"], tol=0.05, nd=2)
                check("gpt", f"relation->verdict {metric} CI hi", rv[cikey][1],
                      r["ci95_hi"], tol=0.05, nd=2)
    if "dprime_display_2dp" in rv:
        r = C.contrast(cells, "relation", "binary", G, "dprime", "pooled", draws=a.draws)
        check("gpt", "relation->verdict d' displayed at 2dp", rv["dprime_display_2dp"],
              r["point"], tol=1e-9, nd=2)
    if "e1_false_alarms" in TARGETS.get("frontier_gpt_5_2", {}):
        for rung, fa in TARGETS["frontier_gpt_5_2"]["e1_false_alarms"].items():
            check("gpt", f"manuscript {rung} E1 false alarms", fa,
                  glad[rung]["false_alarms"])
        for rung, pct in TARGETS["frontier_gpt_5_2"]["e0_rate_pct"].items():
            check("gpt", f"manuscript {rung} E0 rate %", pct,
                  100 * glad[rung]["sensitivity"], tol=0.05, nd=1)
    # a single system: the two weightings must coincide exactly, not merely closely
    for metric in ("balanced_accuracy", "dprime"):
        p_ = C.contrast(cells, "relation", "binary", G, metric, "pooled", draws=a.draws)
        b_ = C.contrast(cells, "relation", "binary", G, metric, "system_balanced",
                        draws=a.draws)
        check("gpt", f"one system: {metric} weightings coincide", p_["point"], b_["point"],
              tol=1e-12)
    # all six GPT contrasts must be computable and carry an interval
    for a_, b_ in C.SIX:
        r = C.contrast(cells, a_, b_, G, "balanced_accuracy", "pooled", draws=a.draws)
        check("gpt", f"{a_}->{b_} paired n", 60, r["n_pairs"])
        check("gpt", f"{a_}->{b_} has an interval", True,
              r["ci95_lo"] is not None and r["ci95_hi"] is not None)
        check("gpt", f"{a_}->{b_} bootstrap clusters", 21, r["n_clusters"])

    # ---------------------------------------- raw vs fair estimand (stage 7c)
    print("\n[7c] paired versus marginal raw effects")
    rf = TARGETS["open_weight_raw_vs_fair"]
    pr = rf["paired_relation_to_verdict"]
    pairs = C.eligible(cells, "relation", "binary", OW)
    rh = sum(p["a"]["e0_hit"] for p in pairs)
    vh = sum(p["b"]["e0_hit"] for p in pairs)
    check("estimand", "paired eligible n", pr["n"], len(pairs))
    check("estimand", "paired relation hits", pr["relation_hits"], rh)
    check("estimand", "paired verdict hits", pr["verdict_hits"], vh)
    check("estimand", "paired pooled raw pp", pr["pooled_raw_pp"],
          100 * (vh - rh) / len(pairs), tol=0.0005, nd=4)
    check("estimand", "paired pooled balanced-accuracy pp",
          pr["pooled_balanced_accuracy_pp"],
          C.contrast(cells, "relation", "binary", OW, "balanced_accuracy", "pooled",
                     draws=a.draws)["point"], tol=0.0005, nd=4)
    import collections as _c
    _by = _c.defaultdict(list)
    for p in pairs:
        _by[p["system"]].append(p)
    _v = [100 * (sum(x["b"]["e0_hit"] for x in v) - sum(x["a"]["e0_hit"] for x in v)) / len(v)
          for k, v in sorted(_by.items())]
    check("estimand", "paired system-balanced raw pp", pr["system_balanced_raw_pp"],
          sum(_v) / len(_v), tol=0.0005, nd=4)
    mg = rf["marginal_relation_to_verdict"]
    check("estimand", "marginal relation hits", mg["relation"]["hits"], lad["relation"]["hits"])
    check("estimand", "marginal relation n", mg["relation"]["n"], lad["relation"]["n_e0"])
    check("estimand", "marginal raw difference pp", mg["raw_difference_pp"],
          100 * (lad["binary"]["sensitivity"] - lad["relation"]["sensitivity"]),
          tol=0.0005, nd=4)
    # the two must NOT be equal; quoting one for the other is the error being guarded
    check("estimand", "paired and marginal raw effects differ", True,
          abs(pr["pooled_raw_pp"] - mg["raw_difference_pp"]) > 0.1)
    for k in ("gpt", "estimand"):
        n = sum(1 for r in ROWS if r["stage"] == k)
        f = sum(1 for r in ROWS if r["stage"] == k and r["status"] == "FAIL")
        print(f"    {'PASS' if not f else 'FAIL'}  {k}: {n - f}/{n}")

    # -------------------------------------------- metric scale (stage 7d)
    #
    # The point of this stage: a raw difference and a balanced-accuracy difference are not
    # on the same scale, so the gap between them is NOT a false-alarm penalty. Half of a
    # Youden's J difference is the metric's own division by two. Asserting the identity
    # and the split stops the paper, the data and the page from drifting apart on it.
    print("\n[7d] metric scale and Youden's J")
    msd = TARGETS.get("metric_scale_decomposition")
    if msd:
        for key, systems in (("open_weight_relation_to_verdict", OW),
                             ("gpt_5_2_relation_to_verdict", ["gpt-5.2"])):
            t = msd[key]
            d_ = C.decompose(cells, "relation", "binary", systems)
            check("scale", f"{key} paired n", t["n"], d_["n_pairs"])
            for f_, tol, nd_ in (("raw_detection_difference_pp", 0.0005, 4),
                                 ("false_alarm_difference_pp", 0.0005, 4),
                                 ("youden_j_difference_pp", 0.0005, 4),
                                 ("balanced_accuracy_difference_pp", 0.0005, 4),
                                 ("apparent_contraction_pp", 0.0005, 4),
                                 ("contraction_from_false_alarms_pp", 0.0005, 4),
                                 ("contraction_from_metric_halving_pp", 0.0005, 4)):
                check("scale", f"{key} {f_}", t[f_], d_[f_], tol=tol, nd=nd_)
            check("scale", f"{key} share from false alarms", t["share_from_false_alarms"],
                  d_["share_from_false_alarms"], tol=0.0005, nd=4)
            check("scale", f"{key} identity dJ = 2*dBA", True,
                  d_["identity_j_equals_twice_ba"])
            # the misreading this guards against: the gap is NOT mostly false alarms
            check("scale", f"{key} metric halving is the larger share", True,
                  d_["contraction_from_metric_halving_pp"] >
                  d_["contraction_from_false_alarms_pp"],
                  note="if this ever flips, the paper's framing must change with it")
        # the identity must hold on every rung, not only in the contrast
        from .estimators import identity_check
        for r in C.ladder(cells, OW):
            check("scale", f"{r['rung']} J = 2BA-1", True, identity_check(r) < 1e-12)

    # ------------------------------------- false alarms and robustness (stage 7g)
    print("\n[7g] false-alarm inference, scorer sensitivity, per system")
    rb = D.load("robustness.json")
    fai = TARGETS.get("false_alarm_inference")
    if fai:
        pr = C.eligible(cells, "relation", "binary", OW)
        np_ = len(pr)
        fa_a = sum(x["a"]["e1_false_alarm"] for x in pr)
        fa_b = sum(x["b"]["e1_false_alarm"] for x in pr)
        bb = sum(1 for x in pr if x["b"]["e1_false_alarm"] and not x["a"]["e1_false_alarm"])
        cc = sum(1 for x in pr if x["a"]["e1_false_alarm"] and not x["b"]["e1_false_alarm"])
        check("falsealarm", "paired n", fai["n"], np_)
        check("falsealarm", "relation-list false alarms", fai["relation_false_alarms"], fa_a)
        check("falsealarm", "verdict false alarms", fai["verdict_false_alarms"], fa_b)
        check("falsealarm", "difference pp", fai["difference_pp"],
              100 * (fa_b - fa_a) / np_, tol=5e-4, nd=4)
        check("falsealarm", "discordance b", fai["discordance"]["verdict_only_b"], bb)
        check("falsealarm", "discordance c", fai["discordance"]["list_only_c"], cc)
        # the published interval must match the published point, and exclude zero
        pub = rb["false_alarm_inference"]
        check("falsealarm", "published difference matches recomputed",
              fai["difference_pp"], pub["paired_difference_pp"], tol=5e-4, nd=4)
        check("falsealarm", "interval excludes zero", True,
              pub["primary_interval"]["excludes_zero"])
        check("falsealarm", "McNemar is declared unclustered", True,
              "CAVEAT" in pub["exact_mcnemar"] and "NOT" in pub["exact_mcnemar"]["CAVEAT"])
        check("falsealarm", "the cost side is not reported without a denominator", True,
              pub["relation_targeted_list"]["n"] == np_
              and pub["relation_localized_verdict"]["n"] == np_)
    scs = TARGETS.get("scorer_confound_sensitivity")
    if scs:
        pub = rb["scorer_confound_sensitivity"]
        check("scorer", "frozen Youden J", scs["frozen_youden_j_pp"],
              pub["frozen_scorers"]["youden_j_difference_pp"], tol=5e-4, nd=4)
        check("scorer", "common-rule Youden J", scs["common_rule_youden_j_pp"],
              pub["common_evidence_localisation_rule"]["youden_j_difference_pp"],
              tol=5e-4, nd=4)
        check("scorer", "retained fraction", scs["retained_fraction"],
              pub["retained_fraction_of_youden_j"], tol=5e-4, nd=4)
        # the scientific point: J survives the scoring change, raw rates do not
        check("scorer", "J is robust to the scoring choice", True,
              pub["retained_fraction_of_youden_j"] > 0.8)
        check("scorer", "the raw rate is NOT robust to the scoring choice", True,
              abs(pub["common_evidence_localisation_rule"]["raw_difference_pp"]) <
              0.5 * abs(pub["frozen_scorers"]["raw_difference_pp"]))
        check("scorer", "no fifth condition is claimed", False,
              scs["fifth_condition_run"])
        check("scorer", "the file disclaims a format/scorer decomposition", True,
              "HAS NOT BEEN RUN" in pub["what_this_does_not_establish"])
        cm = pub["common_evidence_localisation_rule"]
        check("scorer", "common-rule dFPR", scs["common_rule_false_alarm_pp"],
              cm["false_alarm_difference_pp"], tol=5e-4, nd=4)
        if exact:
            for lbl, key, want in (("dTPR", "raw_difference_ci95_pp",
                                    scs["common_rule_raw_ci95_pp"]),
                                   ("dFPR", "false_alarm_difference_ci95_pp",
                                    scs["common_rule_false_alarm_ci95_pp"])):
                check("scorer", f"common-rule {lbl} CI lo", want[0], cm[key][0],
                      tol=5e-4, nd=4)
                check("scorer", f"common-rule {lbl} CI hi", want[1], cm[key][1],
                      tol=5e-4, nd=4)
        # under the localisation endpoint the detection advantage is NOT established
        check("scorer", "common-rule dTPR interval includes zero",
              scs["common_rule_raw_includes_zero"],
              cm["raw_difference_ci95_pp"][0] < 0 < cm["raw_difference_ci95_pp"][1])
        # the two false-alarm contrasts must run in opposite directions
        check("scorer", "false-alarm contrasts have opposite signs", True,
              pub["frozen_scorers"]["false_alarm_difference_pp"] > 0 >
              cm["false_alarm_difference_pp"])
        check("scorer", "the endpoint difference is stated in the data", True,
              "the_endpoints_are_not_the_same_quantity" in pub)
        # model identities, asserted against the published systems block
        mi = TARGETS["model_identity"]
        by = {s_["id"]: s_ for s_ in doc["systems"]}
        for sid, label in mi.items():
            if sid == "source":
                continue
            check("models", f"{sid} label", label, by[sid]["label"])
            check("models", f"{sid} has a served checkpoint", True,
                  bool(by[sid].get("served_checkpoint")))
    ps = TARGETS.get("per_system")
    if ps:
        pub = rb["per_system"]
        check("persystem", "rows published", ps["n_rows"], len(pub["rows"]))
        check("persystem", "pooled is not the mean of per-system", True,
              abs(pub["pooled_raw_difference_pp"]
                  - pub["mean_of_per_system_raw_difference_pp"]) > 1e-6)
        for r in pub["rows"]:
            if r["system"] == "qwen3_8":
                check("persystem", "qwen3_8 net Youden J", ps["qwen3_8_youden_j_pp"],
                      r["youden_j_difference_pp"], tol=5e-4, nd=4)
    for k in ("falsealarm", "scorer", "persystem", "provenance"):
        nn = sum(1 for r in ROWS if r["stage"] == k)
        ff = sum(1 for r in ROWS if r["stage"] == k and r["status"] == "FAIL")
        if nn:
            print(f"    {'PASS' if not ff else 'FAIL'}  {k}: {nn - ff}/{nn}")

    # ------------------------------------------- rung ordering (stage 7e)
    ro = TARGETS.get("rung_ordering")
    if ro:
        print("\n[7e] rung ordering across metrics")
        lad2 = {r["rung"]: r for r in C.ladder(cells, OW)}
        for metric, key in (("sensitivity", "by_sensitivity"),
                            ("balanced_accuracy", "by_balanced_accuracy"),
                            ("youden_j", "by_youden_j"),
                            ("dprime", "by_dprime")):
            got = sorted(lad2, key=lambda k: -lad2[k][metric])
            check("ordering", f"rung order by {metric}", ",".join(ro[key]), ",".join(got))
        # the scientific point: three metrics agree and only d-prime differs
        check("ordering", "sensitivity, balanced accuracy and J agree", True,
              ro["by_sensitivity"] == ro["by_balanced_accuracy"] == ro["by_youden_j"])
        check("ordering", "d-prime alone reorders", True,
              ro["by_dprime"] != ro["by_sensitivity"])
        fr = ro["dprime_fragility"]
        check("ordering", "category rung false alarms", fr["category_false_alarms"],
              lad2["category"]["false_alarms"])
        check("ordering", "category rung n", fr["category_n"], lad2["category"]["n_e1"])

    # ------------------------------------------ four-rung cohort (stage 7f)
    co = TARGETS.get("four_rung_cohort")
    if co:
        print("\n[7f] four-rung cohort")
        clusters = {c["cluster"] for c in cells}
        rels = {c["relation"] for c in cells}
        check("cohort", "relations in the ladder subset", co["n_relations"], len(rels))
        check("cohort", "manuscripts covered", co["n_manuscripts"], len(clusters))
        per = collections.Counter(
            c["cluster"] for c in cells
            if c["system"] == OW[0] and c["rung"] == "blind")
        check("cohort", "minimum relations per manuscript", co["per_manuscript_min"],
              min(per.values()))
        check("cohort", "maximum relations per manuscript", co["per_manuscript_max"],
              max(per.values()))
        check("cohort", "the subset is smaller than the full corpus", True,
              co["n_relations"] < co["n_in_full_corpus"],
              note="60 of 184; the abstract must not imply all 184 ran four conditions")

    # ------------------------------------------------- manuscript discrepancies
    print("\n[*] current manuscript vs canonical record")
    disc = TARGETS["manuscript_vs_canonical_discrepancies"]["items"]
    for d_ in disc:
        ROWS.append({"stage": "discrepancy", "item": f"{d_['id']} {d_['where']}",
                     "expected": d_["manuscript"], "got": d_["canonical"],
                     "tolerance": "", "difference": "",
                     "status": "DISCREPANCY", "note": d_["why"]})
        print(f"    {d_['id']}  {d_['where']}: manuscript {d_['manuscript']}, "
              f"canonical {d_['canonical']}")
    if not disc:
        print("    0 -- the corrected manuscript agrees with the frozen record")

    # Historical discrepancies are PRESERVED, in their own report, never deleted.
    if ARCHIVE:
        hist = ARCHIVE["discrepancies"]["items"]
        hp = out / "HISTORICAL_DISCREPANCIES.json"
        (hp).write_text(json.dumps({
            "what_this_is": ARCHIVE["what_this_is"],
            "superseded_version": ARCHIVE.get("status"),
            "resolved_on": ARCHIVE.get("superseded_on"),
            "how_resolved": ARCHIVE["how_these_were_resolved"],
            "n": len(hist), "items": hist}, indent=1))
        with open(out / "HISTORICAL_DISCREPANCIES.md", "w") as fh:
            fh.write("# Historical manuscript discrepancies (archival)\n\n")
            fh.write(ARCHIVE["what_this_is"] + "\n\n")
            fh.write(ARCHIVE["how_these_were_resolved"] + "\n\n")
            fh.write("| id | where | superseded draft | canonical |\n|---|---|---|---|\n")
            for d_ in hist:
                fh.write(f"| {d_['id']} | {d_['where']} | {d_['manuscript']} | "
                         f"{d_['canonical']} |\n")
        print(f"\n[*] historical discrepancies preserved: {len(hist)} "
              f"({', '.join(d_['id'] for d_ in hist)})")
        print(f"    wrote {out}/HISTORICAL_DISCREPANCIES.md and .json")

    # ---------------------------------------------------------------- report
    with open(out / "RECONCILIATION.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["stage", "item", "expected", "got",
                                           "tolerance", "difference", "status", "note"])
        w.writeheader(); w.writerows(ROWS)
    npass = sum(1 for r in ROWS if r["status"] == "PASS")
    ndisc = sum(1 for r in ROWS if r["status"] == "DISCREPANCY")
    nassert = len(ROWS) - ndisc
    summary = {
        "assertions_checked": nassert, "passed": npass, "failed": nassert - npass,
        "manuscript_discrepancies_reported": ndisc,
        "bootstrap_draws": a.draws, "exact_frozen_bootstrap": exact,
        "figures_written": figs,
        "manuscript_version": TARGETS.get("manuscript_version", "unversioned"),
        "current_manuscript_discrepancies": ndisc,
        "historical_discrepancies_archived": (len(ARCHIVE["discrepancies"]["items"])
                                              if ARCHIVE else 0),
        "scope": ("Every assertion compares a value computed from the public research "
                  "data against the manuscript value recorded in manuscript_targets.json. "
                  "This is 100% parity across THIS set of assertions, which is not the "
                  "same as the whole manuscript being verified."),
        "failures": [r for r in ROWS if r["status"] == "FAIL"],
    }
    (out / "RECONCILIATION.json").write_text(json.dumps(summary, indent=1))
    print(f"\n{'='*64}\n{npass}/{nassert} assertions PASS"
          f"{'' if npass == nassert else f'   {nassert-npass} FAIL'}"
          f"   |  current-manuscript discrepancies: {ndisc}"
          + (f"   |  historical archived: {len(ARCHIVE['discrepancies']['items'])}"
             if ARCHIVE else ""))
    if npass != nassert:
        for r in ROWS:
            if r["status"] == "FAIL":
                print(f"  FAIL [{r['stage']}] {r['item']}: expected {r['expected']}, "
                      f"got {r['got']} ({r['note']})")
    print(f"wrote {out}/RECONCILIATION.csv and RECONCILIATION.json")
    return 0 if npass == nassert else 1


if __name__ == "__main__":
    raise SystemExit(main())
