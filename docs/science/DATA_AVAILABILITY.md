# Public data availability and privacy

## What is published

Aggregate results only, in [`../data/v2/`](../data/v2/): counts, rates,
confidence intervals, contrasts, agreement statistics and the claim registry.

## What is not published, and why

| Withheld | Reason |
|---|---|
| Source manuscript identifiers | the corpus is held out; naming it enables targeted reconstruction |
| Relation identifiers | the identifier stem **reconstructs the source manuscript** |
| Manuscript excerpts | third-party copyrighted text; not ours to redistribute |
| Model prose and justifications | can quote manuscript text verbatim |
| Per-request records and ledgers | contain all of the above |
| Cluster pseudonyms | see below |

## Why no pseudonyms at all

An earlier release published salted pseudonyms for manuscript clusters. The salt
turned out to be a **published placeholder string**, not a secret, so the
pseudonyms were invertible: enumerating the plausible identifier range recovered
real manuscript identifiers in under a second. This was demonstrated against the
affected archive, not merely suspected.

The lesson taken was not "use a better salt" for the public layer. It was that a
public aggregate layer does not need cluster labels at all. **This repository
therefore publishes no pseudonyms**, and `tests/test_privacy_regression.py`
fails the build if any appear — then attempts to invert any it finds.

## Reconstruction attacks the tests perform

1. Scan every text file for relation identifiers and for bare manuscript stems.
2. Scan for any pseudonym-shaped token; if present, attempt brute-force
   inversion against every salt this project has used.
3. Scan for credentials, salts, authorization records and email addresses.
4. Assert the public layer contains no per-unit row keys.

## Aggregates do not enable raw reproduction

This repository publishes AGGREGATES ONLY. Aggregate release does NOT enable complete raw-record reproduction, and nothing here should be read as claiming that it does.

Restricted records are preserved under access control with SHA-256 integrity
manifests, so an authorised reviewer can verify that what they are given is
exactly what produced these results.

## Human participants

One sub-study collected blinded assessments from six volunteer researchers.
Only aggregate counts were ever published: no participant identifier, no free
text and no per-participant row. That exercise is **distinct** from the
exploratory scorer screens, which were language-model chat sessions and were
once mislabelled as human review — see claim `C-305`.

No ethics determination, IRB review or DOI is associated with this repository,
and none should be inferred.


## What the 1.0.0 release adds

`docs/data/v2/sufficient.json` publishes cluster-level counts, so a reader can
now **rederive** the published results rather than only read them. That is a
real increase in what is checkable from public data, and it changes nothing
about what is withheld: the counts are aggregates over 21 anonymous manuscript
clusters and contain no per-response row, no identifier and no model text.

Aggregate release still does **not** enable complete raw-record reproduction.
The per-response records, the manuscripts, the relation identifiers and the
target lines remain restricted.

Synthetic fixtures (`reproducibility/frontier/fixtures/`) let the entire
software pipeline be exercised with no restricted material at all. Every record
in them was written for the fixture; no model produced any of it, and the
release audit verifies that claim record by record before allowing the files to
ship.

## Repository history

This repository was republished from a clean history at the 1.0.0 release. The
previous public development history was not carried over. Republishing does not
retract copies, forks, caches or downloads taken while the earlier history was
public, and nothing here should be read as claiming it does. The complete prior
history, the experimental records and the audit trail are preserved privately.
