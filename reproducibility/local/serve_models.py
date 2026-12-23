#!/usr/bin/env python3
"""Emit the EXACT serving commands the study used, from the published registry.

Nothing here is typed by hand: every flag is read from docs/data/v2/models.json,
which the build generates from the frozen run registry. If a flag is missing from
the registry it is missing here too, rather than quietly invented.

    python3 -I serve_models.py                 # all five verifiers
    python3 -I serve_models.py --model qwen3_8 --check

--check reports whether your machine can plausibly serve the model: GPU count
against the tensor-parallel size, and free VRAM against a conservative estimate.
It is a sanity check, not a guarantee.
"""
from __future__ import annotations
import argparse, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
REG = ROOT / "docs" / "data" / "v2" / "models.json"

# Conservative VRAM floors in GiB for weights + KV cache at the documented
# context length. Deliberately generous: an underestimate wastes someone's hour.
VRAM_GIB = {"qwen3_8": 24, "qwen38_27": 32, "qwen36_27": 36,
            "gemma4_12": 40, "granite42_30": 80}


def launch_command(key, m):
    cmd = ["vllm", "serve", m["checkpoint"]]
    if m.get("revision"):
        cmd += ["--revision", m["revision"]]
    if m.get("dtype_flag"):
        cmd += ["--dtype", m["dtype_flag"]]
    if m.get("max_model_len"):
        cmd += ["--max-model-len", str(m["max_model_len"])]
    if (m.get("tensor_parallel_size") or 1) > 1:
        cmd += ["--tensor-parallel-size", str(m["tensor_parallel_size"])]
    if m.get("gpu_memory_utilization") is not None:
        cmd += ["--gpu-memory-utilization", str(m["gpu_memory_utilization"])]
    cmd += ["--served-model-name", m.get("served_name") or key]
    return cmd


def gpu_report():
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total,memory.free",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20, check=True).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    gpus = []
    for line in out.strip().splitlines():
        try:
            tot, free = (int(x) for x in line.split(","))
            gpus.append({"total_gib": tot / 1024, "free_gib": free / 1024})
        except ValueError:
            continue
    return gpus


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=None)
    ap.add_argument("--check", action="store_true",
                    help="also report whether this machine can plausibly serve it")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if not REG.exists():
        raise SystemExit(f"registry not found: {REG}")
    reg = json.loads(REG.read_text())
    models = reg["verifiers"]
    keys = [a.model] if a.model else sorted(models)
    bad = [k for k in keys if k not in models]
    if bad:
        raise SystemExit(f"unknown model(s) {bad}; known: {sorted(models)}")

    gpus = gpu_report() if a.check else None
    out = []
    for k in keys:
        m = models[k]
        rec = {"key": k, "label": m["label"], "checkpoint": m["checkpoint"],
               "revision": m["revision"],
               "quantization": m["quantization"],
               "serving_software": m["serving_software"],
               "tensor_parallel_size": m.get("tensor_parallel_size") or 1,
               "max_model_len": m["max_model_len"],
               "max_output_tokens_by_arm": m["max_output_tokens_by_arm"],
               "command": launch_command(k, m),
               "download": ["huggingface-cli", "download", m["checkpoint"],
                            "--revision", m["revision"] or ""],
               "estimated_vram_gib": VRAM_GIB.get(k)}
        if a.check:
            tp = rec["tensor_parallel_size"]
            if gpus is None:
                rec["check"] = "nvidia-smi unavailable; cannot check this machine"
            else:
                need = VRAM_GIB.get(k)
                have = sum(sorted((g["free_gib"] for g in gpus), reverse=True)[:tp])
                rec["check"] = {
                    "gpus_present": len(gpus), "gpus_required": tp,
                    "free_gib_on_required_gpus": round(have, 1),
                    "estimated_need_gib": need,
                    "verdict": ("enough GPUs and plausibly enough VRAM"
                                if len(gpus) >= tp and (need is None or have >= need)
                                else "this machine looks too small for this model")}
        out.append(rec)

    if a.json:
        print(json.dumps(out, indent=2))
        return 0

    print(f"Serving stack recorded for the study: "
          f"{models[keys[0]]['serving_software']}")
    print(f"Generation: temperature {reg['generation']['temperature']}, "
          f"top_p {reg['generation']['top_p']}, seed {reg['generation']['seed']}\n")
    for rec in out:
        print(f"--- {rec['label']}  ({rec['key']}) ---")
        print(f"  checkpoint   : {rec['checkpoint']}")
        print(f"  revision     : {rec['revision']}")
        q = rec["quantization"] or {}
        print(f"  quantization : {q.get('detail') or q.get('method') or 'n/a'}")
        print(f"  tensor par.  : {rec['tensor_parallel_size']}")
        print(f"  context      : {rec['max_model_len']} tokens")
        print(f"  output budget: {rec['max_output_tokens_by_arm']}")
        print(f"  est. VRAM    : {rec['estimated_vram_gib']} GiB")
        print(f"  download     : {' '.join(rec['download'])}")
        print(f"  serve        : {' '.join(rec['command'])}")
        if a.check:
            print(f"  this machine : {json.dumps(rec['check'])}")
        print()
    print("Pin the revision. An unpinned checkpoint is a different experiment: a "
          "serving-configuration change moved a quarter of the decisions on the one "
          "model where that was measured.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
