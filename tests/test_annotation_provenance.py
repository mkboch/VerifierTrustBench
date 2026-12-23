# prose-audit-exempt: this file quotes banned phrases in order to forbid them
"""AI-session assessments must never again be presented as human judgements.

This repository described six language-model chat sessions as six human reviewers, and
built a measured scorer false-negative rate, human inter-rater reliability statistics and
a scorer-validity verdict on top of that description. The description was wrong and the
conclusions have been withdrawn.

These tests make the misstatement unrepeatable: the words cannot come back in public text,
the data file must declare what it is, and the withdrawn conclusions must stay withdrawn.
"""
from __future__ import annotations
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/data"

#: phrases that assert human provenance for the scorer assessments
HUMAN_CLAIMS = [
    "six human reviewers", "six reviewers", "six colleagues", "six named colleagues",
    "human reviewers rated", "human adjudication", "human inter-rater",
    "human validation", "human-validated", "human scorer audit", "human volunteers",
    "independent human", "six independent", "human annotation reliability",
    "proven human consensus", "human scorer-corrected",
]

#: files a reader meets; the changelog is exempt because it must quote the old claim
PUBLIC = ["README.md", "docs/index.html", "docs/assets/app.js",
          "docs/data/DATA_DICTIONARY.md", "docs/data/scorer_audit_items.json",
          "docs/data/fair_scoring_support.json", "docs/data/research_results.json",
          "docs/data/robustness.json"]


def read(rel):
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def flat(rel):
    """Whitespace-normalised, so a phrase that wraps across lines is still found."""
    return " ".join(read(rel).split())


@pytest.mark.parametrize("rel", PUBLIC)
def test_no_public_file_claims_human_annotation(rel):
    """The claim may appear only inside an explicit correction or negation."""
    low = flat(rel).lower()
    bad = []
    for phrase in HUMAN_CLAIMS:
        for m in re.finditer(re.escape(phrase), low):
            window = low[max(0, m.start() - 260):m.end() + 160]
            negated = any(w in window for w in (
                "not ", "never", "previously described", "was incorrect", "corrected",
                "withdrawn", "no longer", "rather than", "instead of", "wrong"))
            if not negated:
                bad.append(f"{phrase!r} @ {m.start()}")
    assert bad == [], f"{rel} asserts human annotation: {bad}"


def test_the_assessment_file_declares_what_it_is():
    d = json.loads(read("docs/data/scorer_audit_items.json"))
    assert "provenance" in d and "not_human_validation" in d
    prov = d["provenance"].lower()
    assert "chatgpt" in prov and "claude" in prov
    assert "not verified" in prov or "not_verified" in prov
    for key in ("targeted", "blind"):
        item = d["audits"][key]["items"][0]
        assert "n_sessions" in item, f"{key} items still use a reviewer field"
        assert "n_reviewers" not in item


def test_the_scorer_validity_verdict_stays_withdrawn():
    v = json.loads(read("docs/data/fair_scoring_support.json"))["scorer_audit"]["verdict"]
    assert v["status"] == "WITHDRAWN_2026_11_16"
    # the superseded conclusion is retained, not deleted
    assert "superseded_conclusion_retained_for_provenance" in v


def test_correction_scenarios_are_labelled_exploratory():
    sc = json.loads(read("docs/data/research_results.json"))["scorer_correction_scenarios"]
    assert sc["status"] == "EXPLORATORY_NOT_EMPIRICALLY_SUPPORTED"
    assert "PROVENANCE_CORRECTION_2026_11_16" in sc


def test_the_gold_label_exercise_is_verified_and_kept_distinct():
    """A genuine human exercise, and not to be confused with the AI scorer screens."""
    gl = json.loads(read("docs/data/research_results.json"))["gold_label_validation"]
    assert gl["status"] == "VERIFIED_HUMAN_VOLUNTEER_ASSESSMENT"
    assert gl["n_volunteers"] == 6
    assert (gl["assigned_judgments"], gl["completed_judgments"]) == (48, 47)
    assert (gl["agreement_overall"]["x"], gl["agreement_overall"]["n"]) == (43, 47)
    assert (gl["agreement_defective_items"]["x"],
            gl["agreement_defective_items"]["n"]) == (32, 36)
    assert (gl["agreement_control_items"]["x"],
            gl["agreement_control_items"]["n"]) == (11, 11)
    assert gl["false_alarms_on_controls"]["x"] == 0
    # it must say what it is NOT
    assert "distinct_from_the_scorer_assessments" in gl
    low = gl["scope_limit"].lower()
    assert "does not establish human performance" in low
    assert "independent experts" in low, "the scope limit must disclaim external expertise"
    # and the AI scorer screens must still be labelled AI
    sc = json.loads(read("docs/data/research_results.json"))["scorer_correction_scenarios"]
    assert sc["status"] == "EXPLORATORY_NOT_EMPIRICALLY_SUPPORTED"


def test_the_gold_label_counting_rule_is_documented():
    """Two participants share a reviewer code; counting by code would under-count."""
    gl = json.loads(read("docs/data/research_results.json"))["gold_label_validation"]
    v = gl["verification"].lower()
    assert "distinct submission identity" in v
    assert "r05" in v and "five" in v, (
        "the shared reviewer code and its effect must be stated")


def test_the_changelog_records_the_correction_with_its_date():
    cl = flat("CHANGELOG.md")
    assert "16 November 2026" in cl
    assert "Annotation provenance clarification" in cl
    low = cl.lower()
    assert "three chatgpt" in low and "three claude" in low
    assert "not human-participant annotations" in low
    # the original misstatement must be quoted, not erased
    assert "previously described" in low


def test_no_consent_or_irb_claim_survives_in_public_text():
    for rel in PUBLIC + ["CHANGELOG.md"]:
        low = read(rel).lower()
        for phrase in ("irb approval", "ethics approval", "consent form",
                       "informed consent", "institutional review board approved"):
            assert phrase not in low, f"{rel} claims {phrase!r}"


def test_raw_assessment_counts_were_not_altered_by_the_correction():
    """Relabelling must not change an outcome."""
    d = json.loads(read("docs/data/scorer_audit_items.json"))
    t, b = d["audits"]["targeted"], d["audits"]["blind"]
    assert (t["n_items"], t["total_judgments"]) == (30, 180)
    assert (b["n_items"], b["total_judgments"]) == (60, 360)
    LV = ["Yes", "Partially", "No", "Ambiguous / Cannot determine"]
    tot = {k: sum(i["counts"][k] for i in t["items"]) for k in LV}
    assert tot == {"Yes": 41, "Partially": 11, "No": 124,
                   "Ambiguous / Cannot determine": 4}


def test_no_individual_participant_submission_is_published():
    """The gold-label exercise's individual submissions must never be released.

    Structural, not name-based: a published file must not carry a per-person axis, a
    per-response timestamp, a confidence rating or free-text explanation keyed to an
    individual. The README must also say so, so the claim and the fact stay aligned.
    """
    import csv as _csv
    bad = []
    for f in sorted((ROOT / "docs/data").glob("*")):
        if f.suffix not in {".json", ".csv"}:
            continue
        raw = f.read_text(encoding="utf-8", errors="replace")
        for pat, why in (
                (r'"(reviewer|participant|respondent)_?\d', "per-person key"),
                (r"Reviewer_\d", "reviewer label"),
                (r'"(submitted_at|started_at|completed_at)"', "per-response timestamp"),
                (r'"confidence"\s*:\s*\d', "individual confidence rating"),
                (r'"notes"\s*:\s*"[^"]{20,}', "free-text response")):
            if re.search(pat, raw, re.I):
                bad.append(f"{f.name}: {why}")
    assert bad == [], f"identifiable participant data in published files: {bad}"
    readme = flat("README.md").lower()
    assert "individual submission from the gold-label validation exercise" in readme, (
        "the README no longer declares the gold-label submissions withheld")


def test_staged_module_terminology_is_explained_not_rewritten():
    """Frozen staged modules keep their original wording; the README explains it.

    Two scorer-screen modules under src/ say "Reviewer 1..6" and "reviewer anonymity".
    Those labels denote AI chat sessions. The modules are byte-identical copies of what
    ran and must not be edited to fix vocabulary, so the explanation lives where a reader
    meets it instead.
    """
    readme = flat("README.md")
    assert "Terminology inside staged research modules" in readme
    low = readme.lower()
    assert "reviewer 1..6" in low
    assert "six ai chat sessions" in low
    assert "not human reviewers" in low
