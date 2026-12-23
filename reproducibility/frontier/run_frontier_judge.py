#!/usr/bin/env python3
"""Run one frontier AI judge over a set of evaluation units, with YOUR account.

This is the level-3 reproduction entry point. It uses your own API credentials,
your own budget and your own spending cap. This project ships no credentials,
operates no proxy, and nothing here can reach anyone else's account.

    export ANTHROPIC_API_KEY=...          # or OPENAI_API_KEY
    python3 -I run_frontier_judge.py --judge claude-sonnet-5-5 --estimate
    python3 -I run_frontier_judge.py --judge claude-sonnet-5-5 \
            --live --max-spend-usd 5.00 --out runs/sonnet.jsonl

SAFETY MODEL
  * Dry run is the default. Without --live nothing leaves your machine, and the
    whole pipeline downstream (schema validation, scoring, analysis) still runs.
  * --live alone is not enough: a positive --max-spend-usd is also required.
  * The cap is checked BEFORE every request, using running token usage priced at
    the provider's published rates. It stops early rather than overshooting.
  * Every response is appended immediately, so an interrupted run resumes from
    the output file and never re-pays for work already done.
  * No key, key prefix, key length or key hash is written anywhere.
"""
from __future__ import annotations
import argparse, json, os, pathlib, sys, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frontier_protocol as P          # noqa: E402
import adapters                        # noqa: E402


class Budget:
    """Running spend estimate against a hard, caller-supplied cap."""

    def __init__(self, limit_usd, model):
        self.limit_usd = float(limit_usd)
        self.price = P.PRICING_USD_PER_MTOK.get(model)
        self.spent_usd = 0.0
        self.input_tokens = self.output_tokens = 0
        self.priced = self.price is not None

    def charge(self, usage):
        self.input_tokens += usage.get("input_tokens", 0) or 0
        self.output_tokens += usage.get("output_tokens", 0) or 0
        if self.priced:
            self.spent_usd = (self.input_tokens / 1e6 * self.price["input"]
                              + self.output_tokens / 1e6 * self.price["output"])

    def exhausted(self):
        # An unpriced model cannot be metered, so it is refused rather than run
        # blind. Guessing a price would be worse than stopping.
        if not self.priced:
            return True
        return self.spent_usd >= self.limit_usd


def load_done(out_path):
    """uid -> record, for every unit already completed in a previous run."""
    done = {}
    if out_path.exists():
        for line in open(out_path):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue          # a torn final line from a hard kill; it is redone
            if r.get("uid") is not None and r.get("status") == "COMPLETE":
                done[r["uid"]] = r
    return done


def estimate(units, judge, max_output=P.MAX_OUTPUT_TOKENS):
    """Pre-flight token and cost estimate. Calls nothing and spends nothing."""
    ad = adapters.make(judge, live=False)
    # ~4 characters per token is a rough but honest approximation; it is used for
    # the estimate only and never for billing or for the cap, which meters the
    # provider's own reported usage.
    chars = 0
    for u in units:
        pl = ad.build_payload(u)
        chars += len(json.dumps(pl))
    in_tok = chars / 4
    out_tok = len(units) * max_output * 0.35   # observed fraction of the cap used
    pr = P.PRICING_USD_PER_MTOK.get(judge)
    cost = (in_tok / 1e6 * pr["input"] + out_tok / 1e6 * pr["output"]) if pr else None
    return {"n_units": len(units), "est_input_tokens": int(in_tok),
            "est_output_tokens": int(out_tok),
            "est_cost_usd": round(cost, 2) if cost is not None else None,
            "pricing_used": pr,
            "caveat": "An ESTIMATE from character counts and published list prices. "
                      "Check your provider's current pricing. The spending cap "
                      "meters the provider's own reported usage, not this."}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--judge", required=True, choices=sorted(P.JUDGE_CONFIG),
                    help="which frontier judge to run")
    ap.add_argument("--kind", default="CORPUS", choices=["CORPUS", "CONTROL"])
    ap.add_argument("--out", default=None, help="JSONL output; also the resume file")
    ap.add_argument("--live", action="store_true",
                    help="actually call the API. Requires --max-spend-usd.")
    ap.add_argument("--max-spend-usd", type=float, default=None,
                    help="hard cap. Checked before every request.")
    ap.add_argument("--limit", type=int, default=None, help="only the first N units")
    ap.add_argument("--estimate", action="store_true",
                    help="print the pre-flight cost estimate and exit")
    ap.add_argument("--effort", default=None,
                    help="override the frozen reasoning setting (this makes it a "
                         "different experiment; say so when you report it)")
    ap.add_argument("--sleep", type=float, default=0.0,
                    help="seconds between requests, for rate limits")
    a = ap.parse_args(argv)

    units = P.load_units(a.kind)
    if a.limit:
        units = units[:a.limit]

    if a.estimate:
        print(json.dumps(estimate(units, a.judge), indent=2))
        return 0

    out_path = pathlib.Path(a.out) if a.out else (
        HERE / "runs" / f"{a.judge}_{a.kind.lower()}.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = load_done(out_path)
    todo = [u for u in units if u["uid"] not in done]

    print(f"judge      : {a.judge}  ({P.JUDGE_CONFIG[a.judge]['provider']})")
    print(f"instrument : {P.INSTRUMENT_ID}  system {P.SYSTEM_SHA[:12]}  "
          f"schema {P.SCHEMA_SHA[:12]}")
    print(f"units      : {len(units)} total, {len(done)} already done, "
          f"{len(todo)} to run")
    print(f"output     : {out_path}")
    print(f"mode       : {'LIVE - this will spend your money' if a.live else 'DRY RUN - no network call'}")

    if not a.live:
        est = estimate(todo, a.judge)
        print("\nDry run. Nothing was sent. Pre-flight estimate for the remaining "
              "units:")
        print(json.dumps(est, indent=2))
        print("\nTo run for real, add:  --live --max-spend-usd <your cap>")
        return 0

    budget = Budget(a.max_spend_usd or 0.0, a.judge)
    ad = adapters.make(a.judge, live=True, effort=a.effort, budget=budget)
    print(f"cap        : ${budget.limit_usd:.2f}\n")

    n_ok = n_bad = 0
    with open(out_path, "a") as fh:
        for i, u in enumerate(todo, 1):
            rec = {"uid": u["uid"], "judge": a.judge,
                   "request_identity": P.request_identity(u),
                   "instrument": P.INSTRUMENT_ID}
            try:
                payload = ad.build_payload(u)
                body, secs = ad.send(payload)
                status, text, usage, meta = ad.parse(body)
                budget.charge(usage)
                rec.update({"status": status, "usage": usage, "meta": meta,
                            "seconds": round(secs, 3)})
                if status == "COMPLETE":
                    try:
                        rec["judgment"] = P.validate(json.loads(text))
                        n_ok += 1
                    except (json.JSONDecodeError, P.RubricError) as e:
                        # A schema-invalid response is DATA, not an error to hide.
                        rec["status"] = "SCHEMA_INVALID"
                        rec["schema_error"] = str(e)
                        n_bad += 1
                else:
                    n_bad += 1
            except adapters.Refused as e:
                print(f"\n{e}")
                break
            except adapters.TransportError as e:
                rec.update({"status": "TRANSPORT_ERROR", "error": str(e),
                            "possibly_billed": e.billable})
                n_bad += 1
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())      # survive a kill without losing paid work
            if i % 25 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}  ok={n_ok} other={n_bad}  "
                      f"est spend ${budget.spent_usd:.3f} / ${budget.limit_usd:.2f}")
            if a.sleep:
                time.sleep(a.sleep)

    print(f"\ndone. {n_ok} schema-valid, {n_bad} other outcomes retained.")
    print(f"estimated spend: ${budget.spent_usd:.4f} "
          f"({budget.input_tokens:,} in / {budget.output_tokens:,} out tokens)")
    print(f"next: python3 -I score_judgments.py --in {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
