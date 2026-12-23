# Changelog

## [1.0.0] — first public release, 2026-12-22

The repository and its GitHub Pages site were **republished from a clean
history**. The previous public development history was not carried over.

> Republishing does **not** retract copies, forks, caches or downloads taken
> while the earlier history was public. The complete prior history, the
> experimental records and the audit trail are preserved privately.

### Why the history was replaced

The previous public history carried four relation identifiers whose numeric stem
reconstructs the source arXiv manuscript, identifying four of the twenty-one
held-out manuscripts. They were present from 2026-11-05 in thirteen of fourteen
commits and were being served live. Removing them from the current tree would
not have removed them from published history, so the history was replaced rather
than patched. Counts, refusals and technical-failure reasons are preserved; only
the identifiers are gone.

### Added — reproducibility

- **Cluster-level sufficient statistics** (`docs/data/v2/sufficient.json`). A
  reader can now rederive every published rate, contrast and bootstrap interval
  from released counts — not merely read them. Clusters are labelled `c01..c21`
  in an order fixed by a secret salt held in restricted storage, so no label can
  be linked to a manuscript even by someone who later obtains the manuscript
  list.
- **In-browser recomputation** (`docs/assets/vtbverify.js`). The site recomputes
  the published estimates and **both interval endpoints** in the reader's own
  browser and reports whether it lands on the same values. The intervals are
  reproduced exactly, not approximated: `mt19937.js` reproduces CPython's
  generator and rejection sampling bit for bit, and the published cluster order
  matches the build's resampling order.
- **Three explicit reproducibility levels.** Level 1 needs nothing at all;
  level 2 needs your own GPUs; level 3 needs your own API account. Each is
  documented separately rather than folded into one reproducibility claim.
- **Standalone level-3 scripts** (`reproducibility/frontier/`): the frozen
  CORR-v1.0 instrument imported verbatim, both provider adapters, a runner with
  checkpoint/resume and a hard spending cap, and a scorer. Credentials come from
  the environment only. Live transport requires two independent opt-ins —
  `--live` **and** a positive cap — and an unset cap is a refusal, not
  "unlimited".
- **Standalone level-2 scripts** (`reproducibility/local/`): exact checkpoints,
  pinned revisions, quantisation, engine version, tensor-parallel sizes, context
  lengths and per-arm output budgets, with serve commands generated from the
  registry rather than typed.
- **Synthetic fixtures** that exercise the entire software pipeline with no
  restricted material, no GPU, no credential and no network.
- **A formula registry** (`docs/data/v2/formulas.json`): formula, numerator,
  denominator, endpoint and reproducibility level for every reported statistic.

### Added — results

- **The reasoning-enabled experiment** is now published
  (`docs/data/v2/reasoning.json`). Its result is a null: every
  difference-in-differences interval includes zero, in both frames and on both
  endpoints. It is reported as a null, not omitted.
- **The model registry** (`docs/data/v2/models.json`) and the generated
  `docs/science/MODEL_REGISTRY.md`.

### Changed

- **Documentation is now generated from the data.** `README.md`,
  `docs/science/MODEL_REGISTRY.md` and `docs/science/REPRODUCTION_LEVELS.md` are
  built by `public_build/build_docs.py` from `docs/data/v2/`. No result is
  transcribed by hand, and `tests/test_build_determinism.py` fails if one of
  these files is hand-edited instead of rebuilt.
- **Interval endpoints moved slightly** for the verifier figures. The bootstrap
  now keys clusters by the public `c01..c21` label instead of the raw manuscript
  identifier, so the browser can resample in the same order and reproduce the
  endpoints exactly. This is a relabelling of the resampling order: the
  estimator, the data and every point estimate are unchanged, no separation
  verdict changed, and the change was made before the results were looked at and
  applied uniformly.
- **The Experiment A confound is now stated concretely and derived from the run
  registry**: the two arms were run with different output token budgets, for all
  five models. A smaller budget on one arm truncates differently and is not a
  response-format manipulation. Experiment F equalised it.
- The project website was rebuilt as a research project page: motivation,
  benchmark construction, methodology, complete results, robustness, judge
  independence, limitations, and a verification section.

### Security and privacy

- The public layer publishes **no pseudonyms at all**. An earlier scheme
  elsewhere in the project used a published placeholder string as its salt and
  was invertible to real identifiers by brute force; an aggregate layer does not
  need cluster labels, so it carries none.
- **No API credential, proxy or key input field exists anywhere in this
  repository or on the website.** The browser suite asserts that the page issues
  no third-party or API request.
- `tests/test_privacy_regression.py` performs identifier reconstruction attacks
  rather than pattern greps.

### Status

The associated manuscript is **in preparation**. It has not been submitted to,
accepted by, or peer reviewed at any venue. No DOI, ethics determination or
journal acceptance is asserted anywhere in this repository.

---

## Earlier (private working tree, not deployed)

### Candidate release, 2026-12-22

Prepared in a private working tree and **not deployed**. Pending independent
review before any push or history remediation.

### Security and privacy

- **Removed four exposed relation identifiers** from `docs/data/research_results.json`.
  Their numeric stem reconstructs the source arXiv manuscript, so publishing them
  identified four of the twenty-one held-out manuscripts. They were present from
  2026-11-05 and were being served live by GitHub Pages.
  Counts, refusals and technical-failure reasons are **preserved**; only the
  identifiers were removed.
- **Removing them from the current tree does not erase the historical exposure.**
  They remain in published Git history and in any existing clone, fork or cache.
  See `PUBLIC_HISTORY_REMEDIATION_PLAN.md`; no history rewrite has been performed.
- **The public layer now publishes no pseudonyms at all.** A previous pseudonym
  scheme elsewhere in the project used a published placeholder string as its salt
  and was invertible to real identifiers by brute force. The public aggregate layer
  does not need cluster labels, so it carries none.
- Added `tests/test_privacy_regression.py`, which performs identifier
  reconstruction attacks rather than pattern greps.

### Scientific claims

- Added a machine-readable claim registry (`docs/data/v2/claims.json`) with
  established / exploratory / inconclusive / withdrawn / limitation statuses.
  Numeric claims are checked against the data in CI by `tests/test_claims.py`;
  prose is audited against the registry by `tests/test_prose_claims.py`.
- **Withdrawn**: the "approximately 0.25 chance floor" for keyed controls. The
  correct comparator is 0.444, the best constant uninformative reply.
- **Withdrawn**: the claim that κ of exactly 0.000 was "undefined". It is exactly
  zero and well defined; it is uninformative because one rater is constant.
- **Withdrawn**: the claim that judge choice moves measured levels more than the
  verifiers differ. Measured on one scale, the reverse holds (0.495 vs 0.455).
- **Qualified**: ranking agreement across judges is *point-estimate* agreement.
  The top pair is not statistically separated under four of five judges and
  reverses under the exploratory localization endpoint.
- Clarified throughout: Experiment A is confounded and does not isolate response
  format; Experiment E1 is replication on unused relations, not generalization to
  unseen manuscripts; the repeatability result covers one fixed configuration and
  is not universal determinism; absence of an injected defect is not certified
  correctness; no AI judge is human ground truth; developer independence does not
  establish absence of judge bias.

### Data layer

- New generated public layer at `docs/data/v2/`, built by `public_build/` from
  verified records. Byte-deterministic, checksummed, schema-validated. No figure
  is transcribed by hand into JavaScript or documentation.
- Fixed a data-validity bug: non-finite values were being emitted as bare `NaN`,
  which is not valid JSON and prevented the page from loading. The build now
  converts them to `null` and refuses to emit non-finite values at all.

### Documentation

- Rewrote `README.md`; added `CITATION.cff` (no DOI, no ethics determination and
  no acceptance status is asserted) and `docs/science/`: methodology, benchmark
  scope, experiment inventory, model registry, data dictionary, judge
  methodology, reproducibility, limitations and data availability.

### Playground

- Rebuilt at the same URL with eight sections, interactive filters,
  confidence-interval visualisations, table views, downloadable aggregate CSVs,
  light/dark themes, keyboard and screen-reader support, and a commit-stamped
  build footer.
- Added a browser test suite (126 checks) covering every section and control on
  desktop and mobile, console errors, failed requests, broken links, overflow,
  accessibility and missing/malformed data handling.

---

## 22 November 2026 (later) — Model identities corrected; deployment synchronisation fixed

**Model labels.** `fair_scoring_cells.json` described the first open-weight system as
"Qwen3-VL-like open-weight system A (27B class)". **No frozen record supports that
descriptor** — the string "Qwen3-VL" appears nowhere in the research tree. The served
checkpoint is `cyankiwi/Qwen3.8-27B-AWQ-INT4`, agreeing across three independent
registries. All five open-weight labels were anonymised placeholders and are now the
canonical names, each published with its served checkpoint:

| id | label | served checkpoint |
|---|---|---|
| `qwen38_27` | Qwen3.8-27B | `cyankiwi/Qwen3.8-27B-AWQ-INT4` |
| `qwen36_27` | Qwen3.6-27B | `QuantTrio/Qwen3.6-27B-AWQ` |
| `gemma4_12` | Gemma-4-12B | `google/gemma-4-12B-it` |
| `granite42_30` | Granite-4.2-30B | `ibm-granite/granite-4.2-30b` |
| `qwen3_8` | Qwen3-8B | `Qwen/Qwen3-8B` |

**No scientific outcome changed.** All 1,440 cells were compared individually before and
after: **0 rows differ**, and `e0_scoreable`, `e1_scoreable`, `e0_hit`, `e1_false_alarm`,
`e0_prov_gated`, `family`, `domain` and `cluster` differ in **0 cells**. Only metadata
labels changed. A test now fails the build if a published label drifts from the registry
or if the generator and the published file disagree.

**Common-rule intervals.** The alternative evidence-localisation analysis previously
reported a point estimate for ΔFPR without an interval. Manuscript-cluster intervals are
now published for ΔTPR, ΔFPR and ΔBA alongside ΔJ, on the same 21 clusters and seed:
ΔTPR **+4.03 pp [−2.25, +10.00]** (includes zero), ΔFPR **−18.46 pp [−23.08, −13.95]**,
ΔJ **+22.48 pp [+16.16, +28.89]**. The released data now states explicitly that the two
rules measure **different endpoints** — alleging the tested defect versus localising the
tested relation's evidence — which is why the false-alarm contrasts run in opposite
directions. That reversal is a property of the changed endpoint, not a correction to the
frozen result.

**Pages deployment.** The workflow filtered on `docs/**`, so a commit touching only README
or tests advanced `main` while the deployed revision stayed behind. The filter is removed,
the verification gate is unchanged, and each build stamps `docs/deployed_revision.json`
with the commit so the served revision is checkable from outside. Manual dispatch is kept
as a recovery path. Tests cover all three properties.

## 22 November 2026 — Gold-label validation provenance verified

The gold-label validation exercise was conducted by **six volunteer researchers from the
authors' lab**. It is **not** one of the two scorer screens, which were language-model
chat sessions and remain labelled as such (see 16 November 2026 below). The two must not
be conflated.

**Six volunteer researchers assessed 16 scientific relations under blinded
reference-label conditions. The authors calculated agreement between the submitted
judgments and the checker-certified labels.**

Recomputed independently from the six private submission files and the frozen case
manifest. Every reported count reproduced exactly:

| | |
|---|---|
| Volunteers | **6** |
| Relations assessed | **16** of 184 certified |
| Assigned judgments | **48** |
| Completed judgments | **47** (1 skipped) |
| Agreement with checker-certified labels | **43/47 = 91.5%** |
| Defective relations (E0) | 32/36 = 88.9% |
| Valid, unmodified relations (E1) | 11/11 = 100% |
| False alarms on valid relations | **0** |

**Counting note.** Participants were counted by **distinct submission identity**, not by
reviewer code: two participants share the code `R05`, so aggregating by code would count
five people instead of six. The frozen analysis records the shared code explicitly and
already counted six; the independent recomputation confirms it.

**Scope.** 16 of 184 relations, with uneven coverage (1 to 5 judgments per relation). This
measures agreement between these volunteers and the deterministic checkers on that subset.
It does not establish human performance across the benchmark, and the volunteers were lab
colleagues of the authors rather than external independent experts.

**Privacy unchanged.** Only aggregates are published. No name of any participant, individual
submission, reviewer identity mapping, explanation, confidence rating or timestamp appears
in any commit, release or site asset. The privacy tests remain active.

## 16 November 2026 — Annotation provenance clarification

Three ChatGPT conversation sessions and three Claude conversation sessions were previously
described in this repository as six human volunteer reviewers. **These were AI-generated
evaluations, not human-participant annotations.** Public-facing descriptions and
interpretations have been corrected. Frozen model-inference records are unchanged.

**What this repository previously claimed.** That six human reviewers — variously described
as colleagues, volunteers and independent adjudicators — rated sampled scorer decisions in
two assessment sets (60 items/360 judgements and 30 items/180 judgements); that this
established a measured scorer false-negative rate of 13.14% (and 0.79% for the blind
scorer); that Fleiss' kappa over their ratings measured human inter-rater reliability; and
that scorer false negatives therefore could not explain the interface difference.

**What the evidence supports.** The per-item rating counts are unchanged and remain
published. Nothing about who or what produced them is recorded anywhere in this
repository — no model identifier, version, date, transcript or setting. The correction
rests on the first author's statement; the session-to-label mapping is **NOT VERIFIED**
from any artifact here.

**What has been withdrawn.** The scorer-validity verdict, the measured false-negative
rates, the agreement coefficients as human inter-rater reliability, and the four
correction scenarios as empirically supported findings. The scenarios and counts remain
published, relabelled `EXPLORATORY_NOT_EMPIRICALLY_SUPPORTED`. The superseded conclusions
are retained verbatim and labelled rather than deleted.

**A separate exercise is not affected and is flagged.** The gold-label validation (43/47)
is recorded in this tree as a distinct exercise with six *named* participants and
per-person raw submissions, whose own analysis separates human responses from a model
calibration run. That record conflicts with treating it as an AI session, so it is marked
`PROVENANCE_UNCONFIRMED_PENDING_AUTHOR` and is asserted nowhere. **Resolved on 22 November 2026** — see the entry above: that exercise was conducted by six volunteer researchers and has been verified against the original records.

**Replacing it.** The scorer-confound question the withdrawn audit was meant to answer is
now addressed without any subjective assessment: both conditions' stored outputs are
re-scored under one deterministic evidence-localisation rule. Youden's J falls from
+25.50 pp to +22.48 pp (95% CI [+16.16, +28.89]) — 88% retained — while the raw detection
difference collapses from +29.87 pp to +4.03 pp. The lexical matcher undercounted both
detections and false alarms, and the two errors largely cancel in a discrimination
measure.

Also in this release: the false-alarm cost now ships with its denominator, its paired
discordance counts and a manuscript-cluster interval (+4.36 pp, 95% CI [+0.73, +7.67]);
an exact McNemar p-value is carried as a descriptive companion and explicitly marked as
not accounting for clustering; and a per-system table is published, which shows one of the
five open-weight systems gaining **zero** net Youden's J.

## 2026-11-16 — comparable-scale metrics and expanded verification

- **Youden's J** (`J = TPR − FPR`) is now computed, tested and reported alongside balanced
  accuracy, with manuscript-cluster bootstrap intervals for all six paired contrasts under
  both weightings. `J = 2·BA − 1` holds identically, so a difference in J is exactly twice
  a difference in balanced accuracy; the tests assert this rather than assuming it.
- `reproducibility.contrasts.decompose()` splits the gap between a raw detection
  difference and a balanced-accuracy difference into the false-alarm penalty and the
  metric's own division by two. For the relation-targeted list → binary verdict contrast
  the apparent 17.11 pp contraction is **4.36 pp false alarms and 12.75 pp arithmetic**.
  The playground computes and displays the same split on every contrast card.
- The ladder, cohort, abstention, ordering and transfer findings are now verified
  assertions: 316 in total, up from 277.
- Verification targets gained blocks for the metric-scale decomposition, the rung ordering
  across metrics, the four-rung cohort and its seeded selection rule, the abstention
  sensitivity analysis and the paired transfer contrasts.
- User-facing documentation was rewritten to describe the study rather than its drafting
  history. Correction history stays here, in the changelog, where it is auditable. Source
  directory names are unchanged so that published paths, manifests and checksums continue
  to resolve.

## 2026-11-05 (later) — manuscript targets versioned; zero current discrepancies

The reproducibility checker now verifies the **corrected** Nature Machine Intelligence
manuscript rather than the superseded draft.

- `reproducibility/manuscript_targets.json` carries `manuscript_version`
  `2026-11-05-corrected` and reports **zero discrepancies**: the corrected manuscript
  adopted the frozen record's values in every case.
- `reproducibility/manuscript_targets_archive.json` preserves the superseded draft's
  targets **and all ten discrepancies D1–D10**, with their explanations and the draft's
  own values. Nothing was deleted and no assertion was suppressed; every run re-emits
  `HISTORICAL_DISCREPANCIES.md` and `.json` alongside the reconciliation.
- The per-rung denominators are now stated as each rung's jointly scoreable set
  (299 / 297 / 299 / 299), the paired pooled relation→verdict effect is named as such
  (+29.8658 pp raw, +12.7517 pp balanced accuracy), and the rung-marginal +29.4314 pp is
  kept as a separate estimand that the suite asserts must **differ** from it.
- GPT-5.2 is checked at every rung alongside the five open-weight systems, including its
  E1 false alarms (0, 1, 0, 2) and the displayed rounding of its d′ (−0.0750335 → −0.08).
- Interval endpoints are checked both exactly and at the manuscript's displayed precision,
  so a rounding convention cannot drift unnoticed: the relation→verdict d′ lower endpoint
  is asserted as 0.124955676 exactly and as **+0.12** at two decimals.

A checker that reports zero is only worth something if it can still fail.
`tests/test_reproducibility.py` reintroduces the old D3 error (147 binary E0 hits instead
of 148) into a copy of the targets and asserts the run exits non-zero and names the
offending assertion.

No research evidence changed. No frozen record was modified.

# Changelog

## 2026-11-05 — GPT-5.2 blind E0 export corrected

**Commit `fd4b291f` exported GPT-5.2 blind E0 outcomes incorrectly, and this release
corrects them.** The published blind E0 total was **2/60**; it should have been **18/60**.

### What was wrong

The frontier loader keyed every blind finding-list response by *manuscript*:

```python
blind_by_paper[r["paper"]] = r          # one response kept per manuscript
```

That is right for E1 and wrong for E0, because the two runners differ:

- the **E0** runner issued one blind request **per relation**, each against that relation's
  own perturbed manuscript — 60 requests, 60 distinct case ids;
- the **E1** runner issued one blind request **per manuscript** — 21 requests, because the
  manuscript as published is the same document whichever relation is under test.

Keying by manuscript in E0 therefore discarded three of every four responses, kept the
last, and scored it against relations whose defects it had never been shown. Sixteen cells
that were genuine detections were exported as misses.

The open-weight loader in the same module already drew this distinction — its own comment
reads *"E0 per relation, E1 per paper"*. Only the frontier path lost it.

### How it was found and checked

The released data was internally inconsistent: `research_results.json` carried the
canonical **18/60**, while `fair_scoring_cells.json` summed to **2/60**. Nothing caught it,
because the reproducibility suite excluded GPT-5.2 from every cell-level test.

Before publishing the correction, all 60 blind E0 cases were reconciled one by one against
the frozen trial records and `FRONTIER_ITEMLEVEL.csv`, comparing the selected trial key,
status, parsed response and hit judgment. **All 60 reconcile.** Sixteen cells change, every
one from 0 to 1; none changes the other way.

The two pipelines use different JSON acceptance rules — the frontier analysis strips code
fences and falls back to a brace scan, the fair-scoring parser requires schema validation
with no fallback. On these 60 responses the rules agree exactly, because every response was
schema-valid and the fallback never engaged. They remain different protocols and are not
treated as interchangeable.

### What changed, and what did not

| | |
|---|---|
| Cells changed | **16**, all `gpt-5.2` / `blind`, field `e0_hit`, all 0 → 1 |
| Open-weight rows | **unchanged** |
| GPT-5.2 E1 outcomes | **unchanged** (false alarms 0, 1, 0, 2) |
| GPT-5.2 category, relation, binary E0 | **unchanged** (32, 25, 39) |
| Frozen research records | **not modified** |

`docs/data/fair_scoring_cells.json`
`0a6081f72c555a419d6077ef41d2552b97ab0fb35b6d8210f9bd03c426b883e2` →
`aaae01eb2c281af177b8ba2c4fc2f65c51872a3795d94d8f70fa1fc698379ada`

### Does this change any main finding?

**No.** The study's headline results are the five open-weight systems, and not one
open-weight value moves. The four-rung ladder, all six paired contrasts, both weightings,
every confidence interval and the scorer-audit analysis are identical.

What changes is the **proprietary replication**, reported as a secondary result. With the
correction, GPT-5.2's ladder is 30.0% / 53.3% / 41.7% / 65.0%, and relation → verdict is
+23.33 pp raw, +10.0 pp balanced accuracy (95% CI [+2.5, +17.0]) and d′ −0.075 (95% CI
[−0.66, +0.80], which includes zero). The qualitative reading is unchanged: the response
format moves the raw rate while the discrimination index does not.

### Also corrected in the release

- `tools/frontier_blind_fix.py` carries the corrected loader. The staged copy of the frozen
  `fairlib.py` is left **byte-identical to the module that actually ran**, because it is
  the historical record of the analysis; the correction is applied as a subclass.
- `reproducibility/verify_all.py` gained 76 GPT-5.2 and estimand assertions, including a
  cross-check that the per-cell table agrees with the canonical frontier aggregate.
- `tests/test_frontier_blind_export.py` asserts that blind E0 outcomes vary within a
  manuscript — the structural signature that manuscript-level deduplication destroys — so
  the bug cannot return and be hidden by editing an expected total.
