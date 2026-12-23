#!/usr/bin/env python3
"""Run every gate the public release must pass.

    python3 tests/run_all.py [--with-browser] [--with-node]

Browser and node gates are optional only because they need extra runtimes; CI
runs all of them.
"""
from __future__ import annotations
import argparse, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PY_GATES = ["tests/test_schema.py", "tests/test_cross_file.py",
            "tests/test_claims.py", "tests/test_privacy_regression.py",
            "tests/test_fixtures.py", "tests/test_prose_claims.py",
            "tests/test_build_determinism.py",
            "tests/test_sufficient_recompute.py",
            "tests/test_reproduction_scripts.py",
            "tests/test_generated_docs.py",
            "tests/test_corpus_identifier_leak.py",
            "tests/test_corrections.py",
            "tests/test_contrast_direction.py"]


def run(cmd, label):
    print(f"\n=== {label} ===", flush=True)
    r = subprocess.run(cmd, cwd=ROOT)
    return r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-browser", action="store_true")
    ap.add_argument("--with-node", action="store_true")
    a = ap.parse_args()
    failed = []
    for g in PY_GATES:
        if not (ROOT / g).exists():
            print(f"skip (absent): {g}"); continue
        if run([sys.executable, "-I", g], g):
            failed.append(g)
    if a.with_node:
        if run(["node", "tests/test_browser_recompute.js"],
               "browser recomputation vs published data"):
            failed.append("browser recompute")
        if run(["node", "tests/test_js_python_parity.js"], "js/python parity"):
            failed.append("js parity")
    if a.with_browser:
        if run([sys.executable, "tests/browser/test_playground.py"], "browser"):
            failed.append("browser")
    print("\n" + "=" * 52)
    if failed:
        print("FAILED GATES:", ", ".join(failed))
        return 1
    print("ALL GATES PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
