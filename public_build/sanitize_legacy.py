#!/usr/bin/env python3
"""Remove reconstructable relation identifiers from the legacy public data file.

Four relation identifiers were exposed at HEAD. They are deliberately NOT
named in this file: a remediation script that quotes the identifiers it removes
would republish them. They are listed only in the restricted audit record.
Relation identifiers encode their source manuscript in the numeric stem, so
publishing one reconstructs a corpus manuscript.

What is removed: the identifiers.
What is PRESERVED: every count, every refusal, every technical failure and every
reason. Negative and failure findings are part of the record and are not dropped
along with the identifier -- they are re-expressed as counts by reason.

Idempotent: running it twice is a no-op.
"""
from __future__ import annotations
import collections, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "data" / "research_results.json"
RX = re.compile(r"\bp\d{5}_[a-z]+_\d+\b")


def main():
    d = json.loads(TARGET.read_text())
    changed = []

    fr = d.get("frontier", {}).get("anthropic", {})
    cov = fr.get("finding_list_rungs", {}).get("coverage", {})
    for rung, block in cov.items():
        dup = block.get("duplicated_relations")
        if isinstance(dup, list) and any(RX.search(str(x)) for x in dup):
            block["n_duplicated_relations"] = len(dup)
            block["duplicated_relations"] = "REDACTED_IDENTIFIERS"
            block["redaction_note"] = (
                "Relation identifiers encode their source manuscript and are "
                "restricted. The count is published; the identities are not.")
            changed.append(f"frontier.anthropic...{rung}.duplicated_relations")

    rec = fr.get("reconciliation", {}).get("the_missing_3", {})
    det = rec.get("detail")
    if isinstance(det, list) and any(RX.search(str(x)) for x in det):
        reasons = collections.Counter()
        for item in det:
            _, _, why = str(item).partition(":")
            reasons[why.strip() or "UNSPECIFIED"] += 1
        rec["detail"] = "REDACTED_IDENTIFIERS"
        rec["n_missing"] = len(det)
        rec["missing_by_reason"] = dict(sorted(reasons.items()))
        rec["redaction_note"] = (
            "The three missing responses are preserved here by REASON. Their "
            "relation identifiers are restricted because the identifier stem "
            "reconstructs the source manuscript. Refusals and technical "
            "failures are retained, not discarded.")
        changed.append("frontier.anthropic.reconciliation.the_missing_3.detail")

    d.setdefault("_redaction", {})
    d["_redaction"] = {
        "applied": "2026-12-22",
        "why": ("Four relation identifiers were publicly exposed from 2026-11-05. "
                "Their numeric stem reconstructs the source arXiv manuscript."),
        "what_was_removed": "relation identifiers only",
        "what_was_preserved": "all counts, refusals, technical failures and reasons",
        "history_note": ("Removing these from the current tree does NOT erase the "
                         "historical exposure: the identifiers remain in published "
                         "Git history and in any existing clone or fork. See "
                         "PUBLIC_HISTORY_REMEDIATION_PLAN.md."),
        "superseded_by": "docs/data/v2/ (generated; carries no identifiers at all)",
    }

    leftover = sorted(set(RX.findall(json.dumps(d))))
    if leftover:
        print("REFUSING: identifiers still present:", leftover)
        return 2
    TARGET.write_text(json.dumps(d, indent=1, sort_keys=False) + "\n")
    print(f"sanitised {TARGET.name}: {len(changed)} site(s)" if changed
          else f"{TARGET.name} already clean (idempotent)")
    for c in changed:
        print("   ", c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
