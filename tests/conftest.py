"""Keep the standalone gate scripts out of pytest's import-time collection.

Several gates in this directory are written as scripts: they do their work at
module level and call sys.exit. That is deliberate - they must be runnable with
nothing but a Python interpreter, by someone who has not installed pytest, which
is what level-1 reproduction promises. Importing such a file is the same as
running it, which breaks collection.

So pytest does not import them; tests/test_standalone_gates.py runs each one as
a subprocess instead, and a failure there is a failure here. Nothing is skipped.
"""
import pathlib

SCRIPT_GATES = [
    "test_schema.py",
    "test_cross_file.py",
    "test_claims.py",
    "test_prose_claims.py",
    "test_privacy_regression.py",
    "test_fixtures.py",
    "test_build_determinism.py",
    "test_sufficient_recompute.py",
    "test_reproduction_scripts.py",
    "test_generated_docs.py",
    "test_corpus_identifier_leak.py",
    "test_corrections.py",
    "test_contrast_direction.py",
]

collect_ignore = list(SCRIPT_GATES)
