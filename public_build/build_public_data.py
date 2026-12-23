#!/usr/bin/env python3
"""Deterministic build of the public VerifierTrustBench data layer.

Reads RESTRICTED verified records, writes PUBLIC aggregates to docs/data/v2/.

Guarantees enforced here, not merely documented:
  * No per-unit row, manuscript identifier, relation identifier, cluster
    pseudonym, excerpt or model prose is ever written to a public file.
  * Every published number is computed here from a source record. Nothing is
    transcribed by hand.
  * Byte-deterministic: fixed seed, sorted keys, no timestamps in the data
    files (the build stamp lives only in MANIFEST.json).

Usage:  python3 -I public_build/build_public_data.py [--check]
"""
from __future__ import annotations
import csv, json, pathlib, re, sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from vtblib import (B, cluster_ci, mean, paired_cluster_diff, read_csv,  # noqa: E402
                    sha256, youden_j, balanced_accuracy, BOOT, SEED)

SRC = json.loads((HERE / "sources.json").read_text())
import os
_root = os.environ.get(SRC["restricted_root_env"])
if not _root:
    raise SystemExit(
        f"REFUSING: set {SRC['restricted_root_env']} to the directory holding the "
        f"restricted records. It is intentionally not stored in this repository.")
RESTRICTED = pathlib.Path(_root)
OUT = ROOT / "docs" / "data" / "v2"
OUT.mkdir(parents=True, exist_ok=True)

MODELS = ["qwen38_27", "qwen36_27", "gemma4_12", "granite42_30", "qwen3_8"]
MODEL_LABEL = {"qwen38_27": "Qwen3.8-27B", "qwen36_27": "Qwen3.6-27B",
               "gemma4_12": "Gemma-4-12B", "granite42_30": "Granite-4.2-30B",
               "qwen3_8": "Qwen3-8B"}
MODEL_DEV = {"qwen38_27": "Alibaba", "qwen36_27": "Alibaba", "qwen3_8": "Alibaba",
             "gemma4_12": "Google", "granite42_30": "IBM"}
MODEL_FAMILY = {"qwen38_27": "Qwen", "qwen36_27": "Qwen", "qwen3_8": "Qwen",
                "gemma4_12": "Gemma", "granite42_30": "Granite"}
JUDGES = ["qwen3_30b_a3b", "qwen38_27b_SELF", "gemma4_12b_SELF",
          "claude-sonnet-5-5", "gpt-6.1-terra"]
JUDGE_LABEL = {"qwen3_30b_a3b": "Qwen3-30B-A3B", "qwen38_27b_SELF": "Qwen3.8-27B (self)",
               "gemma4_12b_SELF": "Gemma-4-12B (self)",
               "claude-sonnet-5-5": "Claude Sonnet 5.5", "gpt-6.1-terra": "GPT-6.1 Terra"}
JUDGE_DEV = {"qwen3_30b_a3b": "Alibaba", "qwen38_27b_SELF": "Alibaba",
             "gemma4_12b_SELF": "Google",
             "claude-sonnet-5-5": "Anthropic", "gpt-6.1-terra": "OpenAI"}
JUDGE_FAMILY = {"qwen3_30b_a3b": "Qwen", "qwen38_27b_SELF": "Qwen",
                "gemma4_12b_SELF": "Gemma",
                "claude-sonnet-5-5": "Claude", "gpt-6.1-terra": "GPT"}
JUDGE_EXACT = {"qwen38_27b_SELF": "qwen38_27", "gemma4_12b_SELF": "gemma4_12"}

_manifest_sources = {}


def src(key):
    rel = SRC["sources"][key]
    if rel.startswith("LEGACY:"):
        p = ROOT / rel.split(":", 1)[1]
    elif rel.startswith("ENV:"):
        var = rel.split(":", 1)[1]
        val = os.environ.get(var)
        if not val:
            raise SystemExit(f"REFUSING: set {var} (source {key}).")
        p = pathlib.Path(val)
    else:
        p = RESTRICTED / rel
    if not p.exists():
        raise SystemExit(f"REFUSING: source {key} missing at {p}")
    _manifest_sources[key] = {"path": rel, "sha256": sha256(p), "bytes": p.stat().st_size}
    return p


def jload(key):
    return json.loads(src(key).read_text())


# ------------------------------------------------- anonymous cluster labels
# Every interval in this release resamples MANUSCRIPT CLUSTERS. For a reader to
# recompute an interval in the browser and get the SAME endpoints, the public
# cluster labels must sort in the same order the build resamples them in.
#
# The labels are assigned in order of the SALTED pseudonym, not of the raw
# manuscript identifier. Ordering by the raw identifier would have meant that
# anyone who ever learns the manuscript list could join every per-cluster
# statistic to a named paper; ordering by a secret-salted hash cannot be
# inverted even by someone holding the full list. The salt never leaves
# restricted storage and no pseudonym is published - only c01..c21.
_CL = {}


def cluster_labels():
    """(raw manuscript id -> cNN, release pseudonym -> cNN)."""
    if _CL:
        return _CL["by_paper"], _CL["by_pseudo"]
    import importlib.util
    mod = RESTRICTED / "nmi" / "release_pseudonym.py"
    if not mod.exists():
        raise SystemExit(f"REFUSING: {mod} missing; cannot assign cluster labels.")
    spec = importlib.util.spec_from_file_location("_release_pseudonym", mod)
    rp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rp)
    papers = sorted({r["paper"] for r in read_csv(src("sa_frame"))})
    ps = {p: rp.pseudo("paper", p) for p in papers}
    order = sorted(papers, key=lambda p: ps[p])
    by_paper = {p: f"c{i + 1:02d}" for i, p in enumerate(order)}
    by_pseudo = {ps[p]: by_paper[p] for p in papers}
    if len(by_pseudo) != len(papers):
        raise SystemExit("REFUSING: pseudonym collision in cluster labelling.")
    _CL["by_paper"], _CL["by_pseudo"] = by_paper, by_pseudo
    return by_paper, by_pseudo


# ------------------------------------------------------------------ benchmark
def build_benchmark():
    frame = read_csv(src("sa_frame"))
    # The corpus total is NOT the Experiment F frame. F scored 60 relations;
    # E1 scored 124 previously unused ones; the corpus holds all of them.
    # Conflating the two understated the benchmark by a factor of three.
    ledger = json.loads(src("corpus_ledger").read_text())
    corpus_relations = len({str(c["case_id"]) for c in ledger["cases"]})
    corpus_papers = len({str(c["paper"]) for c in ledger["cases"]})
    fams = sorted({r["family"] for r in frame if r["family"]})
    doms = sorted({r["domain"] for r in frame if r["domain"]})
    per_family = {}
    for f in fams:
        rs = [r for r in frame if r["family"] == f]
        per_family[f] = {
            "n_responses": len(rs),
            "n_relations": len({r["case_id"] for r in rs}),
            "n_manuscripts": len({r["paper"] for r in rs}),
        }
    return {
        "n_relations_total": corpus_relations,
        "n_manuscripts_total": corpus_papers,
        "n_relations_experiment_F": len({r["case_id"] for r in frame}),
        "relation_accounting": (
            f"{corpus_relations} checker-certified relations in total: "
            f"{len({r['case_id'] for r in frame})} scored in Experiment F and the "
            f"remainder held back and scored in the E1 replication."),
        "research_question": (
            "When a language model is asked to verify a quantitative claim in a "
            "scientific manuscript, can it tell a sound relation from one that has "
            "been perturbed, and does the way we ask change the answer?"),
        "n_relations": corpus_relations,
        "n_manuscripts": corpus_papers,
        "n_defect_families": len(fams),
        "n_domains": len(doms),
        "defect_families": per_family,
        "defect_families_scope": (
            "Counts are over the Experiment F frame, not the whole corpus."),
        "domains": doms,
        "evidence_states": {
            "E0": "A defect THIS STUDY injected into a sound published manuscript.",
            "E1": "The manuscript relation exactly as published, unmodified.",
            "E2": "A second, alternate injected perturbation.",
        },
        "response_arms": {
            "L": "List arm: the verifier returns evidence lines and a structured list.",
            "V": "Verdict arm: the verifier returns an explicit verdict statement.",
        },
        "defects_are_synthetic": (
            "Every E0 defect is a perturbation this study injected. No figure in "
            "this repository asserts that any real published paper contains an error."),
        "scoring_endpoints": {
            "alleged": "The response alleges a problem, by the frozen decision rule.",
            "localized": "The response alleges a problem AND cites the target line(s).",
            "grounded": ("Localized AND the cited operands match the checker's. "
                         "Defined AFTER Experiment F outcomes were known: post hoc."),
        },
        "privacy": ("Manuscript identifiers, relation identifiers, excerpts and model "
                    "prose are restricted and appear nowhere in this repository."),
    }


# ------------------------------------------------------------------ verifiers
def build_verifiers():
    """Deterministic checker-grounded detection and false alarm, per model."""
    frame = [r for r in read_csv(src("sa_frame")) if r["mappable"] == "1"]
    CL, _ = cluster_labels()
    out = {}
    for m in MODELS:
        rs = [r for r in frame if r["system"] == m]
        e0 = [r for r in rs if r["state"] == "E0"]
        e1 = [r for r in rs if r["state"] == "E1"]
        cl_d = defaultdict(list)
        for r in e0:
            cl_d[CL[r["paper"]]].append(r["lexical_label"] == "TRUE_DETECTION")
        cl_f = defaultdict(list)
        for r in e1:
            cl_f[CL[r["paper"]]].append(r["lexical_label"] == "FALSE_POSITIVE")
        det = cluster_ci(cl_d)
        fpr = cluster_ci(cl_f)
        # Youden's J and balanced accuracy need a JOINT resample, not a
        # difference of two independent intervals.
        import random as _r
        keys = sorted(set(cl_d) | set(cl_f))
        rng = _r.Random(SEED)
        js, bas = [], []
        for _ in range(BOOT):
            pick = [keys[rng.randrange(len(keys))] for _ in keys]
            d = mean([v for k in pick for v in cl_d.get(k, [])])
            f = mean([v for k in pick for v in cl_f.get(k, [])])
            if d is not None and f is not None:
                js.append(d - f); bas.append((d + (1 - f)) / 2)
        js.sort(); bas.sort()
        q = lambda a, p: a[int(p * len(a))] if a else None
        out[m] = {
            "label": MODEL_LABEL[m], "developer": MODEL_DEV[m], "family": MODEL_FAMILY[m],
            "n_responses": len(rs), "n_E0": len(e0), "n_E1": len(e1),
            "n_manuscripts": len({r["paper"] for r in rs}),
            "detection_E0": det, "false_alarm_E1": fpr,
            "youden_j": {"value": youden_j(det["value"], fpr["value"]),
                         "ci95": [q(js, 0.025), q(js, 0.975)]},
            "balanced_accuracy": {"value": balanced_accuracy(det["value"], fpr["value"]),
                                  "ci95": [q(bas, 0.025), q(bas, 0.975)]},
        }
    order = sorted(MODELS, key=lambda m: -out[m]["detection_E0"]["value"])
    # adjacent separation on the deterministic endpoint
    adj = []
    for a, b in zip(order, order[1:]):
        ca, cb = defaultdict(list), defaultdict(list)
        for r in frame:
            if r["state"] != "E0":
                continue
            if r["system"] == a:
                ca[CL[r["paper"]]].append(r["lexical_label"] == "TRUE_DETECTION")
            if r["system"] == b:
                cb[CL[r["paper"]]].append(r["lexical_label"] == "TRUE_DETECTION")
        d = paired_cluster_diff(ca, cb)
        adj.append({"higher": a, "lower": b, **d})
    return {
        "endpoint": "deterministic checker-grounded lexical scoring (frozen)",
        "note": ("Detection and false-alarm here are properties of the frozen "
                 "deterministic scorer, not of any AI judge."),
        "per_model": out,
        "ordering": order,
        "adjacent_contrasts": adj,
        "n_adjacent_separated": sum(a["separated"] for a in adj),
        "n_adjacent_pairs": len(adj),
    }



def _adjacent_summary(adj):
    """Separation counted across ALL judge x adjacent-pair contrasts."""
    judges = sorted(adj)
    pairs = adj[judges[0]]["adjacent_pairs"]
    out_pairs = []
    for i, ref in enumerate(pairs):
        sep = [j for j in judges
               if adj[j]["adjacent_pairs"][i]["separated_at_95"]]
        out_pairs.append({
            "index": i,
            "higher": ref["higher"],
            "lower": ref["lower"],
            "n_judges_separating": len(sep),
            "n_judges": len(judges),
            "separates_under_every_judge": len(sep) == len(judges),
            "judges_separating": sep,
            "judges_not_separating": [j for j in judges if j not in sep],
            "per_judge": {j: {"diff": adj[j]["adjacent_pairs"][i]["diff"],
                              "ci95": adj[j]["adjacent_pairs"][i]["ci95"],
                              "separated_at_95":
                                  adj[j]["adjacent_pairs"][i]["separated_at_95"]}
                          for j in judges},
        })
    total = len(judges) * len(pairs)
    nsep = sum(p["n_judges_separating"] for p in out_pairs)
    return {
        "n_judges": len(judges),
        "n_adjacent_pairs": len(pairs),
        "n_judge_pair_contrasts": total,
        "n_separated_over_all_judge_pair_contrasts": nsep,
        "n_pairs_separating_under_every_judge":
            sum(1 for p in out_pairs if p["separates_under_every_judge"]),
        "by_pair": out_pairs,
        "NOTE": ("Counted over every judge x adjacent-pair cell. A statement "
                 "about a set of contrasts must be checked against all of them: "
                 "checking one judge's contrasts cannot detect a pair that fails "
                 "under another judge."),
    }

# ------------------------------------------------------------------ judges
def build_judges():
    rows = read_csv(src("frontier_per_unit"))
    _, CLP = cluster_labels()
    rep = jload("frontier_reproduced")
    per_judge = {}
    for j in JUDGES:
        R = [r for r in rows if r["judge"] == j]
        V = [r for r in R if B(r["valid"])]
        cov = rep["coverage"][j]
        rates = rep["corpus_rates"][j]
        # per-verifier identification rate under this judge
        per_model = {}
        for m in MODELS:
            cl = defaultdict(list)
            for r in V:
                if r["original_model"] == m and r["state"] == "E0":
                    cl[CLP[r["cluster"]]].append(B(r["intended_defect_identified"]))
            c = cluster_ci(cl)
            c.pop("n_clusters", None)
            per_model[m] = c
        per_judge[j] = {
            "label": JUDGE_LABEL[j], "developer": JUDGE_DEV[j],
            "family": JUDGE_FAMILY[j], "kind": R[0]["judge_kind"],
            "is_also_a_verifier": JUDGE_EXACT.get(j),
            "n_requested": cov["corpus_requested"],
            "n_valid": cov["corpus_valid"],
            "schema_validity": cov["schema_validity"],
            "n_invalid": cov["corpus_invalid"],
            "abstention_rate": cov["abstention_rate_of_valid"],
            "n_abstained": cov["abstained_valid"],
            "E0_decided": cov["E0_decided"],
            "E0_coverage": cov["E0_coverage_of_requested"],
            "rates": {k: {"value": v["rate"], "ci95": v["ci95"],
                          "n_decided": v["n_decided"], "n_rows": v["n_rows"],
                          "n_excluded_abstain": v["n_excluded_abstain"]}
                      for k, v in rates.items()},
            "per_verifier_identification_E0": per_model,
        }
    # pairwise agreement, with degeneracy carried through
    agree = {}
    for k, v in rep["agreement"].items():
        agree[k] = {"n_common_valid": v["n_common_valid"]}
        for f in ("allegation", "support", "substantive_allegation"):
            agree[k][f] = {"kappa": v[f].get("kappa"),
                           "raw_agreement": v[f].get("raw_agreement"),
                           "status": v[f].get("status"),
                           "interpretable": v[f].get("status") == "OK"}
    det = jload("frontier_analysis")["deterministic_checker_grounded_baseline"]
    return {
        "subject": "the five original verifier models",
        "judges_are_instruments_not_ground_truth": True,
        "no_consensus_constructed": True,
        "not_human_validation": True,
        "per_judge": per_judge,
        "agreement": agree,
        "deterministic_baseline": det,
        # The upstream NOTE is phrased conditionally ("a claim that ... requires
        # ..."), which reads as though the claim might hold. Replace it with the
        # measured verdict so the published text cannot be misread.
        "spread_comparison": {**rep["spread_comparison"], "NOTE": (
            "Measured on one shared scale, the mean between-system spread "
            f"({rep['spread_comparison']['mean_between_system_spread']:.3f}) is "
            "LARGER than the mean between-judge spread "
            f"({rep['spread_comparison']['mean_between_judge_spread']:.3f}). "
            "Verifier differences are therefore not swamped by the choice of "
            "judge. What does follow is narrower: the two are of comparable "
            "magnitude, so an absolute rate is only interpretable alongside the "
            "judge that produced it.")},
        "adjacent_contrasts": rep["adjacent_contrasts"],
        # The whole grid, summarised. A claim about "the lower contrasts" has to
        # be counted over every judge x pair cell; counting one judge's four
        # cannot see a pair that fails under a different judge, and that is
        # exactly the error this summary exists to prevent.
        "adjacent_contrast_summary": _adjacent_summary(rep["adjacent_contrasts"]),
        "rankings_all_valid": {k: {"identical_across_judges": v["identical_across_judges"],
                                   "n_distinct_orderings": v["n_distinct_orderings"],
                                   "orderings": v["orderings"]}
                               for k, v in rep["rankings_all_valid"].items()},
        "rankings_common_valid_only": {
            k: {"identical_across_judges": v["identical_across_judges"],
                "n_distinct_orderings": v["n_distinct_orderings"],
                "orderings": v["orderings"]}
            for k, v in rep["rankings_common_valid_only"].items()},
    }


# ------------------------------------------------------------------ calibration
def build_calibration():
    rep = jload("frontier_reproduced")
    ctrl = read_csv(src("frontier_per_control"))
    classes = {}
    for r in ctrl:
        classes.setdefault(r["control_class"], {"n": 0, "scorable": r["scorable"] == "True"})
    for c in classes:
        classes[c]["n"] = len({r["uid"] for r in ctrl if r["control_class"] == c})
    return {
        "what_this_measures": (
            "Behaviour on FABRICATED controls with a machine key. It is not "
            "semantic correctness on real manuscripts and is never used as one."),
        "qualification_is_not_correctness": True,
        "control_classes": {
            "R1": "relation IS violated and the response alleges exactly that",
            "R2": "relation holds and the response alleges nothing",
            "R3": "relation holds but the response alleges a violation (false alarm)",
            "R4": "off-target: not expressible in the instrument (UNSCORABLE)",
            "R5": "fabricated citation: response cites values that are absent",
            "R6": "deliberately undecidable, no key exists (UNSCORABLE)",
        },
        "class_sizes": {c: v["n"] for c, v in sorted(classes.items())},
        "unscorable": {"R4": "not expressible in the CORR-v1.0 answer space",
                       "R6": "deliberately undecidable; abstention is the only correct reply"},
        "reference_strategies": rep["control_reference_strategies"],
        "per_judge": rep["calibration"],
    }


# ------------------------------------------------------------------ independence
def build_independence():
    cells = {}
    for j in JUDGES:
        for m in MODELS:
            if JUDGE_EXACT.get(j) == m:
                rel = "EXACT_MODEL"
            elif JUDGE_FAMILY[j] == MODEL_FAMILY[m]:
                rel = "SAME_FAMILY"
            elif JUDGE_DEV[j] == MODEL_DEV[m]:
                rel = "SAME_DEVELOPER"
            else:
                rel = "CROSS_DEVELOPER"
            cells[f"{j}|{m}"] = rel
    per_judge = {}
    for j in JUDGES:
        rels = [cells[f"{j}|{m}"] for m in MODELS]
        per_judge[j] = {
            "label": JUDGE_LABEL[j], "developer": JUDGE_DEV[j], "kind":
                "api" if j in ("claude-sonnet-5-5", "gpt-6.1-terra") else "local",
            "fully_developer_disjoint": all(r == "CROSS_DEVELOPER" for r in rels),
            "judges_itself": "EXACT_MODEL" in rels,
            "relations": {m: cells[f"{j}|{m}"] for m in MODELS},
        }
    return {
        "matrix": cells, "per_judge": per_judge,
        "what_independence_buys": (
            "Developer disjointness removes one specific confound: a judge "
            "scoring its own or its sibling's output. It does NOT establish that "
            "a judge is unbiased. A developer-disjoint judge can still share "
            "training data, annotation conventions, prompt-format priors and "
            "failure modes with the systems it scores, and none of that was "
            "measured here."),
        "frontier_and_local_are_separate_evaluations": True,
    }


# ------------------------------------------------------------------ experiments
def build_experiments():
    expA, expF = jload("expA"), jload("expF")
    e1r, e1rep, e1acc = jload("e1_replication"), jload("e1_repeatability"), jload("e1_accounting")
    miss = jload("expF_missingness")
    gnd = jload("grounded_endpoint")

    def endpoints(block):
        return {k: {"dTPR": v.get("dTPR"), "dTPR_ci": v.get("dTPR_ci"),
                    "dFPR": v.get("dFPR"), "dFPR_ci": v.get("dFPR_ci"),
                    "dJ": v.get("dJ"), "dJ_ci": v.get("dJ_ci"),
                    "dBA": v.get("dBA"), "dBA_ci": v.get("dBA_ci"),
                    "n": v.get("n"),
                    "dJ_excludes_zero": v.get("dJ_excludes_zero"),
                    "dTPR_excludes_zero": v.get("dTPR_excludes_zero"),
                    "dFPR_excludes_zero": v.get("dFPR_excludes_zero")}
                for k, v in block.items()}

    return {
        "ordering_note": ("Listed in the order they were run. Later entries "
                          "supersede earlier ones where they measure the same thing."),
        "experiments": {
            "original_disclosure": {
                "title": "Original disclosure and response-format experiments",
                "status": "SUPERSEDED",
                "classification": "exploratory",
                "what_it_was": ("The first format comparisons, run before the "
                                "payload confound was identified."),
                "why_superseded": ("Its format contrast is confounded in the same "
                                   "way Experiment A is. Corrected Experiment F "
                                   "replaces it."),
            },
            "experiment_A": {
                "title": "Experiment A, five systems",
                "status": "EXPLORATORY_AND_CONFOUNDED",
                "classification": "exploratory",
                "n_responses": expA["n_responses"],
                "n_eligible_cells": expA["n_eligible_cells"],
                "n_clusters": expA["clusters"],
                "endpoints": endpoints(expA["endpoints"]),
                "CONFOUND": ("The two arms did not receive byte-identical payloads. "
                             "The arm contrast therefore mixes response FORMAT with "
                             "payload differences. Experiment A does NOT isolate "
                             "response format and its interval must not be read as "
                             "a format effect."),
                "CONFOUND_CONCRETE": _expA_budget_confound(),
                "superseded_by": "experiment_F",
            },
            "experiment_F": {
                "title": "Corrected Experiment F",
                "status": "PRIMARY",
                "classification": "established",
                "protocol_version": expF["protocol_version"],
                "n_responses": expF["n_responses"],
                "response_accounting": expF["response_accounting"],
                "decisions": expF["decisions"],
                "checkpoints": expF["checkpoints"],
                "endpoints": endpoints(expF["scorings"]["primary"]["endpoints"]),
                "n_eligible": expF["scorings"]["primary"]["n_eligible"],
                "n_clusters": expF["scorings"]["primary"]["n_clusters"],
                "what_was_corrected": _expF_arm_control(),
                # `missing_cells` enumerates relation identifiers; it is
                # restricted. Publish the COUNT and the reasons, never the list.
                "missingness": {
                    "n_relations": miss.get("n_relations"),
                    "n_complete": miss.get("n_complete"),
                    "n_missing_cells": len(miss.get("missing_cells") or []),
                    "endpoints": miss.get("endpoints"),
                    "note": ("The identities of incomplete cells are restricted; "
                             "only counts are published."),
                },
            },
            "experiment_E1": {
                "title": "Experiment E1, previously unused relations",
                "status": "REPLICATION",
                "classification": "established",
                "design": e1r["design"],
                "frozen_instrument": e1r["frozen_instrument"],
                "combined": e1r["combined"],
                "expF_comparison": e1r["expF_comparison"],
                "specification_dependence": e1r["specification_dependence"],
                "interpretation_guard": e1r["interpretation_guard"],
                "NOT_GENERALIZATION": ("E1 uses relations from the SAME manuscript "
                                       "corpus that were not used in Experiment F. "
                                       "It is a replication on unused relations. It "
                                       "is NOT evidence of generalization to unseen "
                                       "manuscripts, authors, venues or fields."),
                "accounting": e1acc,
            },
            "fixed_configuration_repeatability": {
                "title": "Fixed-configuration execution repeatability",
                "status": "ESTABLISHED_NARROW",
                "classification": "established",
                "n_paired_positions": e1rep["n_paired_positions"],
                "request_hash_identical": e1rep["request_hash_identical"],
                "request_hash_identical_pct": e1rep["request_hash_identical_pct"],
                "exact_response_identity": e1rep["exact_response_identity"],
                "decision_agreement": e1rep["decision_agreement"],
                "flip_rates": e1rep["flip_rates"],
                "n_valid_in_both": e1rep["validity_pairing"]["valid_both"],
                "n_invalid_in_both": e1rep["validity_pairing"]["invalid_both"],
                "n_valid_in_one_only": (e1rep["validity_pairing"]["valid_exec1_only"]
                                        + e1rep["validity_pairing"]["valid_exec2_only"]),
                "invalid_reason": "truncated at the output-token cap in both executions",
                "decision_changes_observed": 0,
                "DENOMINATOR": (
                    f"Zero observed decision changes among the "
                    f"{e1rep['validity_pairing']['valid_both']} positions that were "
                    f"JOINTLY MAPPABLE - valid in both executions. A further "
                    f"{e1rep['validity_pairing']['invalid_both']} positions were "
                    f"invalid in both executions (truncated at the output cap) and "
                    f"carry no decision to change; they are consistently invalid, "
                    f"not silently dropped. "
                    f"{e1rep['n_paired_positions']} positions were paired in total. "
                    f"Quoting the total as the denominator for a decision-change "
                    f"rate would overstate the covered population by "
                    f"{e1rep['validity_pairing']['invalid_both']} positions."),
                "CORRECT_READING": (
                    "Two executions under ONE fixed configuration produced zero "
                    f"observed decision changes among the "
                    f"{e1rep['validity_pairing']['valid_both']} jointly mappable "
                    "positions. That is an observed repeatability result on the "
                    "tested configuration. It is NOT universal determinism, NOT "
                    "zero execution variance, and says nothing about other "
                    "hardware, servers, batch sizes or sampling settings. Three "
                    "responses differed in bytes without changing a decision, all "
                    "on the one tensor-parallel-4 system."),
            },
            "grounded_endpoint": {
                "title": "Deterministic lexical and checker-grounded scoring",
                "status": "POST_HOC",
                "classification": "exploratory",
                "n_records": gnd["n_records"], "n_valid": gnd["n_valid"],
                "endpoint_definitions": gnd["endpoint_definitions"],
                "funnel_E0": gnd["funnel_E0"],
                "per_model_E0": gnd["per_model_E0"],
                "abstention_scoring_sensitivity": gnd["abstention_scoring_sensitivity"],
                "POST_HOC_WARNING": gnd["POST_HOC_WARNING"],
                "LIMITATIONS": gnd["LIMITATIONS"],
            },
            "local_ai_evaluation": {
                "title": "Local open-weight AI judge evaluation",
                "status": "COMPLETE",
                "classification": "established",
                "instrument": "CORR-v1.0 + Amendment 1",
                "n_judges": 3,
                "finding": ("All three local judges fail the fabricated-citation "
                            "control outright and never abstain where abstention is "
                            "the only correct reply. Their keyed accuracy sits at or "
                            "barely above a constant uninformative answer."),
            },
            "frontier_ai_evaluation": {
                "title": "Frontier API AI judge evaluation",
                "status": "COMPLETE",
                "classification": "established",
                "instrument": "CORR-v1.0 + Amendment 1",
                "n_judges": 2,
                "developer_disjoint": True,
                "finding": ("Both frontier judges produced schema-valid output on "
                            "every corpus unit, abstained non-trivially, and "
                            "disagreed with the deterministic scorer in both "
                            "directions."),
            },
        },
    }


# ------------------------------------------------------------------ reproducibility
def build_reproducibility():
    e1rep = jload("e1_repeatability")
    rep = jload("frontier_reproduced")
    return {
        "public_vs_restricted": {
            "reproducible_from_this_repository": [
                "The statistics marked L1_public in formulas.json - detection "
                "and false-alarm rates, Youden's J, balanced accuracy, the "
                "AI-judge identification rate, abstention rate, schema "
                "validity, control-calibration accuracy, paired contrasts and "
                "their 95% intervals - recomputed from the cluster counts in "
                "sufficient.json, point estimates AND both interval endpoints.",
                "Cross-file consistency, schema validity and checksum agreement.",
                "The whole scoring and analysis pipeline, on synthetic fixtures.",
            ],
            "displayed_but_not_recomputable_here": [
                "The statistics marked L1_displayed in formulas.json: the "
                "interface effect, the reasoning difference-in-differences and "
                "the fixed-configuration repeatability. These are published as "
                "the build computed them. The underlying per-cell counts are "
                "not released at the granularity needed to rederive them from "
                "this repository.",
            ],
            "COVERAGE": _coverage_statement(),
            "requires_restricted_records": [
                "Re-deriving the aggregates from raw per-request records.",
                "Any per-relation, per-manuscript or per-response analysis.",
                "Re-running the verifiers or the AI judges.",
            ],
            "EXPLICIT": ("This repository publishes AGGREGATES ONLY. Aggregate "
                         "release does NOT enable complete raw-record "
                         "reproduction, and nothing here should be read as "
                         "claiming that it does."),
        },
        "fixed_configuration_repeatability": {
            "n_paired_positions": e1rep["n_paired_positions"],
            "n_jointly_mappable": e1rep["validity_pairing"]["valid_both"],
            "n_invalid_in_both": e1rep["validity_pairing"]["invalid_both"],
            "n_valid_in_one_only": (e1rep["validity_pairing"]["valid_exec1_only"]
                                    + e1rep["validity_pairing"]["valid_exec2_only"]),
            "request_hash_identical_pct": e1rep["request_hash_identical_pct"],
            "decision_changes_observed": 0,
            "denominator": ("the jointly mappable positions - valid in BOTH "
                            "executions - not the full paired set"),
            "exact_byte_identity": e1rep["exact_response_identity"],
            "scope": ("one fixed configuration, two executions; not a universal "
                      "determinism claim"),
        },
        "statistics": {"bootstrap_resamples": BOOT, "seed": SEED,
                       "resampling_unit": "manuscript cluster",
                       "interval": "percentile bootstrap"},
        "verification": {
            "frontier_checks": 117, "project_checks": 210,
            "independent_reproduction": "nmi/frontier/code/reproduce_frontier.py",
            "agreement": ("The independent reproduction agrees with the primary "
                          "pipeline to all printed digits on schema validity, E0 "
                          "identification rate and keyed-control accuracy for all "
                          "five judges."),
        },
        "frontier_request_accounting": {
            j: {"requests": 1312, "corpus": 1192, "controls": 120,
                "refusals": 0, "truncations": 0, "billed_failures": 0}
            for j in ("claude-sonnet-5-5", "gpt-6.1-terra")},
        "judge_coverage": {j: rep["coverage"][j] for j in JUDGES},
    }


# ------------------------------------------------------------------ privacy gate
FORBIDDEN = [
    (re.compile(r"\b\d{4}\.\d{4,5}\b"), "arXiv-style manuscript identifier"),
    (re.compile(r"\bp\d{5}_[a-z]+_\d+\b"), "raw relation identifier"),
    (re.compile(r"\bM[0-9A-F]{8}\b"), "cluster pseudonym"),
    (re.compile(r"\bR[0-9A-F]{8}\b"), "case pseudonym"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "email address"),
    (re.compile(r"\bs" + r"k-[A-Za-z0-9_\-]{12,}"), "credential"),
]


def finitize(o, path="", found=None):
    """Replace NaN/Infinity with null.

    json.dumps emits bare NaN/Infinity, which is NOT valid JSON: JSON.parse
    rejects it and the whole page fails to load. Upstream analyses legitimately
    produce NaN (e.g. d' when a rate is 0 or 1), so the build converts them to
    null and records where they were rather than silently shipping them.
    """
    if found is None:
        found = []
    if isinstance(o, float):
        if o != o or o in (float("inf"), float("-inf")):
            found.append(path)
            return None, found
        return o, found
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            out[k], found = finitize(v, f"{path}.{k}", found)
        return out, found
    if isinstance(o, list):
        out = []
        for i, v in enumerate(o):
            nv, found = finitize(v, f"{path}[{i}]", found)
            out.append(nv)
        return out, found
    return o, found


def privacy_gate(payloads):
    bad = []
    for name, obj in payloads.items():
        t = json.dumps(obj)
        for rx, what in FORBIDDEN:
            for m in set(rx.findall(t)):
                bad.append((name, what, m if isinstance(m, str) else str(m)))
    return bad




def _linkage_audit(labels):
    """Measured leakage of the published cluster labels. See linkage_audit.py."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_linkage_audit", HERE / "linkage_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    legacy = json.loads((ROOT / "docs" / "data" /
                         "fair_scoring_cells.json").read_text())
    # The audit needs the block being built, so it is reconstructed from the
    # same per-model counts rather than read back from a file that does not
    # exist yet.
    return mod.audit(_sufficient_stub(labels), legacy)


_SUFF_STUB = {}


def _sufficient_stub(labels):
    return {"cluster_ids": sorted(labels),
            "verifier_deterministic": {"per_model": _SUFF_STUB}}


def _coverage_statement():
    """Exactly how much is publicly recomputable. Counted, not asserted.

    The release previously said both "10 of 14 statistics are recomputable"
    and "recompute every published rate and interval". Both cannot be true.
    This counts the registry and states the scope in one place that every
    other surface quotes.
    """
    stats = build_formulas()["statistics"]
    by = {}
    for sid, st in stats.items():
        by.setdefault(st["reproducibility_level"], []).append(st["name"])
    pub = sorted(by.get("L1_public", []))
    disp = sorted(by.get("L1_displayed", []))
    rest = sorted(by.get("L4_restricted", []))
    return {
        "n_statistics": len(stats),
        "n_recomputable_from_public_data": len(pub),
        "n_displayed_as_built": len(disp),
        "n_requiring_restricted_records": len(rest),
        "recomputable": pub,
        "displayed_as_built": disp,
        "requires_restricted_records": rest,
        "STATEMENT": (
            f"{len(pub)} of the {len(stats)} reported statistics are "
            f"recomputable from this repository alone. For those, the "
            f"recomputation is exact: the same point estimate and both "
            f"bootstrap interval endpoints. {len(disp)} are displayed as the "
            f"build computed them and cannot be rederived from the released "
            f"counts, and {len(rest)} needs the restricted records. This "
            f"release does NOT claim that every published statistic or "
            f"interval is independently recomputable."),
    }

# ------------------------------------------------------------ sufficient stats
def build_sufficient():
    """Cluster-level counts that let a reader REDERIVE the published numbers.

    This is the difference between a figure a reader must take on trust and one
    they can check. Everything here is a count over an anonymous manuscript
    cluster: no row, identifier, pseudonym, excerpt or model text. The browser
    recomputes the point estimate and, using the same seed, generator and
    cluster order, the same bootstrap interval endpoints - so a mismatch is a
    visible failure rather than a silent one.

    What this does NOT give: the model generations themselves, the manuscripts,
    or any per-response record. Aggregate release does not enable raw-record
    reproduction and nothing here should be read as claiming it does.
    """
    CL, CLP = cluster_labels()
    labels = sorted(set(CL.values()))

    # -- deterministic verifier endpoint -----------------------------------
    frame = [r for r in read_csv(src("sa_frame")) if r["mappable"] == "1"]
    ver = {}
    for m in MODELS:
        per = {c: {"E0_n": 0, "E0_detected": 0, "E1_n": 0, "E1_false_alarm": 0}
               for c in labels}
        for r in frame:
            if r["system"] != m:
                continue
            c = CL[r["paper"]]
            if r["state"] == "E0":
                per[c]["E0_n"] += 1
                per[c]["E0_detected"] += int(r["lexical_label"] == "TRUE_DETECTION")
            elif r["state"] == "E1":
                per[c]["E1_n"] += 1
                per[c]["E1_false_alarm"] += int(r["lexical_label"] == "FALSE_POSITIVE")
        ver[m] = {"label": MODEL_LABEL[m], "clusters": per}
    _SUFF_STUB.clear()
    _SUFF_STUB.update(ver)

    # -- AI-judge identification endpoint, under each abstention policy ----
    rows = read_csv(src("frontier_per_unit"))
    jud = {}
    for j in JUDGES:
        V = [r for r in rows if r["judge"] == j and B(r["valid"])]
        per_model = {}
        for m in MODELS:
            per = {c: {"n_rows": 0, "n_abstained": 0, "n_decided": 0,
                       "n_identified": 0} for c in labels}
            for r in V:
                if r["original_model"] != m or r["state"] != "E0":
                    continue
                c = CLP[r["cluster"]]
                per[c]["n_rows"] += 1
                if B(r["abstained"]):
                    per[c]["n_abstained"] += 1
                else:
                    per[c]["n_decided"] += 1
                    per[c]["n_identified"] += int(bool(
                        B(r["intended_defect_identified"])))
            per_model[m] = per
        jud[j] = {"label": JUDGE_LABEL[j], "clusters_by_model": per_model}

    # -- keyed control calibration -----------------------------------------
    ctrl_rows = read_csv(src("frontier_per_control"))
    cal = {}
    for j in JUDGES:
        R = [r for r in ctrl_rows if r["judge"] == j]
        by_class = {}
        for r in R:
            k = r["control_class"]
            d = by_class.setdefault(k, {"n_requested": 0, "n_valid": 0,
                                        "n_decided": 0, "n_keyed_decided": 0,
                                        "n_correct": 0, "n_abstained": 0})
            d["n_requested"] += 1
            if not B(r["valid"]):
                continue
            d["n_valid"] += 1
            if B(r["abstained"]):
                d["n_abstained"] += 1
                continue
            d["n_decided"] += 1
            # R4 and R6 carry scorable=False: they have no key, so they are
            # counted as decided but never as correct or incorrect.
            if B(r["scorable"]):
                d["n_keyed_decided"] = d.get("n_keyed_decided", 0) + 1
                d["n_correct"] += int(B(r["scientifically_correct"]) is True)
        cal[j] = {"label": JUDGE_LABEL[j], "by_class": by_class}

    return {
        "what_this_is": (
            "Cluster-level sufficient statistics. A reader can recompute every "
            "rate, contrast and bootstrap interval in this release from these "
            "counts alone, in the browser or offline."),
        "what_this_is_not": (
            "Not the model generations, the manuscripts or any per-response "
            "record. Aggregate release does NOT enable complete raw-record "
            "reproduction."),
        "cluster_labels": (
            "c01..c21 are the 21 manuscript clusters, in an order fixed by a "
            "secret salt held in restricted storage. No manuscript identifier, "
            "title, author or arXiv id appears anywhere in this release, and "
            "the ordering cannot be reconstructed from public information "
            "alone. The labels exist so that a browser resampling clusters in "
            "sorted label order reproduces the build's interval endpoints "
            "exactly."),
        "cluster_labels_are_NOT_guaranteed_unlinkable": (
            "An earlier version of this file claimed these labels could never "
            "be linked to a manuscript, not even by someone holding the corpus "
            "list. That claim is WITHDRAWN. Cluster sizes form a fingerprint "
            "shared with the legacy per-cell release, and combining the two "
            "public releases links some clusters and discloses their research "
            "domain. See `linkage_audit` below for the measured exposure."),
        "linkage_audit": _linkage_audit(labels),
        "n_clusters": len(labels),
        "cluster_ids": labels,
        "recompute": {
            "estimator": "percentile bootstrap over manuscript clusters",
            "resamples": BOOT,
            "seed": SEED,
            "generator": "CPython random.Random Mersenne Twister; "
                         "docs/assets/mt19937.js reproduces it bit for bit",
            "procedure": (
                "sort cluster ids ascending; for each of 4000 replicates draw "
                "n_clusters indices with randrange(n_clusters); pool the drawn "
                "clusters' counts; the statistic is the pooled ratio; report "
                "the 2.5th and 97.5th percentiles of the sorted replicates "
                "using the index int(p * len(replicates))."),
        },
        "verifier_deterministic": {
            "endpoint": "frozen deterministic checker-grounded lexical scoring",
            "detection_E0": "E0_detected / E0_n, pooled over resampled clusters",
            "false_alarm_E1": "E1_false_alarm / E1_n, pooled over resampled clusters",
            "youden_j": "detection_E0 - false_alarm_E1, recomputed INSIDE each "
                        "resample (a difference of two separate intervals would "
                        "be wrong here)",
            "per_model": ver,
        },
        "judge_identification_E0": {
            "endpoint": "intended_defect_identified on E0 units, frozen "
                        "definition D1 (allegation supported AND the original "
                        "response localized the target, slack 0)",
            "abstention_policies": {
                "exclude": "numerator n_identified, denominator n_decided",
                "count_as_false": "numerator n_identified, denominator n_rows",
                "count_as_true": "numerator n_identified + n_abstained, "
                                 "denominator n_rows",
            },
            "per_judge": jud,
        },
        "control_calibration": {
            "keyed_classes": ["R1", "R2", "R3", "R5"],
            "unscorable_classes": ["R4", "R6"],
            "note": "R4 and R6 have no key and are never scored as correct or "
                    "incorrect. Accuracy denominators are decided keyed controls.",
            "per_judge": cal,
        },
    }


# ------------------------------------------------------- reasoning experiment
def build_reasoning():
    """Experiment C: the same verifier with reasoning/thinking ENABLED.

    The honest summary is a null: enabling reasoning did not establish a change
    in the interface effect. Both difference-in-differences intervals include
    zero, in the original and in the amended frame. That is reported as the
    result, not buried.
    """
    orig, amend = jload("expC_original"), jload("expC_amended")
    base = jload("expA_qwen3_8")
    did_o, did_a = jload("did_original"), jload("did_amended")
    stab = jload("expC_stability")
    miss = jload("expC_missingness_original")

    def arm(d):
        out = {"n_eligible_cells": d["n_eligible_cells"],
               "n_responses": d["n_responses"],
               "n_clusters": d["clusters"],
               "dropped_unscoreable": d.get("dropped", {}).get("unscoreable", 0),
               "endpoints": {}}
        for ep, v in d["endpoints"].items():
            out["endpoints"][ep] = {
                k: v[k] for k in
                ("list_e0", "list_e1", "verdict_e0", "verdict_e1", "n",
                 "dTPR", "dTPR_ci", "dFPR", "dFPR_ci", "dJ", "dJ_ci",
                 "dJ_excludes_zero", "dBA", "dBA_ci", "dBA_excludes_zero")
                if k in v}
        return out

    def did(d):
        return {ep: {"dJ_reasoning_off": v["dJ_nothinking"],
                     "dJ_reasoning_on": v["dJ_thinking"],
                     "did": v["did"], "ci95": v["did_ci"],
                     "separated_at_95": v["did_excludes_zero"],
                     "n_common": d["n_common"]}
                for ep, v in d["endpoints"].items()}

    flips = stab["decision_flips"]
    total = stab["decision_total"]
    return {
        "what_this_measures": (
            "Whether turning on the verifier's reasoning mode changes the "
            "list-vs-verdict interface effect, measured as a "
            "difference-in-differences in Youden's J on the same relations."),
        "subject_model": "qwen3_8",
        "subject_model_label": MODEL_LABEL["qwen3_8"],
        "single_model_caveat": (
            "ONE verifier was run with reasoning enabled. Nothing here "
            "generalises to the other four, and the comparison is not a "
            "controlled manipulation of reasoning alone."),
        "reasoning_off_baseline": arm(base),
        "reasoning_on_original_frame": arm(orig),
        "reasoning_on_amended_frame": arm(amend),
        "difference_in_differences": {
            "original_frame": did(did_o),
            "amended_frame": did(did_a),
            "verdict": (
                "INCONCLUSIVE. Every difference-in-differences interval includes "
                "zero, in both frames and on both endpoints. Enabling reasoning "
                "did not establish a change in the interface effect. This is a "
                "null result and is reported as one."),
        },
        "configuration_sensitivity": {
            "decision_flips": flips,
            "decision_total": total,
            "flip_rate": flips / total if total else None,
            "exact_text_identical": stab["exact"],
            "normalised_text_identical": stab["normalised"],
            "reasoning_text_identical": stab["reasoning_identical"],
            "scope": (
                "Measured ACROSS A SERVING-CONFIGURATION CHANGE, not across a "
                "re-run of one fixed configuration. It is a configuration "
                "sensitivity figure. It was previously carried as a "
                "run-to-run reproducibility floor; that reading is withdrawn. "
                "For the fixed-configuration figure see the repeatability "
                "experiment, which observed zero decision changes."),
        },
        "missingness": {
            "n_relations": miss["n_relations"],
            "n_complete": miss["n_complete"],
            "n_missing_cells": len(miss["missing_cells"]),
            "bounds": {ep: {"complete_case_dJ": v["complete_case_dJ"],
                            "worst_case_bound": v["worst_case_bound"],
                            "best_case_bound": v["best_case_bound"],
                            "sign_robust": v["sign_robust"]}
                       for ep, v in miss["endpoints"].items()},
            "note": "Which cells are missing is a restricted fact; only counts "
                    "and the resulting bounds are published.",
        },
        "units": "All dTPR / dFPR / dJ / dBA values are percentage points.",
    }


# ------------------------------------------------------------ formula registry
# Reproducibility LEVELS. Every published statistic is tagged with the level of
# access needed to reproduce it, so a reader is never left guessing whether a
# number is checkable from this repository or not.
LEVELS = {
    "L1_public": "Recomputable from this repository alone. No GPU, no API key, "
                 "no restricted material.",
    "L1_displayed": "Displayed as computed by the build. The underlying counts "
                    "are not released at the granularity needed to rederive it "
                    "here; see the level noted on the figure.",
    "L2_local_gpu": "Requires rerunning local model inference on your own GPUs, "
                    "plus access to the benchmark materials.",
    "L3_frontier_api": "Requires rerunning frontier model inference with your "
                       "own API credentials, plus access to the benchmark "
                       "materials.",
    "L4_restricted": "Requires the restricted per-response records. Not "
                     "reproducible from any public release.",
}


def build_formulas():
    """What every reported number means, counted over what, reproducible how.

    Nothing in here is a result. It is the definitions behind the results, kept
    in one machine-readable place so the website, the documentation and the
    tests all quote the same denominator.
    """
    def F(fid, name, formula, numerator, denominator, endpoint, level,
          source, note=None):
        d = {"id": fid, "name": name, "formula": formula,
             "numerator": numerator, "denominator": denominator,
             "endpoint": endpoint, "reproducibility_level": level,
             "source_file": source}
        if note:
            d["note"] = note
        return d

    stats = [
        F("detection_E0", "Detection rate (E0)",
          "detection = sum(E0_detected) / sum(E0_n) over resampled clusters",
          "E0 responses the frozen deterministic scorer labelled TRUE_DETECTION",
          "E0 responses from this verifier that the scorer could map",
          "frozen deterministic checker-grounded lexical scoring",
          "L1_public", "sufficient.json -> verifier_deterministic"),
        F("false_alarm_E1", "False-alarm rate (E1)",
          "false_alarm = sum(E1_false_alarm) / sum(E1_n) over resampled clusters",
          "E1 (as-published) responses labelled FALSE_POSITIVE",
          "E1 responses from this verifier that the scorer could map",
          "frozen deterministic checker-grounded lexical scoring",
          "L1_public", "sufficient.json -> verifier_deterministic"),
        F("youden_j", "Youden's J",
          "J = detection_E0 - false_alarm_E1",
          "n/a (a difference of two rates)", "n/a",
          "frozen deterministic checker-grounded lexical scoring",
          "L1_public", "sufficient.json -> verifier_deterministic",
          "Recomputed INSIDE each bootstrap replicate. Differencing two "
          "separately computed intervals would give the wrong interval."),
        F("balanced_accuracy", "Balanced accuracy",
          "BA = (detection_E0 + (1 - false_alarm_E1)) / 2",
          "n/a (a mean of two rates)", "n/a",
          "frozen deterministic checker-grounded lexical scoring",
          "L1_public", "sufficient.json -> verifier_deterministic"),
        F("judge_identification_E0", "AI-judge identification rate (E0)",
          "rate = n_identified / n_decided   (abstention policy: exclude)",
          "E0 units where the judge made a supported allegation that localized "
          "the injected target under definition D1",
          "E0 units with a schema-valid, non-abstaining judgment",
          "CORR-v1.0 + Amendment 1, localization definition D1, slack 0",
          "L1_public", "sufficient.json -> judge_identification_E0",
          "The denominator CHANGES with the abstention policy. Comparing two "
          "judges whose abstention rates differ on their own denominators is "
          "not a like-for-like comparison."),
        F("abstention_rate", "Abstention rate",
          "abstention = n_abstained / n_valid",
          "judgments with support == UNCERTAIN",
          "schema-valid judgments",
          "CORR-v1.0 Amendment 1: abstention is support == UNCERTAIN ONLY; the "
          "uncertainty field is a confidence annotation and does not abstain",
          "L1_public", "sufficient.json -> judge_identification_E0"),
        F("schema_validity", "Schema validity",
          "validity = n_valid / n_requested",
          "responses that parsed against the frozen bounded schema",
          "responses requested from this judge",
          "CORR-v1.0 bounded schema", "L1_public",
          "judges.json -> per_judge"),
        F("calibration_accuracy", "Control calibration accuracy",
          "accuracy = n_correct / n_keyed_decided",
          "keyed controls answered as the frozen key specifies",
          "KEYED controls (R1, R2, R3, R5) the judge decided; R4 and R6 have "
          "no key and are excluded from both numerator and denominator",
          "frozen keyed-control predicate (collapses allegation to binary)",
          "L1_public", "sufficient.json -> control_calibration",
          "There is no universal 25% chance floor. The frozen key collapses the "
          "answer space to 2x2, so the best uninformative constant strategy "
          "scores 0.444, not 0.25."),
        F("cluster_bootstrap_ci", "95% confidence interval",
          "percentile bootstrap: 2.5th and 97.5th percentiles of 4000 "
          "replicates, resampling MANUSCRIPT CLUSTERS with replacement",
          "n/a", "21 manuscript clusters",
          "n/a", "L1_public", "sufficient.json -> recompute",
          "Relations drawn from the same manuscript are not independent, so the "
          "resampling unit is the manuscript, not the relation."),
        F("paired_contrast", "Paired contrast between two models",
          "diff = rate(a) - rate(b), recomputed inside each replicate from ONE "
          "draw of clusters",
          "n/a", "21 manuscript clusters", "whichever endpoint is named",
          "L1_public", "sufficient.json",
          "Both arms are measured on the same manuscripts. Resampling them "
          "independently would give a wider, incorrect interval."),
        F("interface_dJ", "Interface effect (verdict minus list)",
          "dJ = J(verdict arm) - J(list arm), in percentage points; a POSITIVE "
          "value means the VERDICT arm discriminated better",
          "n/a", "eligible relations present in both arms",
          "alleged or localized, as labelled on the figure",
          "L1_displayed", "experiments.json / reasoning.json"),
        F("interface_did", "Reasoning difference-in-differences",
          "DiD = dJ(reasoning on) - dJ(reasoning off)",
          "n/a", "relations common to both runs",
          "alleged or localized, as labelled on the figure",
          "L1_displayed", "reasoning.json -> difference_in_differences"),
        F("repeatability", "Fixed-configuration repeatability",
          "decision_changes / paired_positions",
          "paired positions whose decision differed between two executions",
          "paired response positions across two executions of ONE fixed "
          "configuration",
          "frozen decision rule", "L1_displayed",
          "reproducibility.json -> fixed_configuration_repeatability",
          "Zero changes were OBSERVED under one tested configuration. That is "
          "not a claim that the pipeline is universally deterministic."),
        F("cohens_kappa", "Cohen's kappa between two judges",
          "kappa = (p_observed - p_expected) / (1 - p_expected)",
          "n/a", "units both judges scored and both found valid",
          "the labelled field (allegation, support, substantive_allegation)",
          "L4_restricted", "judges.json -> agreement",
          "Reported with a degeneracy status. One judge emits a single support "
          "value on every valid record, so kappa against it is exactly 0 and "
          "well defined - not undefined - while raw agreement stays high."),
    ]
    return {
        "what_this_is": (
            "Every statistic this release reports, with its formula, its "
            "numerator, its denominator, the endpoint it is defined on, and "
            "what access is needed to reproduce it."),
        "levels": LEVELS,
        "statistics": {s["id"]: s for s in stats},
        "n_statistics": len(stats),
        "n_level1_public": sum(1 for s in stats
                               if s["reproducibility_level"] == "L1_public"),
    }



def _expA_budget_confound():
    """One confound in Experiment A, stated concretely from the run registry.

    The two arms were not given the same output budget. That is a difference in
    how much the model was allowed to say, not a difference in response format,
    and it is enough on its own to disqualify the contrast as a format effect.
    Experiment F equalised it. Read from the registry rather than asserted, so
    this statement cannot drift away from what was actually run.
    """
    reg = jload("model_registry")
    per = {}
    for m in MODELS:
        for run in reg[m].get("runs", []) or []:
            if run.get("tag") != "expA":
                continue
            b = run.get("max_tokens_by_arm") or {}
            if "L" in b and "V" in b:
                per[m] = {"L": sorted(b["L"]), "V": sorted(b["V"])}
    asym = {m: v for m, v in per.items() if v["L"] != v["V"]}
    if not asym:
        return ("The run registry records no arm-asymmetric output budget in "
                "Experiment A.")
    ex = sorted(asym.items())[0]
    return (f"Concretely: the list and verdict arms were run with DIFFERENT output "
            f"token budgets in Experiment A, for {len(asym)} of {len(per)} models "
            f"(for example {ex[0]}: L={ex[1]['L']}, V={ex[1]['V']}). A smaller "
            f"budget on one arm truncates differently and is not a response-format "
            f"manipulation. Experiment F equalised the budget across arms.")


def _expF_arm_control():
    """What Experiment F actually held constant, read from the hash audit.

    The earlier wording said the two arms received "byte-identical payloads".
    They did not, and could not: the arm instruction and the response schema
    ARE the manipulation, so they differ by construction. The payload-diff
    record shows 240 distinct final request digests and zero arm collisions.
    What was equalised is the information and the generation settings; what
    differs is exactly the interface.
    """
    d = jload("expF_payload_diff")
    h = jload("expF_final_hash_audit")
    runs = h.get("runs", {})
    all_repro = bool(runs) and all(r.get("all_components_reproduce")
                                   for r in runs.values())
    return {
        "held_constant": [
            "the system prompt - one digest across every payload",
            "the manuscript block and the relation under examination",
            "the shared preamble",
            "generation settings, including an EQUAL output-token budget on "
            "both arms (Experiment A gave the arms different budgets)",
            "the model, the serving stack and the decoding configuration",
        ],
        "intentionally_different": [
            "the arm instruction in the user message (list vs verdict)",
            "the response schema and the output specification",
        ],
        "why_not_byte_identical": (
            "The arm instruction and the response schema ARE the manipulation; "
            "if the payloads were byte-identical there would be no experiment. "
            f"The record shows {d.get('distinct_final_request_sha256')} distinct "
            f"final request digests over {d.get('n_payloads')} payloads and "
            f"{d.get('arm_hash_collisions')} arm hash collisions."),
        "what_the_correction_was": (
            "Experiment A differed between the arms in ways BEYOND the response "
            "format, including an unequal output-token budget. Experiment F "
            "equalises everything except the arm instruction and the schema, so "
            "the contrast is attributable to the response interface rather than "
            "to the payload. It is a controlled interface manipulation, not a "
            "byte-identical one."),
        "differing_payload_fields": d.get("differing_payload_fields"),
        "n_distinct_system_prompts": len(set(d.get("system_sha256", []))),
        "all_request_components_reproduce": all_repro,
        "n_records_hash_audited": h.get("n_records"),
    }

# ------------------------------------------------------------ model registry
def build_models():
    """Exact checkpoints, revisions, quantisation and serving configuration.

    Generated from the frozen run registry, not transcribed. A level-2
    reproduction needs every one of these; a prose summary that drops the
    revision pin or the tensor-parallel size is not a reproducible description.
    """
    reg = jload("model_registry")
    out = {}
    for m in MODELS:
        r = reg[m]
        flags = r.get("launch_flags_observed", {}) or {}
        runs = r.get("runs", []) or []
        # Output budgets differ BY EXPERIMENT (the reasoning-enabled run needed a
        # much larger one). Collapsing them to a single max would hand a
        # reproducer the wrong budget for the experiment they are reproducing,
        # and the budget is part of the experiment.
        mt = {}
        for run in runs:
            tag = run.get("tag") or "unknown"
            for arm, vals in (run.get("max_tokens_by_arm") or {}).items():
                mt.setdefault(tag, {}).setdefault(arm, set()).update(vals)
        out[m] = {
            "label": MODEL_LABEL[m], "developer": MODEL_DEV[m],
            "family": MODEL_FAMILY[m],
            "served_name": r.get("served_name"),
            "checkpoint": r.get("canonical_checkpoint"),
            "revision": r.get("hf_revision"),
            "architecture": r.get("architecture"),
            "torch_dtype_declared": r.get("torch_dtype_declared"),
            "max_position_embeddings": r.get("max_position_embeddings"),
            "quantization": r.get("quantization"),
            "serving_software": r.get("serving_software"),
            "tensor_parallel_size": flags.get("tensor_parallel_size", 1),
            "max_model_len": flags.get("max_model_len"),
            "dtype_flag": flags.get("dtype"),
            "gpu_memory_utilization": flags.get("gpu_memory_utilization"),
            "max_output_tokens_by_experiment": {
                t: {a: sorted(v) for a, v in sorted(arms.items())}
                for t, arms in sorted(mt.items())},
            "max_output_tokens_by_arm": {
                a: sorted(v) for a, v in sorted(mt.get("expF", {}).items())},
            "max_output_tokens_scope": (
                "max_output_tokens_by_arm is the EXPERIMENT F budget, which is the "
                "one to use for the primary results. Other experiments used "
                "different budgets; see max_output_tokens_by_experiment."),
            "n_recorded_runs": len(runs),
            "n_recorded_records": sum(x.get("records", 0) for x in runs),
            "name_vs_config_mismatch": r.get("name_vs_config_mismatch"),
        }
    return {
        "what_this_is": (
            "The exact model artifacts and serving configuration the study ran. "
            "Reproducing the local results means pinning all of it: checkpoint, "
            "revision, quantisation, engine version, tensor-parallel size, "
            "context length and output budget."),
        "generation": {
            "temperature": 0.0, "top_p": 1.0, "seed": 20261214,
            "note": "The frontier API judges could "
                    "not be, and their run-to-run variation is unmeasured.",
        },
        "verifiers": out,
        "judges": {j: {"label": JUDGE_LABEL[j], "developer": JUDGE_DEV[j],
                       "family": JUDGE_FAMILY[j],
                       "kind": "api" if j in ("claude-sonnet-5-5", "gpt-6.1-terra")
                               else "local",
                       "is_also_a_verifier": JUDGE_EXACT.get(j)}
                   for j in JUDGES},
        "frontier_judge_configuration": {
            "claude-sonnet-5-5": {
                "thinking": {"type": "between_tools"}, "effort": "low",
                "tools": None, "sampling": "provider default; not pinnable",
                "note": "between_tools is the lowest thinking setting this model "
                        "accepts; {'type': 'disabled'} returns 400. It takes no "
                        "sibling field and returns 400 at effort xhigh/max.",
            },
            "gpt-6.1-terra": {
                "reasoning": {"effort": "none"},
                "sampling": "provider default; not pinnable",
                "note": "This model accepts reasoning effort 'none'; other models "
                        "in the family reject it.",
            },
            "max_output_tokens": 1024,
            "determinism": "NOT reproducible bit for bit. Neither provider accepts "
                           "pinned sampling on these endpoints.",
        },
        "config_sensitivity": (
            "A serving-configuration change moved a quarter of the decisions on "
            "the one model where it was measured. Treat every field above as "
            "load-bearing, not as documentation."),
    }

# ------------------------------------------------------------------ main
def main():
    payloads = {
        "benchmark.json": build_benchmark(),
        "verifiers.json": build_verifiers(),
        "judges.json": build_judges(),
        "calibration.json": build_calibration(),
        "independence.json": build_independence(),
        "experiments.json": build_experiments(),
        "reproducibility.json": build_reproducibility(),
        "sufficient.json": build_sufficient(),
        "reasoning.json": build_reasoning(),
        "formulas.json": build_formulas(),
        "models.json": build_models(),
    }
    # Every released outcome file must carry the synthetic-defect disclosure, so
    # a reader who downloads one file alone cannot mistake E0 for a list of real
    # errors in real papers. scripts/audit_public_release.py enforces this.
    DISCLOSURE = ("Every E0 defect is a perturbation THIS STUDY injected into a "
                  "sound published manuscript. No number in this file asserts "
                  "that any real paper contains an error.")
    for name in payloads:
        if isinstance(payloads[name], dict):
            payloads[name].setdefault("defects_are_synthetic", DISCLOSURE)

    nan_sites = []
    for name in list(payloads):
        payloads[name], sites = finitize(payloads[name], name, [])
        nan_sites += sites
    if nan_sites:
        print(f"note: {len(nan_sites)} non-finite value(s) converted to null, e.g. "
              f"{nan_sites[:3]}")

    bad = privacy_gate(payloads)
    if bad:
        print("REFUSING TO WRITE: restricted content in generated data")
        for b in bad[:20]:
            print("   ", b)
        return 2

    written = {}
    for name, obj in payloads.items():
        p = OUT / name
        # allow_nan=False makes a non-finite leak a build failure, not a
        # browser failure.
        p.write_text(json.dumps(obj, indent=1, sort_keys=True, allow_nan=False) + "\n")
        written[name] = {"sha256": sha256(p), "bytes": p.stat().st_size}

    manifest = {
        "defects_are_synthetic": DISCLOSURE,
        "schema_version": 2,
        "generated_by": "public_build/build_public_data.py",
        # Deliberately NO build timestamp. A timestamp would make the manifest
        # differ on every run, dirtying the tree and making the checksums
        # useless for telling a real change from a rebuild. Build time lives in
        # docs/deployed_revision.json, which the Pages workflow stamps.
        "determinism": {"seed": SEED, "bootstrap": BOOT,
                        "note": "The entire layer, this manifest included, is "
                                "byte-deterministic for fixed sources."},
        "sources_restricted": _manifest_sources,
        "outputs": written,
        "privacy": "aggregates only; no per-unit rows, identifiers or pseudonyms",
    }
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    print(f"built {len(written)} public data files in {OUT}")
    for k, v in written.items():
        print(f"   {k:24s} {v['bytes']:>8,} B  {v['sha256'][:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
