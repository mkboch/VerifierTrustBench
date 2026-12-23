"""Model identities must match the frozen registry, and the deployment must track main.

Two failure modes this repository has actually hit:

1. A public label described the first system as "Qwen3-VL-like". No frozen record supports
   that descriptor; the served checkpoint is a Qwen3.8-27B build. A wrong model name in a
   published dataset is a scientific error even when every outcome is correct.

2. The Pages workflow filtered on `docs/**`, so a commit touching only README or tests
   advanced main while the deployed revision stayed behind. The served bytes were right
   and the recorded revision was stale, with nothing signalling it.
"""
from __future__ import annotations
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: the canonical identities, as the frozen registries record them
CANONICAL = {
    "qwen38_27":   ("Qwen3.8-27B",     "cyankiwi/Qwen3.8-27B-AWQ-INT4"),
    "qwen36_27":   ("Qwen3.6-27B",     "QuantTrio/Qwen3.6-27B-AWQ"),
    "gemma4_12":   ("Gemma-4-12B",     "google/gemma-4-12B-it"),
    "granite42_30": ("Granite-4.2-30B", "ibm-granite/granite-4.2-30b"),
    "qwen3_8":     ("Qwen3-8B",        "Qwen/Qwen3-8B"),
}


@pytest.fixture(scope="module")
def cells():
    return json.loads((ROOT / "docs/data/fair_scoring_cells.json").read_text())


def test_published_labels_match_the_canonical_registry(cells):
    by_id = {s["id"]: s for s in cells["systems"]}
    for sid, (label, ckpt) in CANONICAL.items():
        assert sid in by_id, f"{sid} missing from the published systems list"
        assert by_id[sid]["label"] == label, (
            f"{sid} is published as {by_id[sid]['label']!r}, canonical is {label!r}")
        assert by_id[sid]["served_checkpoint"] == ckpt, (
            f"{sid} checkpoint is {by_id[sid]['served_checkpoint']!r}, canonical is {ckpt!r}")


def test_the_proprietary_system_is_identified_and_marked(cells):
    g = {s["id"]: s for s in cells["systems"]}["gpt-5.2"]
    assert g["proprietary"] is True
    assert "GPT-5.2" in g["label"]
    assert g["served_checkpoint"] == "gpt-5.2-2025-12-11"


def test_no_unsupported_model_descriptor_survives():
    """'Qwen3-VL' appears in no frozen record and must describe no system.

    Two places may still name it, and both must: CHANGELOG.md, which records the
    correction and has to quote what was wrong, and the generator comment explaining why
    the label was replaced. Everywhere else it is a live error.
    """
    allowed = {"CHANGELOG.md"}
    bad = []
    for f in ROOT.rglob("*"):
        if not f.is_file() or ".git" in f.parts or "__pycache__" in f.parts:
            continue
        if f.suffix not in {".json", ".md", ".py", ".js", ".html", ".csv", ".txt", ".yml"}:
            continue
        rel = f.relative_to(ROOT).as_posix()
        if rel in allowed:
            # the changelog must keep quoting it, so the correction stays auditable
            assert re.search(r"Qwen3-?VL", f.read_text(encoding="utf-8",
                                                       errors="replace"), re.I), (
                "the changelog no longer records the corrected label")
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        if re.search(r"Qwen3-?VL", t, re.I) and "no frozen record supports" not in t:
            bad.append(rel)
    assert bad == [], f"an unsupported model descriptor survives in: {bad}"


def test_the_generator_and_the_published_file_agree():
    """A label edited in one place and not the other is the bug this catches."""
    gen = (ROOT / "tools/build_fair_scoring_public.py").read_text()
    cells = json.loads((ROOT / "docs/data/fair_scoring_cells.json").read_text())
    for s in cells["systems"]:
        assert f'"{s["label"]}"' in gen, (
            f"published label {s['label']!r} is not in the generator")


# ------------------------------------------------------------ deployment sync


def test_pages_deploys_on_every_push_to_main():
    """No path filter: a README-only commit must still advance the deployed revision."""
    wf = (ROOT / ".github/workflows/pages.yml").read_text()
    on_block = wf.split("permissions:")[0]
    assert "paths:" not in on_block, (
        "the pages workflow filters by path again; a commit outside docs/ would leave the "
        "deployed revision stale")
    assert "workflow_dispatch" in on_block, "manual recovery dispatch was removed"


def test_the_verify_gate_is_still_required():
    """Deployment must stay gated on the verification job."""
    wf = (ROOT / ".github/workflows/pages.yml").read_text()
    assert re.search(r"build:\s*\n\s*needs:\s*verify", wf), "build no longer needs verify"
    assert re.search(r"deploy:\s*\n\s*needs:\s*build", wf), "deploy no longer needs build"
    for required in ("audit_public_release.py", "test_no_forbidden_content.py"):
        assert required in wf, f"the verify job no longer runs {required}"


def test_the_deployed_revision_is_stamped_for_external_checking():
    wf = (ROOT / ".github/workflows/pages.yml").read_text()
    assert "deployed_revision.json" in wf, "the deployed commit is no longer stamped"
    assert "GITHUB_SHA" in wf, "the stamp does not record the commit"
    ignore = (ROOT / ".gitignore").read_text()
    assert "docs/deployed_revision.json" in ignore, (
        "the generated stamp must not be committed")
