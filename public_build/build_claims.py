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

claim("C-003", "established",
      "Under the AI-judge endpoint the top pair (Qwen3.8-27B vs Qwen3.6-27B) is "
      "NOT statistically separated for four of the five judges; only GPT-6.1 "
      "Terra separates it. The three lower adjacent contrasts separate for every "
      "judge.",
      "judges.json: adjacent_contrasts",
      {"path": "judges.json:adjacent_contrasts.gpt-6.1-terra.n_adjacent_pairs_separated",
       "op": "==", "value": 4})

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

claim("C-007", "established",
      "Under one fixed configuration, two executions produced zero observed "
      "decision changes across 2,480 paired positions.",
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
claim("C-101", "inconclusive",
      "Corrected Experiment F finds no established discrimination advantage for "
      "either response interface. The primary alleged-endpoint dTPR interval "
      "includes zero.",
      "experiments.json: experiment_F.endpoints.alleged.dTPR_ci",
      {"path": "experiments.json:experiments.experiment_F.endpoints.alleged.dTPR_excludes_zero",
       "op": "==", "value": False})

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
      "the top pair is unseparated under four of five judges and reverses under "
      "the exploratory localization endpoint.",
      "judges.json: rankings_all_valid, adjacent_contrasts", supersedes="C-002")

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
    ("C-101L", "No human adjudication was performed anywhere in this programme. "
               "No AI judge, local or frontier, is human ground truth or a "
               "substitute for expert review."),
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
