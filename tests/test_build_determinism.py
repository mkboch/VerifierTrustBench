#!/usr/bin/env python3
"""The public data build must be byte-deterministic.

If the same sources produce different bytes, the checksums are meaningless and
a reviewer cannot tell a real change from noise. Skips cleanly when the
restricted sources are absent (e.g. on a CI runner).
"""
from __future__ import annotations
import hashlib, json, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "data" / "v2"


def main():
    import os
    src = json.loads((ROOT / "public_build" / "sources.json").read_text())
    root = os.environ.get(src["restricted_root_env"])
    restricted = pathlib.Path(root) if root else pathlib.Path("/nonexistent")
    if not restricted.exists():
        print("build determinism: SKIPPED (restricted sources not present)")
        return 0
    SCI = ROOT / "docs" / "science"
    GEN_DOCS = ["MODEL_REGISTRY.md", "REPRODUCTION_LEVELS.md"]

    def snap():
        out = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(D.glob("*.json"))}
        for n in GEN_DOCS:
            f = SCI / n
            if f.exists():
                out["science/" + n] = hashlib.sha256(f.read_bytes()).hexdigest()
        for n in ("README.md", "SCIENTIFIC_CLAIM_REGISTRY.md"):
            f = ROOT / n
            if f.exists():
                out[n] = hashlib.sha256(f.read_bytes()).hexdigest()
        return out

    before = snap()
    r = subprocess.run([sys.executable, "-I", "public_build/build_public_data.py"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print("FAIL build failed:", r.stdout[-400:], r.stderr[-400:])
        return 1
    subprocess.run([sys.executable, "-I", "public_build/build_claims.py"],
                   cwd=ROOT, capture_output=True)
    # The generated prose is part of the deterministic layer: a doc that was
    # hand-edited instead of rebuilt shows up here.
    rd = subprocess.run([sys.executable, "-I", "public_build/build_docs.py"],
                        cwd=ROOT, capture_output=True, text=True)
    if rd.returncode:
        print("FAIL doc build failed:", rd.stdout[-400:], rd.stderr[-400:])
        return 1
    after = snap()
    # Compare the union, so a file that appears or disappears is a failure too,
    # and so an asymmetric snapshot cannot report a phantom difference.
    fails = [k for k in sorted(set(before) | set(after))
             if before.get(k) != after.get(k)]
    for k in fails:
        print(f"FAIL non-deterministic output: {k}")
    print(f"build determinism: {len(before)} files, {len(fails)} differed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
