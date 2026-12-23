"""Run every standalone gate script under pytest, as a subprocess.

tests/conftest.py keeps these files out of pytest's import-time collection,
because they are scripts rather than importable modules. This file makes sure
that exclusion costs nothing: each one still runs, and still fails the suite
when it fails.
"""
from __future__ import annotations
import pathlib
import subprocess
import sys

import pytest

from conftest import SCRIPT_GATES

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent


@pytest.mark.parametrize("gate", SCRIPT_GATES)
def test_standalone_gate(gate):
    path = HERE / gate
    if not path.exists():
        pytest.skip(f"{gate} is not present")
    r = subprocess.run([sys.executable, "-I", str(path)],
                       cwd=ROOT, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, (
        f"{gate} failed\n--- stdout ---\n{r.stdout[-4000:]}\n"
        f"--- stderr ---\n{r.stderr[-2000:]}")


def test_every_script_gate_is_listed():
    """A new script gate must be registered, or it would be silently skipped."""
    listed = set(SCRIPT_GATES)
    missing = []
    for p in sorted(HERE.glob("test_*.py")):
        if p.name in listed or p.name == pathlib.Path(__file__).name:
            continue
        text = p.read_text(errors="replace")
        # A script gate is one that exits with a status at module scope.
        if "sys.exit(1 if fails else 0)" in text:
            missing.append(p.name)
    assert not missing, (
        f"these look like standalone script gates but are not in "
        f"conftest.SCRIPT_GATES: {missing}")
