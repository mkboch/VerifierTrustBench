# Level 3 — frontier API reproduction

Run the two frontier AI judges yourself, **with your own API account and your own
budget**.

This project ships no credentials, runs no proxy, and nothing here can reach
anyone else's account. The website makes no API call of any kind and has no
place to type a key.

## What you need

| | |
|---|---|
| Python | 3.11+, standard library only. No dependencies. |
| Credentials | `ANTHROPIC_API_KEY` and/or `OPENAI_API_KEY`, read from the environment only |
| Budget | yours, under a cap you pass explicitly |
| Benchmark materials | needed to reproduce the study's **numbers**; not needed to run the **software** |

## Start without spending anything

The synthetic fixtures in `fixtures/` exercise the entire pipeline — payload
construction, schema adaptation, validation, derivation, scoring — with no API
call, no credential and no restricted material.

```bash
cd reproducibility/frontier
python3 -I make_fixtures.py
python3 -I run_frontier_judge.py --judge claude-sonnet-5-5 --kind CONTROL   # dry run
```

A dry run is the default. It builds every request, prints the pre-flight cost
estimate, and sends nothing.

## Spending, deliberately

```bash
export ANTHROPIC_API_KEY=...
python3 -I run_frontier_judge.py --judge claude-sonnet-5-5 --estimate
python3 -I run_frontier_judge.py --judge claude-sonnet-5-5 \
        --live --max-spend-usd 5.00 --out runs/sonnet.jsonl
python3 -I score_judgments.py --in runs/sonnet.jsonl
```

Two independent opt-ins are required: `--live` **and** a positive
`--max-spend-usd`. An unset cap is a refusal, not "unlimited". The cap is
checked before every request against running token usage priced at published
rates, so the run stops early rather than overshooting.

Every response is appended and `fsync`ed immediately. Re-running the same
command resumes from the output file and never re-pays for completed work.

## The frozen configuration

| | |
|---|---|
| Instrument | CORR-v1.0 + Amendment 1, in [`rubric_corr_v1.py`](rubric_corr_v1.py), imported verbatim — not reimplemented |
| System prompt SHA-256 | `a4668dec3ae1aa8c93da989fda653edb0ccc4ff7d66f9b2585d32bbc0473987e` |
| Schema SHA-256 | `8cf3f9ad4a96f7893e1488b788f53c4ce92de107add2523fb18aca363e409aea` |
| Max output tokens | 1024 |
| `claude-sonnet-5-5` | `thinking: {"type": "between_tools"}`, `effort: "low"`, no tools |
| `gpt-6.1-terra` | `reasoning: {"effort": "none"}`, `store: false` |

Print the hashes yourself to confirm the instrument you are running is the one
the study ran:

```bash
python3 -I -c "import sys; sys.path.insert(0,'.'); import frontier_protocol as P; print(P.SYSTEM_SHA, P.SCHEMA_SHA)"
```

Both providers receive the same prompt and the same accepted value set. OpenAI's
`strict: true` mode needs one transport-level rewrite of the three nullable
integer slots (`anyOf` → a type array); the accepted set is unchanged and the
equivalence is proven by an enumerated probe set, not asserted.

### What cannot be reproduced bit for bit

Neither provider accepts pinned sampling on these models, so the frontier runs
are **not deterministic** and their run-to-run variation is unmeasured unless you
buy replicate passes. The local judges were pinned; the frontier judges were not.
This is a real difference in how the instrument operates and belongs in any
comparison between them.

## Cost

The study ran 1,312 requests per judge (1,192 corpus + 120 controls). Use
`--estimate` for your own units. The estimate is derived from character counts
and published list prices and is explicitly approximate — the spending cap meters
the provider's own reported usage, not the estimate.

## What you get, and what you don't

`score_judgments.py` derives everything the judge's own answers determine:
schema validity, coverage, abstention (`support == UNCERTAIN` only), and
calibration accuracy over the **keyed** control classes.

Identifying the *intended* defect additionally needs the localization stage,
which compares cited lines against the benchmark's target lines. Those targets
are part of the restricted materials and are not in this repository. Without
them you can reproduce the pipeline and the judge-internal outcomes, not the
study's identification rates.

## Calibration: the comparator

Accuracy on keyed controls should be compared to **0.444**, the best
uninformative constant strategy against this key — not to 0.25. The frozen
predicate collapses `allegation` to a binary and scores R2 as "did not allege and
did not answer UNSUPPORTED", so the decided answer space is 2×2, not 4×2. There
is no universal chance floor here.

R4 and R6 carry no key by design and are never scored as right or wrong.
Counting them as failures would be a measurement error, not a stricter standard.
