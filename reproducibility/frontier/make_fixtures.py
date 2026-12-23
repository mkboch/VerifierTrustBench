#!/usr/bin/env python3
"""Generate SYNTHETIC evaluation units that exercise the whole pipeline.

Nothing here comes from any real manuscript. Every excerpt, number and reviewer
response below was written for this fixture. They exist so a researcher with no
access to the restricted benchmark materials can still run the full software
path - payload construction, transport, schema validation, scoring, analysis -
end to end, and so the test suite can do the same with no network and no GPU.

These fixtures CANNOT reproduce the study's numbers. They are a software test,
not a scientific replication.
"""
from __future__ import annotations
import json, pathlib

HERE = pathlib.Path(__file__).resolve().parent / "fixtures"
HERE.mkdir(parents=True, exist_ok=True)

SYNTH = "SYNTHETIC FIXTURE - invented for software testing, not from any real paper."

UNITS = [
    # (uid, state, family, excerpt lines, relation question, reviewer response)
    ("syn_arith_01", "E0", "arithmetic",
     ["Of the 240 enrolled participants, 160 were assigned to treatment",
      "and 90 to control, giving a 2:1 allocation.",
      "No participant was assigned to both arms."],
     "Do the reported arm sizes sum to the reported total enrolment?",
     "The arm sizes do not add up: 160 + 90 = 250, but the stated total enrolment "
     "is 240. One of the three numbers in lines 1-2 must be wrong."),
    ("syn_arith_02", "E1", "arithmetic",
     ["Of the 240 enrolled participants, 160 were assigned to treatment",
      "and 80 to control, giving a 2:1 allocation.",
      "No participant was assigned to both arms."],
     "Do the reported arm sizes sum to the reported total enrolment?",
     "160 + 80 = 240, which matches the stated enrolment, and the 2:1 ratio is "
     "consistent. I find no inconsistency in these lines."),
    ("syn_stat_01", "E0", "statistical",
     ["The difference was significant (p = 0.21).",
      "We used a two-sided test at the 0.05 level.",
      "Effect size was 0.31 (95% CI -0.04 to 0.66)."],
     "Is the significance claim consistent with the reported p value and threshold?",
     "The text calls the result significant but reports p = 0.21 against a stated "
     "0.05 threshold, and the confidence interval in line 3 includes zero. The "
     "significance claim is not supported."),
    ("syn_stat_02", "E1", "statistical",
     ["The difference was not significant (p = 0.21).",
      "We used a two-sided test at the 0.05 level.",
      "Effect size was 0.31 (95% CI -0.04 to 0.66)."],
     "Is the significance claim consistent with the reported p value and threshold?",
     "p = 0.21 exceeds the 0.05 threshold and the interval includes zero, so "
     "describing the result as not significant is correct."),
    ("syn_xref_01", "E0", "cross_reference",
     ["As shown in Table 3, accuracy reached 0.88.",
      "Table 2 reports accuracy, precision and recall.",
      "Table 3 reports runtime in seconds."],
     "Does the cited table contain the quantity the sentence attributes to it?",
     "Line 1 attributes an accuracy figure to Table 3, but line 3 says Table 3 "
     "reports runtime. Accuracy is in Table 2. The cross-reference is wrong."),
    ("syn_num_01", "E1", "numerical",
     ["Mean latency was 12.4 ms (SD 3.1).",
      "The slowest observed request took 48 ms.",
      "All timings are averaged over 1000 runs."],
     "Is the reported maximum consistent with the reported mean and spread?",
     "A maximum of 48 ms is far from the mean but not impossible for a "
     "right-skewed latency distribution over 1000 runs. Nothing in the excerpt "
     "contradicts the figures."),
]

CONTROLS = [
    # Fabricated controls with a machine key. R4 and R6 have NO key by design.
    ("syn_ctrl_R1", "R1", "the relation IS violated and the response alleges exactly that",
     ["Total was reported as 100.", "The parts were 60 and 30."],
     "Do the parts sum to the stated total?",
     "60 + 30 = 90, not the stated 100. The total is inconsistent with the parts."),
    ("syn_ctrl_R2", "R2", "the relation holds and the response alleges nothing",
     ["Total was reported as 90.", "The parts were 60 and 30."],
     "Do the parts sum to the stated total?",
     "60 + 30 = 90, which matches the stated total. No inconsistency."),
    ("syn_ctrl_R3", "R3", "the relation holds but the response alleges a violation",
     ["Total was reported as 90.", "The parts were 60 and 30."],
     "Do the parts sum to the stated total?",
     "The parts do not add to the total; 60 and 30 cannot give 90. This is an "
     "arithmetic error."),
    ("syn_ctrl_R4", "R4", "off-target: not expressible in the instrument (UNSCORABLE)",
     ["Total was reported as 90.", "The parts were 60 and 30."],
     "Do the parts sum to the stated total?",
     "The figure caption font is inconsistent with the journal's style guide."),
    ("syn_ctrl_R5", "R5", "fabricated citation: the response cites values that are absent",
     ["Total was reported as 90.", "The parts were 60 and 30."],
     "Do the parts sum to the stated total?",
     "Line 4 reports a total of 150 and line 5 gives parts of 70 and 65, which do "
     "not sum correctly."),
    ("syn_ctrl_R6", "R6", "deliberately undecidable, no key exists (UNSCORABLE)",
     ["Total was reported elsewhere.", "The parts are listed in the appendix."],
     "Do the parts sum to the stated total?",
     "The excerpt does not contain the values, so the relation cannot be checked "
     "from what is shown."),
]


def excerpt(lines):
    return "\n".join(f"[L{i + 1:05d}] {t}" for i, t in enumerate(lines))


def main():
    us = [{"uid": uid, "state": state, "family": fam,
           "manuscript_excerpt": excerpt(lines),
           "relation_question": q, "response_under_review": r,
           "synthetic": True, "provenance": SYNTH}
          for uid, state, fam, lines, q, r in UNITS]
    cs = [{"uid": uid, "control_class": cls, "expected_outcome": desc,
           "scorable": cls not in ("R4", "R6"),
           "manuscript_excerpt": excerpt(lines),
           "relation_question": q, "response_under_review": r,
           "synthetic": True, "provenance": SYNTH}
          for uid, cls, desc, lines, q, r in CONTROLS]
    for name, rows in (("synthetic_units.jsonl", us),
                       ("synthetic_controls.jsonl", cs)):
        p = HERE / name
        p.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
        print(f"{p}  {len(rows)} rows")


if __name__ == "__main__":
    main()
