# Level 2 — local model reproduction

Re-run the five open-weight verifier models, and the three local AI judges, on
your own GPUs.

No credential of any kind is involved: the endpoint is yours, on your machine.
Nothing in this directory can reach a commercial API.

## What you need

| | |
|---|---|
| GPUs | from ~24 GiB VRAM (Qwen3-8B) to 4 GPUs for Granite-4.2-30B at tensor-parallel 4 |
| Storage | roughly 250 GiB for all five checkpoints |
| Serving | vLLM 0.23.0 — the version is part of the configuration, not a detail |
| Python | 3.11+, standard library only for the scripts here |
| Benchmark materials | needed for the study's **numbers**; not needed to exercise the **software** |

Check your own machine before downloading anything:

```bash
cd reproducibility/local
python3 -I serve_models.py --check
```

## Exact checkpoints and serving commands

Every flag is generated from [`docs/data/v2/models.json`](../../docs/data/v2/models.json),
which the build produces from the frozen run registry. Nothing is typed by hand,
so the commands cannot drift from what was actually run.

```bash
python3 -I serve_models.py                   # all five
python3 -I serve_models.py --model qwen3_8   # one
python3 -I serve_models.py --json            # machine-readable
```

This prints, per model: checkpoint, **pinned revision**, quantisation method and
bit width, architecture, dtype, tensor-parallel size, context length, per-arm
output budget, estimated VRAM, the `huggingface-cli download` command and the
`vllm serve` command.

**Pin the revision.** An unpinned checkpoint is a different experiment. On the
one model where it was measured, a serving-configuration change moved about a
quarter of the decisions.

## Generating responses

```bash
vllm serve ...                                           # in another terminal
python3 -I run_local_verifier.py --model qwen3_8 --arm L --dry-run
python3 -I run_local_verifier.py --model qwen3_8 --arm L \
        --base-url http://127.0.0.1:8111/v1 --out runs/qwen3_8_L.jsonl
```

`--dry-run` builds every request and contacts nothing, so you can inspect the
exact body before loading a model at all. With no `--units`, the synthetic
fixtures from the level-3 directory are used, which need no restricted material.

Generation is pinned: `temperature 0.0`, `top_p 1.0`, `seed 20261214`. Runs
resume from the output file.

Truncation at the output cap is a **real outcome** and is retained, not retried
at a larger budget. Changing the budget changes the experiment — in Experiment A
the two arms were run with different budgets, which is one concrete reason that
experiment does not isolate response format.

## Known configuration sensitivity

| | |
|---|---|
| Fixed configuration, two executions | 0 decision changes observed over 2,480 paired positions; 3 responses differed in bytes, all on the only tensor-parallel-4 system |
| Across a serving-configuration change | 57 of 233 decisions flipped (~24.5%) on the one model where this was measured |

The first is a scope-limited observation under one tested configuration, not a
determinism guarantee. The second is a configuration-sensitivity figure and was
previously, wrongly, carried as a run-to-run reproducibility floor.

## What this gets you, and what it doesn't

Running the software end to end on the synthetic fixtures needs nothing
restricted. Reproducing the study's **numbers** needs the benchmark corpus —
the manuscripts, the certified relations, the injected perturbations and the
target lines — which is restricted and is not in this repository and not
reconstructable from it.

Statistical verification is a separate thing entirely, needs no GPU at all, and
is covered by level 1: see [`docs/science/REPRODUCIBILITY.md`](../../docs/science/REPRODUCIBILITY.md).
