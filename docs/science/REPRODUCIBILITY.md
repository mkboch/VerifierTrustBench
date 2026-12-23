# Reproducibility guide

## What you can reproduce, and from what

| From this repository alone | Requires the restricted records |
|---|---|
| Every ratio, interval, ranking and contrast published here can be recomputed from the aggregate counts in docs/data/v2 using the scripts in public_build/ and tests/. | Re-deriving the aggregates from raw per-request records. |
| Cross-file consistency, schema validity and checksum agreement. | Any per-relation, per-manuscript or per-response analysis. |
| — | Re-running the verifiers or the AI judges. |

> This repository publishes AGGREGATES ONLY. Aggregate release does NOT enable complete raw-record reproduction, and nothing here should be read as claiming that it does.

## Running the gates

```bash
python3 tests/run_all.py                 # schema, consistency, claims, privacy, fixtures
python3 tests/run_all.py --with-node     # + JS/Python numerical agreement
python3 tests/run_all.py --with-browser  # + full playground browser suite
```

The browser suite needs Playwright with Chromium. It serves `docs/` over HTTP
and drives every section and control on desktop and mobile viewports.

## Rebuilding the public data

```bash
python3 public_build/build_public_data.py
python3 public_build/build_claims.py
```

This reads the **restricted** records declared in `public_build/sources.json`
and will refuse to run without them. The build is byte-deterministic: the same
sources produce identical bytes, which is what makes the checksums in
`MANIFEST.json` meaningful. `tests/test_build_determinism.py` enforces this.

## Statistics

| | |
|---|---|
| bootstrap resamples | 4000 |
| interval | percentile bootstrap |
| resampling unit | manuscript cluster |
| seed | 20261222 |

## Fixed-configuration execution repeatability

Two executions under **one fixed configuration** produced
**0 observed decision changes** across
**2480 paired positions**, with
100.0% identical request hashes.

**Scope:** one fixed configuration, two executions; not a universal determinism claim. This is an observed repeatability result on the tested
configuration. It is not a claim of universal determinism, not a claim of zero
execution variance, and it says nothing about other hardware, serving stacks,
batch sizes or sampling settings.

## Verification performed

| | |
|---|---|
| Frontier package checks | 117 |
| Project-wide checks | 210 |
| Independent reproduction | `nmi/frontier/code/reproduce_frontier.py` |

The independent reproduction agrees with the primary pipeline to all printed digits on schema validity, E0 identification rate and keyed-control accuracy for all five judges.

## Deployment versioning

The Pages workflow stamps `docs/deployed_revision.json` with the commit, ref and
build time at deploy. The served site displays that commit in its footer and in
the Reproducibility section, so what you are reading can always be tied to a
revision.


---

## The three levels

This document covers the statistical reproduction route. The full picture —
what each level needs and what it actually reproduces — is in
[`REPRODUCTION_LEVELS.md`](REPRODUCTION_LEVELS.md), which is generated from the
data layer.

| Level | Requires | Where |
|---|---|---|
| 1 — free public verification | nothing | `tests/run_all.py`, this document |
| 2 — local model reproduction | your own GPUs | [`reproducibility/local/`](../../reproducibility/local/) |
| 3 — frontier API reproduction | your own API account and budget | [`reproducibility/frontier/`](../../reproducibility/frontier/) |

### Rederiving the results yourself (level 1)

`docs/data/v2/sufficient.json` publishes cluster-level counts. From those counts
alone you can recompute every rate, every contrast and **both endpoints of every
bootstrap interval**, and get the published values exactly:

```bash
python3 -I tests/test_sufficient_recompute.py   # offline, in Python
node tests/test_browser_recompute.js            # the browser's own engine
```

The interval reproduction is exact rather than approximate because the public
cluster labels sort in the order the build resamples them in, and
`docs/assets/mt19937.js` reproduces CPython's Mersenne Twister and its rejection
sampling bit for bit. A disagreement is therefore a real disagreement.

The **Verify it yourself** section of the website does the same thing live, in
your browser, and shows the counts it used.

### What no level gives you

Aggregate release does **not** enable complete raw-record reproduction. The
per-response records, the manuscripts, the relation identifiers and the target
lines are restricted. Levels 2 and 3 reproduce the *software pipeline* without
them — the synthetic fixtures exist for exactly that — but reproducing the
study's *numbers* needs legitimate access to the benchmark materials.

### Credentials

This repository contains no API credentials, operates no API proxy, and the
website makes no API call of any kind. There is no key input field anywhere.
Level 3 runs on your machine, with your account, under a spending cap you set.
