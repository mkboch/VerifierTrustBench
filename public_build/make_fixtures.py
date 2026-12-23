#!/usr/bin/env python3
"""Synthetic fixtures for testing the public layer without restricted data.

Everything here is FABRICATED by a seeded generator. It is not a measurement,
must never be cited, and exists so the pipeline, the schema and the playground
can be exercised in CI on a machine that has no access to the frozen records.
"""
from __future__ import annotations
import json, pathlib, random, sys

OUT = pathlib.Path(__file__).resolve().parent.parent / "tests" / "fixtures"
OUT.mkdir(parents=True, exist_ok=True)
SEED = 20261222
MODELS = ["m_alpha", "m_beta", "m_gamma", "m_delta", "m_epsilon"]
JUDGES = ["judge_one", "judge_two", "judge_three"]


def main():
    rng = random.Random(SEED)
    def ci(v, w=0.08):
        return [max(0.0, round(v - w, 6)), min(1.0, round(v + w, 6))]

    verifiers = {"endpoint": "SYNTHETIC", "SYNTHETIC": True,
                 "note": "Fabricated. Not a measurement.", "per_model": {}}
    base = 0.7
    for i, m in enumerate(MODELS):
        tpr = round(base - i * 0.13, 6)
        fpr = round(0.02 + i * 0.004, 6)
        verifiers["per_model"][m] = {
            "label": m, "developer": "SYNTH", "family": "SYNTH",
            "n_responses": 240, "n_E0": 120, "n_E1": 120, "n_manuscripts": 21,
            "detection_E0": {"value": tpr, "ci95": ci(tpr), "n": 120, "n_clusters": 21},
            "false_alarm_E1": {"value": fpr, "ci95": ci(fpr, 0.02), "n": 120, "n_clusters": 21},
            "youden_j": {"value": round(tpr - fpr, 6), "ci95": ci(tpr - fpr)},
            "balanced_accuracy": {"value": round((tpr + 1 - fpr) / 2, 6),
                                  "ci95": ci((tpr + 1 - fpr) / 2, 0.04)},
        }
    verifiers["ordering"] = MODELS
    verifiers["adjacent_contrasts"] = [
        {"higher": a, "lower": b, "diff": 0.13, "ci95": [0.05, 0.21],
         "n_clusters": 21, "separated": True}
        for a, b in zip(MODELS, MODELS[1:])]
    verifiers["n_adjacent_separated"] = 4
    verifiers["n_adjacent_pairs"] = 4

    edge = {
        "note": "Edge cases the playground must survive without throwing.",
        "SYNTHETIC": True,
        "null_rate": {"value": None, "ci95": [None, None], "n": 0, "n_clusters": 0},
        "zero_rate": {"value": 0.0, "ci95": [0.0, 0.0], "n": 50, "n_clusters": 21},
        "unit_rate": {"value": 1.0, "ci95": [1.0, 1.0], "n": 50, "n_clusters": 21},
        "degenerate_kappa": {"kappa": 0.0, "raw_agreement": 0.919,
                             "status": "DEGENERATE_MARGINAL", "interpretable": False},
        "empty_dict": {}, "empty_list": [],
        "long_label": "x" * 300,
    }

    (OUT / "verifiers_synthetic.json").write_text(
        json.dumps(verifiers, indent=1, sort_keys=True, allow_nan=False) + "\n")
    (OUT / "edge_cases.json").write_text(
        json.dumps(edge, indent=1, sort_keys=True, allow_nan=False) + "\n")
    print(f"wrote synthetic fixtures to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
