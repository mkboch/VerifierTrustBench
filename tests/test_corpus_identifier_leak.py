#!/usr/bin/env python3
"""No HELD-OUT manuscript may be identifiable from the public tree.

A generic "does this look like an arXiv id" grep is not enough, and relying on
one is how four relation identifiers stayed published for forty-seven days. The
tree legitimately contains identifiers from the Experiment 2B DEVELOPMENT
cohort, which was explicitly excluded from the benchmark; a pattern scan cannot
tell those apart from the held-out set.

This gate checks against the actual corpus. It needs the restricted records, so
it skips without them - but the maintainer must run it before any publication,
and CI cannot substitute for it.

Run: VTB_RESTRICTED_ROOT=... VTB_LEDGER_PATH=... python3 -I tests/test_corpus_identifier_leak.py
"""
from __future__ import annotations
import csv, json, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def corpus_ids():
    root = os.environ.get("VTB_RESTRICTED_ROOT")
    ledger = os.environ.get("VTB_LEDGER_PATH")
    ids = set()
    if root:
        f = pathlib.Path(root) / "analysis" / "sa_frame.csv"
        if f.exists():
            with open(f) as fh:
                ids |= {r["paper"] for r in csv.DictReader(fh) if r.get("paper")}
    if ledger and pathlib.Path(ledger).exists():
        d = json.loads(pathlib.Path(ledger).read_text())
        ids |= {str(c["paper"]) for c in d.get("cases", []) if c.get("paper")}
    return {i for i in ids if i}


def main():
    ids = corpus_ids()
    if not ids:
        print("corpus identifier leak: SKIPPED (restricted records not present). "
              "Run this with VTB_RESTRICTED_ROOT and VTB_LEDGER_PATH set before "
              "publishing.")
        return 0

    # Both the full identifier and the pNNNNN stem the relation ids are built
    # from. The stem alone reconstructs the manuscript, which is how the
    # previous exposure worked.
    stems = {"p" + i.split(".")[1] for i in ids if "." in i}
    patterns = {i: re.compile(r"(?<![0-9.])" + re.escape(i) + r"(?![0-9])")
                for i in ids}
    # NOT \b after the stem. "_" is a word character, so \b does not break
    # between a stem and the "_claim_04" suffix that follows it in a relation
    # identifier - a word-boundary scan silently misses every one of them,
    # which is exactly how the previously published identifiers evaded
    # detection. The boundary here is "not another digit" instead.
    #
    # No real identifier appears anywhere in this file, deliberately: a gate
    # that names what it forbids republishes it.
    patterns.update({s: re.compile(r"(?<![A-Za-z0-9])" + re.escape(s) + r"(?![0-9])")
                     for s in stems})

    findings, scanned = [], 0
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or SKIP_DIRS & set(p.relative_to(ROOT).parts):
            continue
        try:
            t = p.read_text(errors="replace")
        except OSError:
            continue
        scanned += 1
        rel = p.relative_to(ROOT).as_posix()
        for token, rx in patterns.items():
            if rx.search(t):
                findings.append(f"{rel}: contains held-out identifier {token!r}")

    print(f"corpus identifier leak: {scanned} files scanned against "
          f"{len(ids)} manuscripts and {len(stems)} stems, "
          f"{len(findings)} findings")
    for f in findings[:30]:
        print("  LEAK", f)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
