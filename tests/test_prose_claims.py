#!/usr/bin/env python3
"""Audit prose against the claim registry.

Task: every sentence in the README, the documentation and the playground must
be consistent with docs/data/v2/claims.json. A full natural-language audit is
not mechanisable, but each WITHDRAWN or CORRECTED claim has a characteristic
phrasing, and those are mechanisable. This test bans them.

Each rule cites the claim it enforces, so a failure tells you which scientific
claim the prose violated.
"""
from __future__ import annotations
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEXT_DIRS = ["docs", "reproducibility", "public_build", "tests", "."]
EXTS = {".md", ".html", ".js", ".json", ".cff", ".yml", ".py"}
OPT_OUT = "prose-audit-exempt: this file quotes banned phrases in "\
          "order to forbid them"
# Files that legitimately discuss the withdrawn wording in order to withdraw it.
ALLOW = {"tests/test_prose_claims.py", "docs/data/v2/claims.json",
         "public_build/build_claims.py", "CHANGELOG.md",
         "docs/science/SCIENTIFIC_LIMITATIONS.md",
         "FINAL_REPOSITORY_AUDIT.md", "FINAL_PLAYGROUND_AUDIT.md",
         "SCIENTIFIC_CLAIM_REGISTRY.md", "PUBLIC_RELEASE_PRIVACY_AUDIT.md",
         "RELEASE_READINESS.md", "PUBLIC_HISTORY_REMEDIATION_PLAN.md"}

RULES = [
    # (claim id, regex, why it is banned)
    ("C-301", r"chance\s+(floor|level)\s*(of|is|:|≈|~|about)?\s*(approximately\s*)?0?\.?25|25%\s+chance\s+floor",
     "the 25% chance floor is withdrawn; the comparator is the best constant strategy (0.444)"),
    ("C-303", r"judge\s+(choice|effects?|identity)\s+(dominat|matters more|moves the measured level more|outweigh)",
     "judge effects do NOT dominate verifier effects"),
    ("C-304", r"(ranking|ordering)\s+is\s+(fully\s+)?invariant|identical\s+ranking\s+across\s+all\s+judges(?!\s+as\s+point)",
     "ranking agreement is point-estimate agreement; the top pair is not separated"),
    ("C-003", r"every\s+adjacent\s+(model\s+)?pair\s+is\s+statistically\s+separated",
     "not true under the AI-judge endpoint for four of five judges"),
    ("C-101L", r"human\s+(ground\s+truth|validation)\s+(by|from|using)\s+(the\s+)?(AI|judge|model)|"
               r"(AI|LLM|frontier|local)\s+judges?\s+(as|are|is|provide[sd]?)\s+(a\s+)?human\s+ground\s+truth",
     "no AI judge is human ground truth"),
    ("C-102L", r"generali[sz](e|es|ation)\s+to\s+unseen\s+(manuscripts|papers)|"
               r"E1\s+(demonstrates|establishes|shows)\s+generali[sz]ation",
     "E1 is replication on unused relations, not generalization to unseen manuscripts"),
    ("C-103", r"(universal|complete|full)\s+determinism|zero\s+execution\s+variance|"
              r"fully\s+deterministic\s+execution",
     "the repeatability result is scope-limited to one tested configuration"),
    ("C-201", r"Experiment\s+A\s+(isolates|isolated|establishes|demonstrates)\s+"
              r"(the\s+)?(response\s+)?format",
     "Experiment A is confounded and does not isolate response format"),
    ("C-105", r"certified\s+(as\s+)?scientifically\s+correct|verified\s+sound|"
              r"proven\s+correct\s+by\s+the\s+checker",
     "absence of an injected defect is not certified scientific correctness"),
    ("C-106", r"(establishes|proves|demonstrates)\s+(the\s+)?absence\s+of\s+judge\s+bias|"
              r"unbiased\s+judges?|bias-free\s+(judge|evaluation)",
     "developer independence does not establish absence of judge bias"),
    ("C-109", r"complete\s+raw[- ]record\s+reproduction|reproduce\s+(all|every)\s+raw\s+record",
     "the repository publishes aggregates only"),
    ("INTERFACE", r"(robust|clear|established|significant)\s+discrimination\s+advantage",
     "no discrimination advantage is established for either response interface"),
    ("DOI", r"\bdoi:\s*10\.\d{4,}|https?://doi\.org/10\.\d{4,}",
     "no publication DOI exists; fabricating one is prohibited"),
    ("ETHICS", r"(IRB|ethics)\s+(approv|determination\s+of\s+exempt|exempt\s+status\s+granted)",
     "no ethics determination has been made"),
    ("ACCEPT", r"accepted\s+(for\s+publication|at\s+Nature|by\s+Nature)|in\s+press\s+at",
     "no journal acceptance exists"),
]


def files():
    seen = set()
    for d in TEXT_DIRS:
        base = ROOT / d
        for p in sorted(base.rglob("*") if d != "." else base.glob("*")):
            if not p.is_file() or p.suffix not in EXTS:
                continue
            if ".git" in p.parts or "node_modules" in p.parts:
                continue
            if p in seen:
                continue
            # A gate whose JOB is to forbid a phrase must be allowed to contain
            # it. Such a file opts out by saying so explicitly, so the exemption
            # is visible in the file itself rather than hidden in a list here.
            try:
                if OPT_OUT in p.read_text(errors="replace"):
                    continue
            except OSError:
                pass
            seen.add(p)
            yield p


# A banned phrase is only a violation when ASSERTED. The corrected documents
# must be free to say "this is NOT universal determinism" -- that sentence is
# the correction, not the error. A match is therefore cleared when the
# immediately preceding text negates or disclaims it.
NEG = re.compile(
    r"(?:\bnot\b|\bNOT\b|\bnever\b|\bno\b|\bn't\b|\bwithout\b|\bavoid\b|"
    r"\bwithdrawn\b|\bdoes not\b|\bis not\b|\bcannot\b|\bmust not\b|"
    r"\bshould not\b|\bdo not\b|\brather than\b|\binstead of\b|"
    r"\bnothing\b|\bnone\b|\bneither\b|\bnor\b|\bfails? to\b|\bunable\b|"
    r"\bdenies?\b|\bdisclaim\w*\b|\bmisread\b|\bmistaken\b|\berror\b|"
    r"\bcannot be\b|\bis NOT\b|\bare not\b|\bwas not\b|\bwere not\b|"
    r"\bfalse\b|\bincorrect\b|\bprohibited\b)", re.I)
WINDOW = 190


def negated(text, start):
    """True when the match sits inside a disclaimer."""
    return bool(NEG.search(text[max(0, start - WINDOW):start]))


def main():
    reg = json.loads((ROOT / "docs/data/v2/claims.json").read_text())
    known = {c["id"] for c in reg["claims"]}
    fails = []
    scanned = 0
    for p in files():
        rel = str(p.relative_to(ROOT))
        if rel in ALLOW:
            continue
        scanned += 1
        t = p.read_text(errors="ignore")
        for cid, rx, why in RULES:
            for m in re.finditer(rx, t, re.I):
                if negated(t, m.start()):
                    continue
                line = t[:m.start()].count("\n") + 1
                fails.append(f"{rel}:{line} asserts {cid}: {why}\n"
                             f"      matched: {m.group(0)!r}")
                break
    # every rule must cite a real claim (or be a policy rule)
    for cid, _, _ in RULES:
        if cid not in known and cid not in {"INTERFACE", "DOI", "ETHICS", "ACCEPT"}:
            fails.append(f"RULES references unknown claim id {cid}")

    for f in fails:
        print("FAIL", f)
    print(f"prose audit: {scanned} files scanned against {len(RULES)} rules, "
          f"{len(fails)} violations")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
