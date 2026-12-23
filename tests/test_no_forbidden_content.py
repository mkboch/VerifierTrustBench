"""Release guards, run in CI on every push. These duplicate scripts/audit_public_release.py
deliberately: the audit is the gate a human runs before publishing, and these are the gate that
stops a prohibited file being merged in the first place."""
from __future__ import annotations
import pathlib
import json
import re
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
AUDIT = ROOT / "scripts/audit_public_release.py"


def repo_files() -> list[pathlib.Path]:
    """Every file this repository would publish: tracked AND untracked-but-not-ignored.

    These guards used to enumerate tracked files only. A file added but not yet committed
    was therefore invisible to them, so the suite passed locally and failed in CI on the
    first commit -- which happened three times. Including untracked, non-ignored files
    makes a new file visible to the guards the moment it exists, which is when the author
    can still act on it.
    """
    try:
        tracked = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z"],
            capture_output=True, text=True, check=True).stdout
        # --others --exclude-standard: present, not tracked, not ignored
        untracked = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z", "--others", "--exclude-standard"],
            capture_output=True, text=True, check=True).stdout
        names = [n for n in (tracked + untracked).split("\0") if n]
        if names:
            return sorted({ROOT / n for n in names})
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return [p for p in ROOT.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts]


FILES = repo_files()
TEXT = [f for f in FILES if f.suffix in
        {".py", ".js", ".html", ".css", ".md", ".json", ".txt", ".toml", ".yml", ".yaml", ".sh"}]


#: files that necessarily contain the very strings they forbid, and so are not scanned
GUARDS = {AUDIT.resolve(), pathlib.Path(__file__).resolve()}


def scannable() -> list[pathlib.Path]:
    return [f for f in TEXT if f.resolve() not in GUARDS]


def read(f: pathlib.Path) -> str:
    return f.read_text(encoding="utf-8", errors="replace")


def test_the_audit_script_passes():
    r = subprocess.run(["python3", str(AUDIT), "--quiet"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, f"audit failed:\n{r.stdout}\n{r.stderr}"


def test_no_generated_figures_are_tracked():
    bad = [f.relative_to(ROOT).as_posix() for f in FILES
           if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".svg", ".pdf", ".eps"}]
    assert bad == [], f"image or PDF files are tracked: {bad}"


def test_no_manuscript_sources_are_tracked():
    """The paper itself, and the source papers, must stay out of the repository.

    Matching any filename containing "manuscript" would now be wrong: the release ships a
    manuscript RESULTS INDEX and a manuscript TARGETS file, which are metadata about
    reported values, not manuscript text. Match the document formats and the paper
    sources instead.
    """
    doc_suffixes = {".tex", ".bib", ".docx", ".pdf"}
    # Two tracked files are named after the manuscript but contain no manuscript text:
    # an index of reported values to their frozen records, and the comparison targets.
    # They are listed explicitly so the guard stays strict for everything else.
    metadata_about_the_manuscript = {
        "docs/data/manuscript_results_index.json",
        "docs/data/robustness.json",
        "reproducibility/manuscript_targets.json",
        "reproducibility/manuscript_targets_archive.json",
    }
    bad = []
    for f in FILES:
        rel = f.relative_to(ROOT).as_posix()
        if rel in metadata_about_the_manuscript:
            continue
        if f.suffix.lower() in doc_suffixes or "manuscript" in f.name.lower():
            bad.append(rel)
    assert bad == [], f"manuscript material is tracked: {bad}"


def test_no_raw_generation_records_are_tracked():
    """.jsonl is the shape raw model generations take, so it is banned.

    The only exception is a SYNTHETIC fixture: a file no model produced, which
    exists so the pipeline can be exercised without the restricted corpus. The
    exception is verified record by record, not granted by path - every line
    must declare itself synthetic and must carry no model-output field.
    """
    GENERATION_FIELDS = {"response", "completion", "output_text", "judgment",
                         "raw", "generation", "model_output", "choices"}
    bad = []
    for f in FILES:
        if f.suffix != ".jsonl":
            continue
        rel = f.relative_to(ROOT).as_posix()
        lines = [l for l in f.read_text().splitlines() if l.strip()]
        if not lines:
            bad.append(f"{rel}: empty")
            continue
        for i, l in enumerate(lines, 1):
            try:
                r = json.loads(l)
            except json.JSONDecodeError as e:
                bad.append(f"{rel}: line {i} is not JSON ({e})"); break
            if r.get("synthetic") is not True:
                bad.append(f"{rel}: line {i} does not declare synthetic: true"); break
            if "SYNTHETIC" not in str(r.get("provenance", "")).upper():
                bad.append(f"{rel}: line {i} has no synthetic provenance"); break
            overlap = GENERATION_FIELDS & set(r)
            if overlap:
                bad.append(f"{rel}: line {i} carries {sorted(overlap)}"); break
    assert bad == [], f"raw record files are tracked: {bad}"


def test_the_only_tracked_data_files_are_the_documented_ones():
    """Every JSON the release ships is on this list, by path.

    The release now publishes outcome data on purpose. The guard that matters is that
    nothing ships which has not been reviewed and documented, so a new data file cannot
    appear without this list and the data dictionary being updated too.
    """
    allowed = {
        # released outcome data -- documented in docs/data/DATA_DICTIONARY.md
        "docs/data/fair_scoring_cells.json",
        "docs/data/fair_scoring_support.json",
        "docs/data/public_sufficient_statistics.json",
        "docs/data/research_results.json",
        "docs/data/scorer_audit_items.json",
        "docs/data/manuscript_results_index.json",
        "docs/data/robustness.json",
        # fabricated demo input, declares itself synthetic
        "docs/data/synthetic_demo_cells.json",
        # comparison targets, read only by the reconciliation
        "reproducibility/manuscript_targets.json",
        # the superseded draft's targets and the ten resolved discrepancies, archival
        "reproducibility/manuscript_targets_archive.json",
        # method configuration, not outcomes
        "configs/models.json", "prompts/questions.json",
        # --- v2 generated public layer (2026-12-22) ------------------------
        # Aggregates only, produced by public_build/ and documented in
        # docs/science/DATA_DICTIONARY.md. Each is schema-validated, checksummed
        # in MANIFEST.json and scanned by tests/test_privacy_regression.py.
        "docs/data/v2/benchmark.json",
        "docs/data/v2/verifiers.json",
        "docs/data/v2/judges.json",
        "docs/data/v2/calibration.json",
        "docs/data/v2/independence.json",
        "docs/data/v2/experiments.json",
        "docs/data/v2/reproducibility.json",
        "docs/data/v2/claims.json",
        "docs/data/v2/MANIFEST.json",
        # Committed as an explicit NULL placeholder so a fresh clone does not
        # 404 on it; the Pages workflow overwrites it at deploy time.
        "docs/deployed_revision.json",

        # added in 1.0.0: cluster-level counts (no row, no identifier, no
        # pseudonym), statistic definitions, the model registry and the
        # reasoning experiment
        "docs/data/v2/sufficient.json",
        "docs/data/v2/formulas.json",
        "docs/data/v2/models.json",
        "docs/data/v2/reasoning.json",
        # build configuration and schema, not outcomes
        "public_build/sources.json", "public_build/schema/v2.json",
        # fabricated test fixtures; both declare SYNTHETIC: true
        "tests/fixtures/verifiers_synthetic.json",
        "tests/fixtures/edge_cases.json",
    }
    jsons = {f.relative_to(ROOT).as_posix() for f in FILES if f.suffix == ".json"}
    assert jsons <= allowed, f"undocumented JSON data: {sorted(jsons - allowed)}"


def test_every_released_data_file_is_in_the_data_dictionary():
    """A data file nobody documented is a data file nobody reviewed."""
    dd = (ROOT / "docs/data/DATA_DICTIONARY.md")
    assert dd.exists(), "docs/data/DATA_DICTIONARY.md is missing"
    text = dd.read_text()
    missing = [f.name for f in (ROOT / "docs/data").glob("*.json")
               if f.name not in text]
    assert missing == [], f"released data files are undocumented: {missing}"


# Frozen PRIVATE records that must never be copied into the public tree verbatim. The
# release ships DERIVED, de-identified files built from these by tools/; the originals
# carry manuscript text, model output and reviewer-level judgements. Named individually so
# that copying one in by accident fails loudly.
FORBIDDEN_RESULT_NAMES = {
    "STATISTICAL_RECHECK.csv", "FAIR_LADDER_METRICS.json", "SCORER_SENSITIVITY.json",
    "RT_AUDIT_RESULTS.json", "ANTHROPIC_ACCOUNTING.json", "MISS_ANATOMY.json",
    "BLIND_SCORER_AUDIT_ITEMS.json", "RELATION_TARGETED_AUDIT_SAMPLE.json",
    "FINAL_NUMBERS.json", "FINAL_PROVENANCE_MAP.json", "NATURAL_ERROR_LEDGER.json",
}


def test_no_private_frozen_record_is_tracked():
    bad = [f.relative_to(ROOT).as_posix() for f in FILES
           if f.name in FORBIDDEN_RESULT_NAMES]
    assert bad == [], f"private frozen records are tracked verbatim: {bad}"


def test_no_study_value_is_hard_coded_in_page_or_analysis_code():
    """The release publishes the study's results as DATA. That makes it more important,
    not less, that no analysis path can produce them without computing them.

    A value typed into the page scripts or into an estimator would make the site look
    reproducible while being a lookup table. Tests may assert these values -- that is what
    a test is for -- and reproducibility/manuscript_targets.json declares them openly as
    comparison targets, which is why those are excluded.

    The strings are assembled from fragments so this file does not itself trip the scan.
    """
    values = ["12" + ".752", "12" + ".8 pp", "+0" + ".460", "-0" + ".733",
              "\u2212" + "0.733", "29" + ".87", "13" + ".14", "394/" + "909",
              "95/" + "909", "15" + ".44", "70" + ".7", "79" + ".1"]
    # Where a hard-coded result would actually be a lie about reproduction.
    guarded = ("docs/assets/", "src/analysis/", "reproducibility/estimators.py",
               "reproducibility/bootstrap.py", "reproducibility/contrasts.py",
               "reproducibility/data.py")
    bad = []
    for f in scannable():
        rel = f.relative_to(ROOT).as_posix()
        if not rel.startswith(guarded):
            continue
        t = read(f)
        for v in values:
            if v in t:
                bad.append(f"{rel}: {v!r}")
    assert bad == [], (
        f"a study result value is hard-coded where it must be computed: {bad}")


def test_the_targets_file_is_never_read_by_an_analysis_module():
    """manuscript_targets.json is for comparison only. If an estimator read it, the
    reconciliation would be checking the targets against themselves."""
    for name in ("estimators.py", "bootstrap.py", "contrasts.py", "data.py"):
        f = ROOT / "reproducibility" / name
        if f.exists():
            assert "manuscript_targets" not in read(f), (
                f"reproducibility/{name} reads the manuscript targets file")


def test_the_shipped_fixture_is_marked_synthetic():
    f = ROOT / "docs/data/synthetic_demo_cells.json"
    if not f.exists():
        return
    doc = json.loads(f.read_text())
    assert doc.get("synthetic") is True
    assert "warning" in doc


def test_no_manuscript_identifier_reaches_the_published_data():
    for f in (ROOT / "docs/data").glob("*.json"):
        assert not re.search(r"\b\d{4}\.\d{4,5}\b", f.read_text()), \
            f"{f.name} contains something shaped like an arXiv identifier"


def test_no_personal_paths_or_hostnames():
    """Patterns are assembled at runtime so that this file does not itself contain a
    personal path -- the public repository must not ship one anywhere, tests included."""
    user = "manik" + "m"
    bad = []
    for f in scannable():
        t = read(f)
        for pat in (rf"/home/{user}", rf"/scratch/{user}", r"\bax" + r"is[12]\b"):
            if re.search(pat, t):
                bad.append(f"{f.relative_to(ROOT).as_posix()}: {pat}")
    assert bad == [], bad


def test_no_credentials():
    pats = [r"ghp_[A-Za-z0-9]{36}", r"github_pat_[A-Za-z0-9_]{22,}", r"gho_[A-Za-z0-9]{36}",
            r"\bsk-[A-Za-z0-9]{20,}", r"\bhf_[A-Za-z0-9]{30,}", r"\bAKIA[0-9A-Z]{16}\b",
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----"]
    bad = []
    for f in scannable():
        t = read(f)
        bad += [f"{f.relative_to(ROOT).as_posix()}: {p}" for p in pats if re.search(p, t)]
    assert bad == [], bad


def test_no_human_study_material():
    """Not a single trace of the human validation: no names, no slots, no per-judgment fields."""
    terms = ["raw" + "_submissions", "human" + "_summary", "reviewer" + "_matrix",
             "gold" + "_reference", "PARTICIPANT" + "_INSTRUCTIONS", "phase" + "6"]
    bad = []
    for f in scannable():
        t = read(f).lower()
        bad += [f"{f.relative_to(ROOT).as_posix()}: {term}" for term in terms if term.lower() in t]
    assert bad == [], bad


def test_no_email_addresses():
    rx = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    bad = []
    for f in scannable():
        for m in rx.finditer(read(f)):
            bad.append(f"{f.relative_to(ROOT).as_posix()}: {m.group(0)}")
    assert bad == [], bad


def test_repository_stays_small():
    total = sum(f.stat().st_size for f in FILES)
    assert total < 8 * 1024 * 1024, f"repository is {total/1024/1024:.1f} MB"


def test_no_file_is_unexpectedly_large():
    big = [(f.relative_to(ROOT).as_posix(), f.stat().st_size) for f in FILES
           if f.stat().st_size > 512 * 1024]
    assert big == [], f"oversized files: {big}"


def test_the_guards_see_untracked_files_too():
    """A new file must be visible to these guards before it is committed.

    Enumerating tracked files only made every guard blind to a file that had been added
    but not yet committed: the suite passed locally and failed in CI on the first commit.
    This asserts the enumeration includes untracked, non-ignored files, so the guards fire
    while the author can still act on them.
    """
    probe = ROOT / "docs/data/_guard_probe_tmp.json"
    probe.write_text("{}")
    try:
        seen = {f.relative_to(ROOT).as_posix() for f in repo_files()}
        assert "docs/data/_guard_probe_tmp.json" in seen, (
            "repo_files() cannot see an untracked file; the guards are blind until commit")
    finally:
        probe.unlink()
    # and an ignored file must NOT be treated as publishable
    ignored = ROOT / "reproduction_output"
    ignored.mkdir(exist_ok=True)
    p = ignored / "scratch.json"
    p.write_text("{}")
    try:
        seen = {f.relative_to(ROOT).as_posix() for f in repo_files()}
        assert "reproduction_output/scratch.json" not in seen, (
            "an ignored build artifact is being treated as a published file")
    finally:
        p.unlink()
        try:
            ignored.rmdir()
        except OSError:
            pass


def test_public_prose_reads_as_a_standalone_study():
    """User-facing text must not read as a revision of an earlier paper.

    The repository documents genuine corrections in CHANGELOG.md, which is where
    provenance belongs. What it must not do is narrate the project's drafting history in
    its ordinary prose, because a reader arriving at the repository is reading about the
    study, not about its production.
    """
    banned = ["corrected manuscript", "superseded draft", "reviewer response",
              "rebuttal", "resubmission", "earlier draft", "post-review",
              "the refined analysis", "previous manuscript", "previous draft",
              "updated draft", "production manuscript"]
    # CHANGELOG.md is the sanctioned place for correction history; directory names are
    # kept for reproducibility and are described, not narrated.
    targets = [ROOT / "README.md", ROOT / "docs/index.html",
               ROOT / "docs/data/DATA_DICTIONARY.md",
               ROOT / "docs/data/SYNTHETIC_FIXTURE.md"]
    bad = []
    for f in targets:
        if not f.exists():
            continue
        low = read(f).lower()
        for phrase in banned:
            if phrase in low:
                bad.append(f"{f.relative_to(ROOT).as_posix()}: {phrase!r}")
    assert bad == [], f"drafting language in user-facing text: {bad}"
