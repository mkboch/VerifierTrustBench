#!/usr/bin/env python3
"""Generate the machine-readable scientific claim registry.

Every claim carries a status, the evidence that supports it, and -- where the
claim is numeric -- a machine-checkable assertion against the published data.
`tests/test_claims.py` evaluates every assertion, so a claim cannot drift away
from the data without failing CI.

Status vocabulary:
  established  - supported by the frozen records and reproduced independently
  exploratory  - computed, but confounded, post hoc, or otherwise not confirmatory
  inconclusive - measured, interval includes the null, no direction established
  withdrawn    - previously asserted, now retracted; retained for the record
  limitation   - a known unresolved constraint on interpretation
"""
from __future__ import annotations
import json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
D = ROOT / "docs" / "data" / "v2"

def L(name):
    return json.loads((D / name).read_text())

V, J, C, E, I, R = (L("verifiers.json"), L("judges.json"), L("calibration.json"),
                    L("experiments.json"), L("independence.json"),
                    L("reproducibility.json"))

CLAIMS = []
def claim(cid, status, text, evidence, assertion=None, supersedes=None, note=None):
    CLAIMS.append({k: v for k, v in dict(
        id=cid, status=status, claim=text, evidence=evidence,
        assertion=assertion, supersedes=supersedes, note=note).items() if v is not None})

# ---------------------------------------------------------------- established
claim("C-001", "established",
      "On the frozen deterministic checker-grounded endpoint, the five verifiers "
      "order Qwen3.8-27B > Qwen3.6-27B > Gemma-4-12B > Granite-4.2-30B > Qwen3-8B, "
      "and every adjacent pair is separated at 95% with manuscript-clustered "
      "paired bootstrap intervals.",
      "verifiers.json: ordering, adjacent_contrasts",
      {"path": "verifiers.json:n_adjacent_separated", "op": "==", "value": 4})

claim("C-002", "established",
      "Under the AI-judge endpoint, all five judges reproduce that same ordering "
      "as POINT ESTIMATES, but point-estimate agreement is not statistical "
      "separation: see C-003.",
      "judges.json: rankings_all_valid (D1_frozen_primary|exclude)",
      {"path": "judges.json:rankings_all_valid.D1_frozen_primary|exclude.identical_across_judges",
       "op": "==", "value": True})

# Counted over ALL 20 judge x adjacent-pair contrasts, not over one judge's four.
# The earlier wording said "the three lower adjacent contrasts separate for
# every judge", which the published data contradicts: Qwen3.6-27B vs
# Gemma-4-12B under the Qwen3.8-27B judge is +2.80 pp [-7.18, +12.11] and does
# not separate. Checking only GPT's four separated contrasts could never have
# caught that, so the claim is now generated from the full grid.
_J = L("judges.json")
_V = L("verifiers.json")
_lbl = lambda k: (_V["per_model"].get(k) or {}).get("label", k)
_sum = _J["adjacent_contrast_summary"]
_njudges, _npairs = _sum["n_judges"], _sum["n_adjacent_pairs"]
_total, _total_sep = (_sum["n_judge_pair_contrasts"],
                      _sum["n_separated_over_all_judge_pair_contrasts"])
_always = [p for p in _sum["by_pair"] if p["separates_under_every_judge"]]
_never_all = [p for p in _sum["by_pair"] if not p["separates_under_every_judge"]]
_pairname = lambda p: f"{_lbl(p['higher'])} vs {_lbl(p['lower'])}"


_c003 = (
    f"Under the AI-judge endpoint, {_total_sep} of the {_total} judge x "
    f"adjacent-pair contrasts separate at 95%. "
    f"{len(_always)} of the {_npairs} adjacent pairs separate under every judge "
    f"({'; '.join(_pairname(p) for p in _always)}). The remaining "
    f"{len(_never_all)} do not: "
    + "; ".join(f"{_pairname(p)} separates for {p['n_judges_separating']} of "
                f"{_njudges}" for p in _never_all)
    + ". No adjacent pair is separated under every judge except those named, and "
      "the ordering of the models is therefore not statistically established "
      "throughout.")

claim("C-003", "established",
      _c003,
      "judges.json: adjacent_contrasts, over all "
      f"{_total} judge x pair contrasts",
      {"path": "judges.json:adjacent_contrast_summary."
               "n_separated_over_all_judge_pair_contrasts",
       "op": "==", "value": _total_sep})

claim("C-004", "established",
      "Both frontier judges returned schema-valid output on every one of the "
      "1,192 corpus units; the three local judges did not.",
      "judges.json: per_judge[*].schema_validity",
      {"path": "judges.json:per_judge.claude-sonnet-5-5.schema_validity",
       "op": "==", "value": 1.0})

claim("C-005", "established",
      "All three local judges score 0.000 on the fabricated-citation control "
      "class R5, and never abstain on the deliberately undecidable class R6.",
      "calibration.json: per_judge[*].per_class.R5",
      {"path": "calibration.json:per_judge.gemma4_12b_SELF.per_class.R5.accuracy_on_decided",
       "op": "==", "value": 0.0})

# Counted from the data, not asserted. An earlier version of this claim said
# "two of the three local judges", which was wrong: the second-lowest judge
# clears the comparator, narrowly. A claim about a count has to be computed.
_cal = L("calibration.json")
_jud = L("judges.json")
_ref = _cal["reference_strategies"]["best_constant_accuracy"]
_local = [k for k in _cal["per_judge"] if _jud["per_judge"][k]["kind"] != "api"]
_below = sorted(k for k in _local
                if _cal["per_judge"][k]["accuracy_on_decided"] <= _ref)
_near = sorted(k for k in _local
               if 0 < _cal["per_judge"][k]["accuracy_on_decided"] - _ref <= 0.02)
_c006 = (
    f"A CONSTANT uninformative reply scores {_ref:.3f} on the keyed controls. "
    f"{len(_below)} of the {len(_local)} local judges "
    f"{'falls' if len(_below) == 1 else 'fall'} at or below that"
    + (f", and {len(_near)} more "
       f"{'clears' if len(_near) == 1 else 'clear'} it by under two points"
       if _near else "")
    + ", so keyed accuracy at that level is not evidence of comprehension.")

claim("C-006", "established",
      _c006,
      "calibration.json: reference_strategies.best_constant_accuracy",
      {"path": "calibration.json:reference_strategies.best_constant_accuracy",
       "op": "~=", "value": 0.4444444444444444})

_R = L("reproducibility.json")["fixed_configuration_repeatability"]
claim("C-007", "established",
      f"Under one fixed configuration, two executions produced zero observed "
      f"decision changes among the {_R['n_jointly_mappable']:,} JOINTLY MAPPABLE "
      f"positions - those valid in both executions. A further "
      f"{_R['n_invalid_in_both']} positions were invalid in both executions "
      f"(truncated at the output-token cap) and carry no decision to change; "
      f"{_R['n_paired_positions']:,} positions were paired in total. This is an "
      f"observed result on one tested configuration and is not universal "
      f"determinism.",
      "reproducibility.json: fixed_configuration_repeatability",
      {"path": "reproducibility.json:fixed_configuration_repeatability.decision_changes_observed",
       "op": "==", "value": 0},
      note="Scope-limited: see C-103.")

claim("C-008", "established",
      "The two frontier judges are developer-disjoint from all five verifiers; "
      "two of the three local judges score their own or a sibling model.",
      "independence.json: per_judge[*].fully_developer_disjoint",
      {"path": "independence.json:per_judge.gpt-6.1-terra.fully_developer_disjoint",
       "op": "==", "value": True})

claim("C-009", "established",
      "Corrected Experiment F delivers byte-identical payloads to both response "
      "arms, so its arm contrast isolates response format; Experiment A does not.",
      "experiments.json: experiment_F.what_was_corrected, experiment_A.CONFOUND")

# ---------------------------------------------------------------- inconclusive
# The discrimination conclusion rests on DELTA-J, the discrimination endpoint.
# It previously rested on dTPR, which is a component (the hit rate), not the
# discrimination measure. dTPR and dFPR are reported separately and are not the
# basis of this claim.
_F = L("experiments.json")["experiments"]["experiment_F"]["endpoints"]
_fa = _F["alleged"]
_fl = _F["localized"]
_lo, _hi = _fa["dJ_ci"]
_boundary = abs(_lo) < 1e-9
_c101 = (
    f"Corrected Experiment F finds no established discrimination advantage for "
    f"either response interface on the PRIMARY endpoint. Discrimination is "
    f"measured by Youden's J: the verdict-minus-list dJ is "
    f"{_fa['dJ']:+.2f} pp with a 95% interval of "
    f"[{_lo:+.2f}, {_hi:+.2f}] pp, which does not exclude zero"
    + (" - the lower bound sits numerically ON zero, so this is a boundary "
       "case and is reported as inconclusive rather than as a positive result"
       if _boundary else "")
    + ". The component rates dTPR and dFPR, and the secondary localized "
      "endpoint, are reported separately and are not the basis of this "
      "conclusion.")

claim("C-101", "inconclusive",
      _c101,
      "experiments.json: experiment_F.endpoints.alleged.dJ_ci",
      {"path": "experiments.json:experiments.experiment_F.endpoints.alleged.dJ_excludes_zero",
       "op": "==", "value": False},
      note=("The secondary localized endpoint DOES exclude zero "
            f"(dJ {_fl['dJ']:+.2f} pp [{_fl['dJ_ci'][0]:+.2f}, "
            f"{_fl['dJ_ci'][1]:+.2f}]). A secondary endpoint is not promoted to "
            "rescue an inconclusive primary one; both are published and the "
            "primary governs the conclusion."))

claim("C-102", "inconclusive",
      "Experiment E1 replicates on previously unused relations and does not "
      "establish a format effect either. A non-significant result is not "
      "evidence of no effect.",
      "experiments.json: experiment_E1.interpretation_guard")

# ---------------------------------------------------------------- exploratory
claim("C-201", "exploratory",
      "Experiment A reports a positive dJ whose interval excludes zero, but the "
      "two arms did not receive byte-identical payloads. The contrast mixes "
      "response format with payload differences and does not isolate format.",
      "experiments.json: experiment_A.CONFOUND",
      {"path": "experiments.json:experiments.experiment_A.status",
       "op": "==", "value": "EXPLORATORY_AND_CONFOUNDED"})

claim("C-202", "exploratory",
      "The checker-grounded 'grounded' endpoint was defined after Experiment F "
      "outcomes were known. It is post hoc and not confirmatory.",
      "experiments.json: grounded_endpoint.POST_HOC_WARNING")

# ---------------------------------------------------------------- withdrawn
claim("C-301", "withdrawn",
      "WITHDRAWN: 'the keyed-control chance floor is approximately 0.25.' 0.25 is "
      "the expected score of one uninformative strategy, not a floor; a constant "
      "reply scores 0.444.",
      "calibration.json: reference_strategies", supersedes="C-006")

claim("C-302", "withdrawn",
      "WITHDRAWN: 'kappa of exactly 0.000 is undefined there.' It is exactly 0 "
      "and well defined; it is UNINFORMATIVE because one rater is constant. Raw "
      "agreement on those pairs ranges 0.535 to 0.919.",
      "judges.json: agreement[*].support.status == DEGENERATE_MARGINAL")

claim("C-303", "withdrawn",
      "WITHDRAWN: 'judge choice moves the measured level more than the systems "
      "differ.' On a common scale between-system spread (0.495) exceeds "
      "between-judge spread (0.455).",
      "judges.json: spread_comparison",
      {"path": "judges.json:spread_comparison.between_judge_exceeds_between_system",
       "op": "==", "value": False})

claim("C-304", "withdrawn",
      "WITHDRAWN: 'all five judges recover the identical ranking' stated without "
      "qualification. True for point estimates in 12 of 15 robustness cells, but "
      f"only {_sum['n_separated_over_all_judge_pair_contrasts']} of "
      f"{_sum['n_judge_pair_contrasts']} judge x adjacent-pair contrasts "
      f"separate, only {_sum['n_pairs_separating_under_every_judge']} of "
      f"{_sum['n_adjacent_pairs']} pairs separate under every judge, and the "
      "ordering reverses under the exploratory localization endpoint.",
      "judges.json: rankings_all_valid, adjacent_contrasts", supersedes="C-002")

_LA = L("sufficient.json")["linkage_audit"]
claim("C-307", "withdrawn",
      "WITHDRAWN: 'manuscript cluster labels can never be linked to a source "
      "manuscript, not even by someone who later obtains the corpus list.' "
      f"Measured: cluster sizes form a fingerprint shared with the legacy "
      f"per-cell release (v2 E0 counts are exactly twice the legacy relation "
      f"counts), and combining the two public releases links "
      f"{_LA['attack_2_cross_release_linkage']['n_clusters_linked_uniquely']} of "
      f"{_LA['attack_2_cross_release_linkage']['n_clusters']} clusters uniquely, "
      f"disclosing the research domain of "
      f"{_LA['attack_2_cross_release_linkage']['n_clusters_with_domain_narrowed_to_one']}"
      f" of them. The labels carry no identifier and no reconstructable "
      f"ordering, but anonymity is not guaranteed and is no longer claimed.",
      "sufficient.json: linkage_audit",
      {"path": "sufficient.json:linkage_audit.attack_1_size_fingerprint."
               "v2_counts_are_exactly_twice_legacy",
       "op": "==", "value": True})

claim("C-112L", "limitation",
      "Cluster labels are pseudonymous, not anonymous. Cross-release linkage "
      "narrows some clusters to a single legacy cluster and reveals its domain; "
      "an adversary holding the manuscript list can narrow some clusters "
      "further using relation counts and domains. The published protections are "
      "the absence of identifiers and a secret label ordering, not a guarantee "
      "of unlinkability.",
      "sufficient.json: linkage_audit.what_is_NOT_guaranteed")

claim("C-305", "withdrawn",
      "WITHDRAWN: the gold-label scorer screens were once described as six human "
      "reviewers. They were six language-model chat sessions and are exploratory. "
      "A separate, later six-person volunteer exercise is distinct from them.",
      "legacy research_results.json: scorer_correction_scenarios.PROVENANCE_CORRECTION_2026_11_16")

claim("C-306", "withdrawn",
      "WITHDRAWN: released pseudonyms were presented as privacy-protecting while "
      "being generated with a published placeholder salt, and were invertible to "
      "real manuscript identifiers. The public layer now publishes no pseudonyms "
      "at all.",
      "MANIFEST.json: privacy")

# ---------------------------------------------------------------- limitations
for cid, text in [
    ("C-101L", "No human adjudication of MODEL SEMANTIC OUTPUT was performed: no person read a verifier's response and ruled on whether its reasoning was correct, and no AI judge, local or frontier, was validated against such a ruling. No AI judge is human ground truth or a substitute for expert review. A separate six-volunteer exercise DID take place: it collected blinded REFERENCE LABELS on 16 relations - judgements about the relations themselves, not adjudications of any model's output - and it is reported only as aggregate counts. Neither exercise supplies a human gold standard for the judge endpoints reported here."),
    ("C-102L", "Experiment E1 draws previously unused relations from the SAME "
               "manuscript corpus. It is not generalization to unseen "
               "manuscripts, authors, venues or fields."),
    ("C-103", "The repeatability result covers ONE fixed configuration and two "
              "executions. It is not universal determinism and not a claim of "
              "zero execution variance under other settings."),
    ("C-104", "Allegation propensity, localization and semantic correctness are "
              "three different things. A model that alleges often scores high on "
              "allegation rate while being wrong; localization requires citing "
              "the target line; neither establishes that the alleged problem is "
              "the real one."),
    ("C-105", "Evidence consistent with no injected defect is NOT certified "
              "scientific correctness. E1 means 'as published', not 'verified "
              "sound'."),
    ("C-106", "Developer independence removes one confound (a judge scoring its "
              "own or a sibling's output). It does not establish absence of judge "
              "bias: shared training data, annotation conventions and prompt "
              "priors were not measured."),
    ("C-107", "Absolute rates are judge-dependent and must always be reported "
              "with the judge that produced them."),
    ("C-108", "Keyed-control accuracy and coverage are confounded across judges "
              "that abstain at different rates."),
    ("C-109", "This repository publishes aggregates only. It does not enable "
              "complete raw-record reproduction."),
    ("C-110", "Failed calibrations, refusals, abstentions and negative findings "
              "are retained and published, not filtered out."),
    ("C-111", "The benchmark's defects are synthetic perturbations injected by "
              "this study. No figure asserts an error in any real publication."),
]:
    claim(cid, "limitation", text, "SCIENTIFIC_LIMITATIONS.md")

def main():
    reg = {
        "schema_version": 1,
        "defects_are_synthetic": (
            "Every E0 defect is a perturbation THIS STUDY injected into a sound "
            "published manuscript. No claim in this registry asserts that any "
            "real paper contains an error."),
        "what_this_is": ("The authoritative registry of scientific claims. Every "
                         "sentence in the README, documentation and playground is "
                         "audited against this file."),
        "status_vocabulary": {
            "established": "supported by the frozen records and independently reproduced",
            "exploratory": "computed but confounded, post hoc or otherwise not confirmatory",
            "inconclusive": "measured; the interval includes the null",
            "withdrawn": "previously asserted, now retracted, retained for the record",
            "limitation": "a known unresolved constraint on interpretation",
        },
        "counts": {},
        "claims": CLAIMS,
    }
    for c in CLAIMS:
        reg["counts"][c["status"]] = reg["counts"].get(c["status"], 0) + 1
    p = D / "claims.json"
    p.write_text(json.dumps(reg, indent=1, sort_keys=False) + "\n")
    print(f"wrote {p}  ({len(CLAIMS)} claims)")
    for k, v in sorted(reg["counts"].items()):
        print(f"   {k:14s} {v}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
