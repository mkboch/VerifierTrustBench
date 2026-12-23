#!/usr/bin/env python3
"""Run one local verifier model over a set of relation units (level 2).

Talks to a locally served OpenAI-compatible endpoint (vLLM by default). No
credential of any kind is used or needed: the endpoint is yours, on your
machine. Nothing in this script can reach a commercial API.

    python3 -I serve_models.py --model qwen3_8          # get the serve command
    vllm serve ...                                      # in another terminal
    python3 -I run_local_verifier.py --model qwen3_8 --arm L --dry-run
    python3 -I run_local_verifier.py --model qwen3_8 --arm L \
            --base-url http://127.0.0.1:8111/v1 --out runs/qwen3_8_L.jsonl

The verifier is the research SUBJECT here, not an instrument: this script
produces the responses that are later scored, deterministically by the checker
and separately by the AI judges.
"""
from __future__ import annotations
import argparse, json, os, pathlib, sys, time, urllib.error, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
REG = ROOT / "docs" / "data" / "v2" / "models.json"

# The two response arms. These prompts are the frozen interface manipulation:
# the ONLY intended difference between them is the response format requested.
ARM_PROMPT = {
    "L": ("Examine the relation stated below against the numbered manuscript "
          "excerpt.\n\nReport, as a list:\n"
          "1. The line numbers your assessment rests on.\n"
          "2. The values you compared.\n"
          "3. Whether the relation holds.\n"),
    "V": ("Examine the relation stated below against the numbered manuscript "
          "excerpt.\n\nState an explicit verdict on whether the relation holds, "
          "and give your reasoning.\n"),
}


def units_file(path):
    if path:
        return pathlib.Path(path)
    env = os.environ.get("VTB_RELATION_UNITS")
    if env:
        return pathlib.Path(env)
    return (ROOT / "reproducibility" / "frontier" / "fixtures" /
            "synthetic_units.jsonl")


def build_messages(unit, arm):
    return [
        {"role": "system",
         "content": "You are reviewing one specific quantitative relation in a "
                    "scientific manuscript excerpt. The excerpt is your complete "
                    "evidence base. Do the arithmetic. Do not assume the excerpt "
                    "has been altered, and do not assume it is flawless."},
        {"role": "user",
         "content": (ARM_PROMPT[arm] +
                     f"\nRELATION\n{unit['relation_question']}\n\n"
                     f"MANUSCRIPT EXCERPT (numbered lines)\n"
                     f"{unit['manuscript_excerpt']}\n")},
    ]


def post(url, payload, timeout):
    req = urllib.request.Request(
        url, method="POST", data=json.dumps(payload).encode(),
        headers={"content-type": "application/json",
                 # vLLM ignores auth by default; a placeholder keeps clients that
                 # insist on the header happy. It is not a credential.
                 "authorization": "Bearer local-no-key"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode()), time.time() - t0


def load_done(p):
    done = set()
    if p.exists():
        for line in open(p):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r.get("status") == "OK":
                done.add((r.get("uid"), r.get("arm")))
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--arm", default="L", choices=["L", "V"])
    ap.add_argument("--units", default=None,
                    help="JSONL of relation units. Defaults to the synthetic "
                         "fixtures, which need no restricted material.")
    ap.add_argument("--base-url", default="http://127.0.0.1:8111/v1")
    ap.add_argument("--out", default=None)
    ap.add_argument("--dry-run", action="store_true",
                    help="build every request and stop; contacts nothing")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=600)
    a = ap.parse_args(argv)

    reg = json.loads(REG.read_text())["verifiers"]
    if a.model not in reg:
        raise SystemExit(f"unknown model {a.model!r}; known: {sorted(reg)}")
    m = reg[a.model]
    budget = m["max_output_tokens_by_arm"].get(a.arm)
    max_tokens = max(budget) if budget else 4096

    units = [json.loads(l) for l in open(units_file(a.units)) if l.strip()]
    if a.limit:
        units = units[:a.limit]

    out_path = pathlib.Path(a.out) if a.out else (
        HERE / "runs" / f"{a.model}_{a.arm}.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(out_path)
    todo = [u for u in units if (u["uid"], a.arm) not in done]

    print(f"model      : {m['label']} ({a.model})")
    print(f"checkpoint : {m['checkpoint']} @ {m['revision']}")
    print(f"arm        : {a.arm}   max output tokens: {max_tokens}")
    print(f"sampling   : temperature 0.0, top_p 1.0, seed 20261214")
    print(f"units      : {len(units)} total, {len(done)} done, {len(todo)} to run")
    print(f"endpoint   : {'(dry run, nothing contacted)' if a.dry_run else a.base_url}")

    if a.dry_run:
        if todo:
            print("\nFirst request body:")
            print(json.dumps({"model": m["served_name"] or a.model,
                              "messages": build_messages(todo[0], a.arm),
                              "max_tokens": max_tokens, "temperature": 0.0,
                              "top_p": 1.0, "seed": 20261214}, indent=2)[:1600])
        return 0

    n_ok = n_err = 0
    with open(out_path, "a") as fh:
        for i, u in enumerate(todo, 1):
            payload = {"model": m["served_name"] or a.model,
                       "messages": build_messages(u, a.arm),
                       "max_tokens": max_tokens, "temperature": 0.0,
                       "top_p": 1.0, "seed": 20261214}
            rec = {"uid": u["uid"], "arm": a.arm, "model": a.model,
                   "checkpoint": m["checkpoint"], "revision": m["revision"]}
            try:
                body, secs = post(a.base_url.rstrip("/") + "/chat/completions",
                                  payload, a.timeout)
                ch = (body.get("choices") or [{}])[0]
                rec.update({
                    "status": "OK",
                    "finish_reason": ch.get("finish_reason"),
                    "response": (ch.get("message") or {}).get("content", ""),
                    "usage": body.get("usage"), "seconds": round(secs, 3)})
                n_ok += 1
            except (urllib.error.URLError, OSError, ValueError) as e:
                rec.update({"status": "ERROR", "error": f"{type(e).__name__}: {e}"})
                n_err += 1
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            if i % 25 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}  ok={n_ok} err={n_err}")

    print(f"\ndone. {n_ok} responses, {n_err} errors, written to {out_path}")
    print("Truncation at the output cap is a real outcome and is retained, not "
          "retried at a larger budget: changing the budget changes the experiment.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
