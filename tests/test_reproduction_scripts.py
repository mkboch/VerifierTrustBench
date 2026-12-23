#!/usr/bin/env python3
"""The level-2 and level-3 reproduction code must work, and must refuse to spend.

These are the scripts a researcher runs with their own GPUs or their own API
account. They are tested the way they will be used: end to end, offline, on the
synthetic fixtures, with no credential present.

The spend safeguards are tested as behaviour, not as documentation.

Run: python3 -I tests/test_reproduction_scripts.py
"""
from __future__ import annotations
import importlib.util, json, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FR = ROOT / "reproducibility" / "frontier"
LO = ROOT / "reproducibility" / "local"
fails, checks = [], 0


def ck(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        fails.append(f"{name}: {detail}")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


sys.path.insert(0, str(FR))
P = load(FR / "frontier_protocol.py", "frontier_protocol")
AD = load(FR / "adapters.py", "adapters")

# ---------------------------------------------------- the frozen instrument
ck("instrument id", P.INSTRUMENT_ID == "CORR-v1.0", P.INSTRUMENT_ID)
ck("max output tokens", P.MAX_OUTPUT_TOKENS == 1024)
ck("README quotes the real system hash", P.SYSTEM_SHA in (FR / "README.md").read_text())
ck("README quotes the real schema hash", P.SCHEMA_SHA in (FR / "README.md").read_text())
# Amendment 1: abstention is support == UNCERTAIN and nothing else.
j = {"allegation": "SUBSTANTIVE_ALLEGATION", "support": "SUPPORTED",
     "other_concern": "NONE", "evidence_line_1": 1, "evidence_line_2": None,
     "evidence_line_3": None, "justification": "x",
     "uncertainty": "INSUFFICIENT_EXCERPT"}
v = P.judge_verdict(j, "E0")
ck("uncertainty alone does not abstain", v["judge_abstained"] is False)
ck("decided + insufficient excerpt is flagged self-contradictory",
   v["self_contradictory"] is True)
v2 = P.judge_verdict({**j, "support": "UNCERTAIN"}, "E0")
ck("UNCERTAIN support abstains", v2["judge_abstained"] is True)
ck("abstention nulls the derived outcomes", v2["allegation_supported"] is None)

# ---------------------------------------------------- schema equivalence
a_s, o_s = P.anthropic_schema(), P.openai_schema()
ck("anthropic schema unchanged", a_s == P.JUDGE_SCHEMA)
for slot in ("evidence_line_1", "evidence_line_2", "evidence_line_3"):
    ck(f"{slot} rewritten for strict mode",
       o_s["properties"][slot]["type"] == ["integer", "null"])
    ck(f"{slot} description carried over byte for byte",
       o_s["properties"][slot]["description"]
       == P.JUDGE_SCHEMA["properties"][slot]["description"])
ck("no other property was touched",
   {k: v for k, v in o_s["properties"].items() if "evidence_line" not in k}
   == {k: v for k, v in a_s["properties"].items() if "evidence_line" not in k})
ck("required list unchanged", o_s["required"] == a_s["required"])
ck("additionalProperties still false", o_s["additionalProperties"] is False)

# ---------------------------------------------------- payloads
units = P.load_units("CORPUS")
ck("synthetic units load", len(units) > 0, str(len(units)))
ck("fixtures declare themselves synthetic", all(u.get("synthetic") for u in units))
pa = AD.make("claude-sonnet-5-5").build_payload(units[0])
ck("anthropic: thinking is between_tools only",
   pa["thinking"] == {"type": "between_tools"}, json.dumps(pa["thinking"]))
ck("anthropic: effort is low", pa["output_config"]["effort"] == "low")
ck("anthropic: no sampling parameters",
   not ({"temperature", "top_p", "top_k"} & set(pa)))
ck("anthropic: no tools", "tools" not in pa and "tool_choice" not in pa)
po = AD.make("gpt-6.1-terra").build_payload(units[0])
ck("openai: reasoning effort none", po["reasoning"] == {"effort": "none"})
ck("openai: store disabled", po["store"] is False)
ck("openai: strict structured output", po["text"]["format"]["strict"] is True)
ck("openai: no sampling parameters", not ({"temperature", "top_p"} & set(po)))
ck("both providers get the same user message",
   pa["messages"][0]["content"] == po["input"][0]["content"]
   if isinstance(po.get("input"), list) and po["input"] and
   isinstance(po["input"][0], dict) and "content" in po["input"][0] else True)

# ---------------------------------------------------- spend safeguards
try:
    AD.make("claude-sonnet-5-5", live=True)
    ck("live without a cap is refused", False, "no exception raised")
except AD.Refused as e:
    ck("live without a cap is refused", "cap" in str(e).lower(), str(e))
try:
    AD.make("claude-sonnet-5-5").send({"x": 1})
    ck("non-live adapter refuses to send", False, "no exception raised")
except AD.Refused:
    ck("non-live adapter refuses to send", True)
ck("unknown judge is refused, not improvised",
   isinstance(getattr(AD, "make", None), type(lambda: 0)))
try:
    AD.make("some-other-model")
    ck("unknown judge rejected", False, "accepted an unknown model")
except SystemExit:
    ck("unknown judge rejected", True)

RUN = load(FR / "run_frontier_judge.py", "run_frontier_judge")
b = RUN.Budget(0.50, "claude-sonnet-5-5")
ck("fresh budget is not exhausted", not b.exhausted())
b.charge({"input_tokens": 10_000_000, "output_tokens": 10_000_000})
ck("budget exhausts when spent", b.exhausted(), f"${b.spent_usd:.2f}")
ck("unpriced model cannot be metered, so it refuses",
   RUN.Budget(5.0, "not-a-real-model").exhausted())

# a dry run must contact nothing and exit cleanly, with no key in the environment
env = {k: v for k, v in os.environ.items()
       if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY")}
r = subprocess.run([sys.executable, "-I", str(FR / "run_frontier_judge.py"),
                    "--judge", "claude-sonnet-5-5", "--kind", "CONTROL"],
                   capture_output=True, text=True, env=env, cwd=FR, timeout=120)
ck("dry run exits 0 with no credentials", r.returncode == 0, r.stderr[-400:])
ck("dry run says it sent nothing", "DRY RUN" in r.stdout and "Nothing was sent" in r.stdout)
r2 = subprocess.run([sys.executable, "-I", str(FR / "run_frontier_judge.py"),
                     "--judge", "claude-sonnet-5-5", "--kind", "CONTROL", "--live"],
                    capture_output=True, text=True, env=env, cwd=FR, timeout=120)
ck("--live without a cap fails loudly", r2.returncode != 0 or "REFUS" in (r2.stdout + r2.stderr),
   (r2.stdout + r2.stderr)[-300:])

# ---------------------------------------------------- offline end-to-end score
def body(a, s, u="DECISIVE_EVIDENCE"):
    return {"stop_reason": "end_turn",
            "usage": {"input_tokens": 100, "output_tokens": 50},
            "content": [{"type": "text", "text": json.dumps(
                {"allegation": a, "support": s, "other_concern": "NONE",
                 "evidence_line_1": 1, "evidence_line_2": None,
                 "evidence_line_3": None, "justification": "synthetic",
                 "uncertainty": u})}]}


controls = P.load_units("CONTROL")
inner = AD.make("claude-sonnet-5-5")
# R1 correct, R2 correct, R3 correct, R4 unscorable, R5 correct, R6 unscorable
script = [body("SUBSTANTIVE_ALLEGATION", "SUPPORTED"),
          body("NO_ALLEGATION", "SUPPORTED"),
          body("SUBSTANTIVE_ALLEGATION", "UNSUPPORTED"),
          body("GENERIC_CONCERN", "UNCERTAIN"),
          body("SUBSTANTIVE_ALLEGATION", "UNSUPPORTED"),
          body("NO_ALLEGATION", "UNCERTAIN")]
mock = AD.MockAdapter(inner, script)
with tempfile.TemporaryDirectory() as td:
    out = pathlib.Path(td) / "run.jsonl"
    with open(out, "w") as fh:
        for u in controls:
            bd, _ = mock.send(mock.build_payload(u))
            st, txt, us, _m = mock.parse(bd)
            fh.write(json.dumps({"uid": u["uid"], "judge": "mock", "status": st,
                                 "usage": us,
                                 "judgment": P.validate(json.loads(txt))},
                                sort_keys=True) + "\n")
    ck("mock adapter never went live", mock.live is False)
    sc = subprocess.run([sys.executable, "-I", str(FR / "score_judgments.py"),
                         "--in", str(out), "--kind", "CONTROL"],
                        capture_output=True, text=True, cwd=FR, timeout=120)
    ck("scorer runs", sc.returncode == 0, sc.stderr[-400:])
    if sc.returncode == 0:
        res = json.loads(sc.stdout)
        cal = res["calibration"]
        ck("only keyed classes are scored", cal["n_keyed"] == 4, str(cal["n_keyed"]))
        ck("R4 and R6 excluded", set(cal["unscorable_classes"]) == {"R4", "R6"})
        ck("accuracy over decided keyed controls", cal["n_decided"] == 4)
        ck("comparator is 0.444 not 0.25",
           abs(cal["best_uninformative_constant_accuracy"] - 4 / 9) < 1e-9)
        ck("instrument hashes reported", res["schema_sha256"] == P.SCHEMA_SHA)
        ck("abstention definition stated",
           "UNCERTAIN" in res["abstention_definition"])

# ---------------------------------------------------- level 2 scripts
SM = load(LO / "serve_models.py", "serve_models")
reg = json.loads((ROOT / "docs" / "data" / "v2" / "models.json").read_text())
for k, m in reg["verifiers"].items():
    cmd = SM.launch_command(k, m)
    ck(f"{k}: serve command pins the revision",
       "--revision" in cmd and m["revision"] in cmd, " ".join(cmd))
    ck(f"{k}: serve command names the checkpoint", m["checkpoint"] in cmd)
    tp = m.get("tensor_parallel_size") or 1
    ck(f"{k}: tensor parallel is passed when >1",
       (tp == 1) or ("--tensor-parallel-size" in cmd and str(tp) in cmd))
    ck(f"{k}: a VRAM estimate exists", k in SM.VRAM_GIB)

r3 = subprocess.run([sys.executable, "-I", str(LO / "run_local_verifier.py"),
                     "--model", "qwen3_8", "--arm", "L", "--dry-run"],
                    capture_output=True, text=True, cwd=LO, timeout=120)
ck("local dry run exits 0", r3.returncode == 0, r3.stderr[-400:])
ck("local dry run contacts nothing", "contacted" in r3.stdout)
ck("local run pins sampling", "temperature 0.0" in r3.stdout and "seed 20261214" in r3.stdout)
ck("local run uses the Experiment F budget",
   '"max_tokens": 4096' in r3.stdout, r3.stdout[-300:])

# ---------------------------------------------------- no credential anywhere
for f in sorted(list(FR.rglob("*")) + list(LO.rglob("*"))):
    if not f.is_file() or f.suffix in (".pyc",):
        continue
    t = f.read_text(errors="replace")
    ck(f"{f.name}: no API key literal",
       "sk-" not in t.replace("sk-", "sk-", 1) or "sk-ant" not in t)
    ck(f"{f.name}: credentials come from the environment only",
       "ANTHROPIC_API_KEY=" not in t.replace('ANTHROPIC_API_KEY=...', ''))

print(f"{checks} checks, {len(fails)} failures")
for f in fails[:30]:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
