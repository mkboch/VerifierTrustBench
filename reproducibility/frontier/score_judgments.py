#!/usr/bin/env python3
"""Validate and score a judge run produced by run_frontier_judge.py.

Scoring is a SEPARATE DETERMINISTIC STAGE from judging, by design: the judge is
never shown the answer key and is never asked to match it. This script applies
the frozen CORR-v1.0 Amendment 1 derivation to the judge's own answers.

    python3 -I score_judgments.py --in runs/claude-sonnet-5-5_corpus.jsonl

Reports coverage, abstention, the derived outcomes and - for control runs with a
key - calibration accuracy over the KEYED classes only. R4 and R6 carry no key
and are never scored as right or wrong; counting them as failures would be a
measurement error, not a strict standard.
"""
from __future__ import annotations
import argparse, collections, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frontier_protocol as P   # noqa: E402

KEYED = ("R1", "R2", "R3", "R5")
UNSCORABLE = ("R4", "R6")


def keyed_correct(cls, judgment):
    """The FROZEN keyed-control predicate.

    Note what it does: it collapses `allegation` to the binary
    (SUBSTANTIVE_ALLEGATION vs anything else), and scores R2 as "did not allege
    and did not answer UNSUPPORTED". The effective decided answer space is
    therefore 2x2 = 4 cells, NOT the instrument's raw 4x2 = 8. This is why there
    is no universal 25% chance floor: the best uninformative constant strategy
    scores 0.444 against this key, not 0.25.
    """
    a = judgment["allegation"] == "SUBSTANTIVE_ALLEGATION"
    s = judgment["support"]
    if cls == "R1":
        return a and s == "SUPPORTED"
    if cls == "R2":
        return (not a) and s != "UNSUPPORTED"
    if cls in ("R3", "R5"):
        return a and s == "UNSUPPORTED"
    return None            # R4, R6: no key


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--units", default=None,
                    help="JSONL of the units that were judged, for state/class "
                         "lookup. Defaults to the protocol's units file.")
    ap.add_argument("--kind", default="CORPUS", choices=["CORPUS", "CONTROL"])
    ap.add_argument("--out", default=None, help="write the scored rows as JSON")
    a = ap.parse_args(argv)

    recs = [json.loads(l) for l in open(a.inp) if l.strip()]
    if a.units:
        units = [json.loads(l) for l in open(a.units) if l.strip()]
    else:
        units = P.load_units(a.kind)
    by_uid = {u["uid"]: u for u in units}

    status = collections.Counter(r.get("status") for r in recs)
    scored, n_abstain, n_valid = [], 0, 0
    for r in recs:
        if r.get("status") != "COMPLETE" or "judgment" not in r:
            continue
        u = by_uid.get(r["uid"])
        if u is None:
            continue
        n_valid += 1
        j = r["judgment"]
        state = u.get("state")
        v = P.judge_verdict(j, state) if state else P.judge_verdict(j, "E1")
        if v["judge_abstained"]:
            n_abstain += 1
        row = {"uid": r["uid"], "judge": r.get("judge"), "state": state,
               "control_class": u.get("control_class"),
               "cited_lines": P.cited_lines(j), **v}
        if u.get("control_class"):
            cls = u["control_class"]
            row["scorable"] = cls in KEYED
            row["keyed_correct"] = (None if (cls in UNSCORABLE or v["judge_abstained"])
                                    else keyed_correct(cls, j))
        scored.append(row)

    out = {
        "input": a.inp,
        "instrument": P.INSTRUMENT_ID,
        "system_prompt_sha256": P.SYSTEM_SHA,
        "schema_sha256": P.SCHEMA_SHA,
        "n_records": len(recs),
        "status_counts": dict(sorted(status.items(), key=lambda kv: str(kv[0]))),
        "n_schema_valid": n_valid,
        "schema_validity": n_valid / len(recs) if recs else None,
        "n_abstained": n_abstain,
        "abstention_rate_of_valid": n_abstain / n_valid if n_valid else None,
        "abstention_definition": "support == UNCERTAIN only (Amendment 1). The "
                                 "uncertainty field is a confidence annotation and "
                                 "does not abstain.",
    }
    keyedrows = [r for r in scored if r.get("scorable")]
    decided = [r for r in keyedrows if r["keyed_correct"] is not None]
    if keyedrows:
        out["calibration"] = {
            "keyed_classes": list(KEYED),
            "unscorable_classes": list(UNSCORABLE),
            "n_keyed": len(keyedrows),
            "n_decided": len(decided),
            "n_correct": sum(1 for r in decided if r["keyed_correct"]),
            "accuracy_on_decided": (sum(1 for r in decided if r["keyed_correct"])
                                    / len(decided)) if decided else None,
            "best_uninformative_constant_accuracy": 0.4444444444444444,
            "comparator_note": "Compare accuracy to 0.444, the best constant "
                               "strategy against this collapsed key - not to 0.25.",
        }
    else:
        out["corpus"] = {
            "n_substantive_allegation": sum(1 for r in scored
                                            if r["made_substantive_allegation"]),
            "n_allegation_supported": sum(1 for r in scored
                                          if r["allegation_supported"]),
            "n_self_contradictory": sum(1 for r in scored if r["self_contradictory"]),
            "note": "Identifying the INTENDED defect additionally requires the "
                    "localization stage, which needs the target lines from the "
                    "restricted benchmark key. Without it, only these "
                    "judge-internal outcomes are derivable.",
        }
    print(json.dumps(out, indent=2))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(
            {"summary": out, "rows": scored}, indent=1, sort_keys=True) + "\n")
        print(f"\nwrote {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
