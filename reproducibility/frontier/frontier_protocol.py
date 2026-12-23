#!/usr/bin/env python3
"""FRONTIER-v1.0 - the frozen configuration for the API-based AI-judge evaluation.

This is the public, standalone form of the protocol used in the study. The
instrument (CORR-v1.0, in rubric_corr_v1.py) is imported verbatim, not
reimplemented: this module adds no prompt text, no field and no criterion. Only
transport differs between the two providers.

FROZEN 2026-12-20, before any API call and before any outcome existed.

WHAT IS NOT IDENTICAL TO LOCAL GENERATION, AND CANNOT BE
--------------------------------------------------------
  * temperature / top_p. The local judges ran at temperature 0.0, top_p 1.0 with a
    fixed seed. Neither provider accepts pinned sampling on these models, so
    determinism is NOT claimed for the API judges. Run-to-run variation is
    unmeasured unless you buy replicate passes.
  * reasoning. The local judges had thinking disabled. The API judges were run at
    the lowest reasoning setting each model accepts, which is not "off" in the
    same sense. This is a real difference in how the instrument operates and must
    appear in any comparison of API judges against local judges.
  * tokenizer and serving stack differ throughout.

CREDENTIALS
-----------
Read from the environment only: ANTHROPIC_API_KEY and OPENAI_API_KEY. They are
YOUR keys and your spend. Nothing in this repository contains, proxies or
transmits anyone else's credentials, and no key, key prefix, key length or key
hash is ever written to a record, a log or an output file.
"""
from __future__ import annotations
import hashlib, json, os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from rubric_corr_v1 import (  # noqa: E402  the FROZEN instrument, imported not copied
    SCHEMA_ID, JUDGE_SCHEMA, SYSTEM_PROMPT, FIELDS, ALLEGATION, SUPPORT, OTHER,
    UNCERTAINTY, build_user, validate, cited_lines, judge_verdict, RubricError,
)

PROTOCOL_ID = "FRONTIER-v1.0"
INSTRUMENT_ID = SCHEMA_ID                      # "CORR-v1.0"
MAX_OUTPUT_TOKENS = 1024                       # identical to the local run's cap

# The exact judge configurations the study used. Reproducing the study means
# using these; changing them is a different experiment and should be reported so.
JUDGE_CONFIG = {
    "claude-sonnet-5-5": {
        "provider": "anthropic",
        "reasoning": {"configured": {"type": "between_tools"}},
        "effort": "low",
        "tools": None,
        "note": "between_tools is the lowest thinking setting this model accepts. "
                "It returns 400 at effort xhigh/max, takes no sibling field inside "
                "`thinking`, and forbids per-message effort changes. No tools are "
                "sent, so there are no between-tool progress notes either.",
    },
    "gpt-6.1-terra": {
        "provider": "openai",
        "reasoning": {"configured": {"effort": "none"}},
        "effort": None,
        "tools": None,
        "note": "This model accepts reasoning effort 'none'. Other models in the "
                "family reject it, which is why this one was selected.",
    },
}

# Population of the original study, for scale and cost comparison only. Your own
# run's size depends on the units file you supply.
N_CORPUS, N_CONTROL, N_TOTAL = 1192, 120, 1312

# Published per-million-token list prices at the time of the study, used only for
# the pre-flight estimate. Check your provider's current pricing before spending.
PRICING_USD_PER_MTOK = {
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00},
    "gpt-6.1-terra": {"input": 1.25, "output": 10.00},
}


def units_file(kind="CORPUS"):
    """Where YOUR evaluation units live. Set VTB_UNITS_FILE / VTB_CONTROLS_FILE.

    The study's own units embed manuscript excerpts and are restricted; they are
    not in this repository and are not reconstructable from it. Synthetic
    fixtures that exercise the entire pipeline ship in fixtures/ and need no
    restricted material at all.
    """
    var = "VTB_UNITS_FILE" if kind == "CORPUS" else "VTB_CONTROLS_FILE"
    val = os.environ.get(var)
    if val:
        return pathlib.Path(val)
    return HERE / "fixtures" / ("synthetic_units.jsonl" if kind == "CORPUS"
                                else "synthetic_controls.jsonl")


def load_units(kind="CORPUS"):
    f = units_file(kind)
    if not f.exists():
        raise SystemExit(f"units file not found: {f}\n"
                         f"Set VTB_UNITS_FILE (or VTB_CONTROLS_FILE), or run "
                         f"against the synthetic fixtures in {HERE / 'fixtures'}.")
    return [json.loads(l) for l in open(f) if l.strip()]


# ----------------------------------------------------------------- hashing
def sha(obj) -> str:
    if isinstance(obj, (dict, list)):
        obj = json.dumps(obj, sort_keys=True, separators=(",", ":"))
    if isinstance(obj, str):
        obj = obj.encode()
    return hashlib.sha256(obj).hexdigest()


SYSTEM_SHA = sha(SYSTEM_PROMPT)
SCHEMA_SHA = sha(JUDGE_SCHEMA)


def request_identity(unit) -> str:
    """Model-independent identity of one evaluation request.

    Binds the instrument (system prompt + schema) to the rendered user message.
    This is what shows that two judges saw the same thing: a chat-templated
    prompt hash is necessarily model-specific, so the template-free pair hash is
    the only cross-engine identity available.
    """
    return sha(SYSTEM_SHA + "|" + SCHEMA_SHA + "|" + sha(build_user(unit)))


# ------------------------------------------------- transport schema adaptation
def anthropic_schema() -> dict:
    """Anthropic accepts the frozen schema unchanged. No adaptation."""
    return json.loads(json.dumps(JUDGE_SCHEMA))


def openai_schema() -> dict:
    """OpenAI Structured Outputs with strict: true.

    ONE transport-level rewrite, applied only to the three nullable integer slots:

        {"anyOf": [{"type": "integer"}, {"type": "null"}], "description": D}
                                 becomes
        {"type": ["integer", "null"], "description": D}

    Both forms accept exactly {any JSON integer} u {null} and reject everything
    else. The description is carried over byte for byte. No enum, no required
    list, no additionalProperties and no field name is touched. The equivalence is
    proven rather than asserted: tests/test_schema_equivalence.py enumerates a
    probe set covering integers, null, floats, numeric strings, booleans, arrays
    and objects and asserts the two forms accept and reject identically.
    """
    s = json.loads(json.dumps(JUDGE_SCHEMA))
    for k, v in s["properties"].items():
        if "anyOf" in v:
            opts = [o["type"] for o in v["anyOf"]]
            assert sorted(opts) == ["integer", "null"], (k, opts)
            s["properties"][k] = {"type": ["integer", "null"],
                                  "description": v["description"]}
    return s


SCHEMA_ADAPTATIONS = {
    "anthropic": {"adapted": False, "rewrites": []},
    "openai": {"adapted": True,
               "rewrites": [{"fields": ["evidence_line_1", "evidence_line_2",
                                        "evidence_line_3"],
                             "from": '{"anyOf":[{"type":"integer"},{"type":"null"}]}',
                             "to": '{"type":["integer","null"]}',
                             "accepted_value_set": "unchanged: integer | null",
                             "proof": "tests/test_schema_equivalence.py"}]},
}
