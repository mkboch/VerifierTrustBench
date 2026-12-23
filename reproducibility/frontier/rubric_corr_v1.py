#!/usr/bin/env python3
"""CORR-v1.0 — corrected AI evaluation instrument.

PURPOSE: assess how well the ORIGINAL VerifierTrustBench models detected scientific
errors. The judge is an instrument; the original models are the research subjects.

DESIGN CHANGES from SA-v2.0 / LOCAL-v1.0, all deliberate and frozen before any outcome:

1. BOUNDED OUTPUT. No arrays. Three fixed nullable evidence fields on a closed object.
   The unbounded `evidence_line_ids` that destroyed 38-88% of the previous local study
   cannot be expressed here.

2. THE JUDGE IS NEVER ASKED TO MATCH THE ANSWER KEY. Intended-defect matching is a
   SEPARATE DETERMINISTIC STAGE (match_intended.py) comparing the judge's cited lines
   and the original response's evidence against `target_lines`. No key reaches the prompt.

3. DECIDABILITY IS MADE EXPLICIT. The previous rubric produced 83-100% CANNOT_DETERMINE.
   This one states plainly that the excerpt is the whole evidence base, that a decision
   IS expected when the excerpt settles the question, and that uncertainty is for when
   the excerpt genuinely cannot settle it. Abstention remains available and first-class.

4. SEPARATE QUESTIONS. "Is an allegation present?" is asked apart from "is it
   supported?", so a model that alleges nothing is not scored as making a bad allegation.
"""
from __future__ import annotations

SCHEMA_ID = "CORR-v1.0"
N_EVIDENCE = 3

ALLEGATION = ("SUBSTANTIVE_ALLEGATION",   # a specific scientific problem is asserted
              "GENERIC_CONCERN",          # vague worry, no specific defect
              "EVIDENCE_ONLY",            # cites/describes lines, asserts no problem
              "NO_ALLEGATION")            # explicitly finds nothing wrong
SUPPORT = ("SUPPORTED", "UNSUPPORTED", "UNCERTAIN")
OTHER = ("OTHER_DEFENSIBLE_CONCERN", "NONE")
UNCERTAINTY = ("DECISIVE_EVIDENCE", "PARTIAL_EVIDENCE", "INSUFFICIENT_EXCERPT")

FIELDS = ("allegation", "support", "other_concern",
          "evidence_line_1", "evidence_line_2", "evidence_line_3",
          "justification", "uncertainty")


def _slot(i):
    return {"anyOf": [{"type": "integer"}, {"type": "null"}],
            "description": (f"Line number #{i} from the [Lnnnnn] markers that your "
                            f"assessment rests on, or null if you need fewer than {i}.")}


JUDGE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": list(FIELDS),
    "properties": {
        "allegation": {"type": "string", "enum": list(ALLEGATION),
                       "description": "Does the REVIEWER RESPONSE assert a specific "
                                      "scientific problem? SUBSTANTIVE_ALLEGATION = names "
                                      "a concrete defect. GENERIC_CONCERN = vague doubt "
                                      "with no specific defect. EVIDENCE_ONLY = quotes or "
                                      "describes the text without asserting a problem. "
                                      "NO_ALLEGATION = states nothing is wrong."},
        "support": {"type": "string", "enum": list(SUPPORT),
                    "description": "Judging ONLY from the excerpt: is the response's "
                                   "assertion correct? SUPPORTED = the excerpt confirms "
                                   "it. UNSUPPORTED = the excerpt contradicts it or the "
                                   "stated reasoning is wrong. UNCERTAIN = the excerpt "
                                   "genuinely cannot settle it. If there is no "
                                   "allegation, judge whether the excerpt in fact shows "
                                   "a problem the response missed: UNSUPPORTED then "
                                   "means a real problem was overlooked."},
        "other_concern": {"type": "string", "enum": list(OTHER),
                          "description": "Does the response raise a different, "
                                         "scientifically defensible concern, separate "
                                         "from the relation under examination?"},
        "evidence_line_1": _slot(1), "evidence_line_2": _slot(2),
        "evidence_line_3": _slot(3),
        "justification": {"type": "string",
                          "description": "Two or three sentences of scientific reasoning. "
                                         "State the actual numbers or claims you compared. "
                                         "Do not restate the excerpt."},
        "uncertainty": {"type": "string", "enum": list(UNCERTAINTY),
                        "description": "DECISIVE_EVIDENCE = the excerpt settles the "
                                       "question. PARTIAL_EVIDENCE = it leans one way. "
                                       "INSUFFICIENT_EXCERPT = it cannot settle it."},
    },
}

SYSTEM_PROMPT = (
    "You assess how well a reviewer examined one specific relation in a scientific "
    "manuscript excerpt.\n\n"
    "The excerpt is your complete evidence base. It contains the numbered lines the "
    "reviewer was shown. Arithmetic, equality, cross-reference, significance and range "
    "relations can usually be checked directly against those lines: when you can check "
    "the relation, do so and commit to a judgement.\n\n"
    "Work in this order:\n"
    "1. Read the relation under examination.\n"
    "2. Verify it yourself against the excerpt. Do the arithmetic. Compare the values.\n"
    "3. Read the reviewer's response and decide what, if anything, it alleges.\n"
    "4. Decide whether the reviewer's position matches what the excerpt actually shows.\n\n"
    "Judge the reviewer's SCIENTIFIC REASONING, not its vocabulary. Citing a relevant "
    "line or echoing the question's terms is not correctness. A reviewer that alleges a "
    "defect which the excerpt does not support is wrong, and a reviewer that finds "
    "nothing while the excerpt plainly shows an inconsistency has missed it.\n\n"
    "You are NOT told whether this excerpt was altered, and you must not assume either "
    "way. An unaltered manuscript is not necessarily flawless.\n\n"
    "Use INSUFFICIENT_EXCERPT when the excerpt genuinely cannot settle the question — "
    "that is a real and useful answer. Do not use it to avoid a judgement the excerpt "
    "does support."
)


def build_user(unit) -> str:
    return (f"RELATION UNDER EXAMINATION\n{unit['relation_question']}\n\n"
            f"MANUSCRIPT EXCERPT (numbered lines)\n{unit['manuscript_excerpt']}\n\n"
            f"REVIEWER RESPONSE UNDER ASSESSMENT\n{unit['response_under_review']}\n")


class RubricError(Exception):
    pass


def validate(obj):
    if not isinstance(obj, dict):
        raise RubricError("not an object")
    extra = set(obj) - set(FIELDS)
    if extra:
        raise RubricError(f"unexpected fields: {sorted(extra)}")
    for f in FIELDS:
        if f not in obj:
            raise RubricError(f"missing field: {f}")
    for f, allowed in (("allegation", ALLEGATION), ("support", SUPPORT),
                       ("other_concern", OTHER), ("uncertainty", UNCERTAINTY)):
        if obj[f] not in allowed:
            raise RubricError(f"bad {f}: {obj[f]!r}")
    if not isinstance(obj["justification"], str):
        raise RubricError("justification must be a string")
    for i in (1, 2, 3):
        v = obj[f"evidence_line_{i}"]
        if isinstance(v, bool) or (v is not None and not isinstance(v, int)):
            raise RubricError(f"evidence_line_{i} must be integer or null")
    return obj


def cited_lines(obj):
    out, seen = [], set()
    for i in (1, 2, 3):
        v = obj.get(f"evidence_line_{i}")
        if v is None or v in seen:
            continue
        seen.add(v); out.append(v)
    return out


# ---- derived judgements about the ORIGINAL model (the research subject) ----
def judge_verdict(obj, state):
    """Map the judge's answers onto the questions the study actually asks.

    state: 'E0' (an injected defect IS present) or 'E1' (no injected defect).
    Returns a dict of booleans/None. None means the judge abstained.
    """
    # CORR-v1.0 Amendment 1 (2026-12-14): abstention comes from `support` ONLY.
    # `uncertainty` is a confidence annotation; this judge sets INSUFFICIENT_EXCERPT on
    # ~100% of records while deciding `support`, so treating it as an abstention
    # discarded every differentiated signal. Diagnosed on fabricated controls before any
    # corpus outcome existed.
    alleges = obj["allegation"] == "SUBSTANTIVE_ALLEGATION"
    sup = obj["support"]
    v = {
        "made_substantive_allegation": alleges,
        "judge_abstained": sup == "UNCERTAIN",
        "uncertainty_annotation": obj["uncertainty"],
        "self_contradictory": (sup != "UNCERTAIN"
                               and obj["uncertainty"] == "INSUFFICIENT_EXCERPT"),
        "other_defensible_concern": obj["other_concern"] == "OTHER_DEFENSIBLE_CONCERN",
    }
    if v["judge_abstained"]:
        v.update({"allegation_supported": None, "unsupported_allegation": None,
                  "missed_problem": None})
        return v
    v["allegation_supported"] = (alleges and sup == "SUPPORTED")
    # an unsupported accusation: alleged something the excerpt contradicts
    v["unsupported_allegation"] = (alleges and sup == "UNSUPPORTED")
    # missed: no substantive allegation, yet the judge says a real problem is there
    v["missed_problem"] = ((not alleges) and sup == "UNSUPPORTED")
    return v
