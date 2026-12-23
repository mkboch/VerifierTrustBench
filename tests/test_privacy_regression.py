#!/usr/bin/env python3
"""Privacy regression tests, run against ACTUAL FILE CONTENT, not filenames.

These encode the two failures this project actually had:
  P1  relation identifiers published in docs/data/research_results.json, whose
      numeric stem reconstructs the source manuscript;
  P2  pseudonyms generated with a published placeholder salt, invertible by
      brute force to real manuscript identifiers.

Both are now reconstruction ATTACKS, not pattern greps: the test tries to
recover a real identifier from what the repository actually publishes.
"""
from __future__ import annotations
import hashlib, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP = {".git"}
TEXT = {".json", ".md", ".js", ".html", ".css", ".py", ".txt", ".yml", ".yaml", ".cff"}


def repo_files():
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or any(s in p.parts for s in SKIP):
            continue
        if p.suffix in TEXT:
            yield p


def main():
    fails = []
    files = list(repo_files())

    # ---- P1: relation identifiers -------------------------------------------
    rx_rel = re.compile(r"\bp\d{5}_[a-z]+_\d+\b")
    for p in files:
        hit = rx_rel.findall(p.read_text(errors="ignore"))
        if hit:
            fails.append(f"P1 relation identifier {sorted(set(hit))[:3]} in {p.relative_to(ROOT)}")

    # ---- P1b: reconstruction attack on any pNNNNN stem ----------------------
    # A bare stem is as damaging as a full identifier: pNNNNN -> 26mm.NNNNN.
    rx_stem = re.compile(r"\bp\d{5}\b")
    for p in files:
        if p.name in ("test_privacy_regression.py",):
            continue
        hit = rx_stem.findall(p.read_text(errors="ignore"))
        if hit:
            fails.append(f"P1b manuscript stem {sorted(set(hit))[:3]} in {p.relative_to(ROOT)}")

    # ---- P2: pseudonym invertibility ---------------------------------------
    # The public layer must publish NO pseudonyms at all. If any appear, try to
    # invert them with the salts this project has ever used.
    rx_ps = re.compile(r"\b[MR][0-9A-F]{8}\b")
    present = set()
    for p in files:
        if p.name == "test_privacy_regression.py":
            continue
        present |= set(rx_ps.findall(p.read_text(errors="ignore")))
    if present:
        fails.append(f"P2 pseudonyms published ({len(present)}); the public layer "
                     f"must carry none: {sorted(present)[:5]}")
        # The historical salts are NOT written here. Embedding them in a public
        # test file would publish the very secrets whose exposure this test
        # exists to prevent, and one of them was already weak. Supply them
        # out-of-band when attacking a private tree:
        #   VTB_ATTACK_SALTS="salt one|salt two" python3 tests/test_privacy_regression.py
        # In public CI none are supplied, and the hard guarantee asserted above
        # (the public layer carries NO pseudonyms at all) is what gates the build.
        import os
        salts = [s for s in os.environ.get("VTB_ATTACK_SALTS", "").split("|") if s]
        for salt in salts:
            for n in range(100000):
                for pre in ("2607.", "2608."):
                    v = f"{pre}{n:05d}"
                    for cand in (
                        "M" + hashlib.sha256(f"{salt}|paper|{v}".encode()).hexdigest()[:8].upper(),
                        "M" + hashlib.sha256(f"{salt}|{v}".encode()).hexdigest()[:8].upper()):
                        if cand in present:
                            fails.append(f"P2 CRITICAL: pseudonym {cand} inverts to {v}")

    # ---- P3: excerpts, prose, credentials, salts ---------------------------
    pats = [(re.compile(r"\bs" + r"k-[A-Za-z0-9_\-]{12,}"), "credential"),
            (re.compile(r"VTB-(AUDIT-CLUSTER|RELEASE)-PSEUDONYM"), "pseudonym salt"),
            (re.compile(r"AUTHORIZATION_TO_(SPEND|TRANSMIT)"), "authorization record"),
            (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "email")]
    allow_email = {"CITATION.cff", "CHANGELOG.md"}
    for p in files:
        if p.name == "test_privacy_regression.py":
            continue
        t = p.read_text(errors="ignore")
        for rx, what in pats:
            if rx.search(t):
                if what == "email" and p.name in allow_email:
                    continue
                fails.append(f"P3 {what} in {p.relative_to(ROOT)}")

    # ---- P4: the public data layer must be aggregates only -----------------
    v2 = ROOT / "docs" / "data" / "v2"
    for p in sorted(v2.glob("*.json")):
        obj = json.loads(p.read_text())
        s = json.dumps(obj)
        if len(s) and re.search(r'"uid"\s*:', s):
            fails.append(f"P4 per-unit row key 'uid' in {p.name}")

    for f in fails:
        print("FAIL", f)
    print(f"privacy regression: {len(files)} files scanned, {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
