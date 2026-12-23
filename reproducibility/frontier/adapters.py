#!/usr/bin/env python3
"""FRONTIER-v1.0 provider adapters.

Two adapters, one per provider. They differ ONLY in transport: endpoint, auth header,
request envelope, schema placement, reasoning parameter, and how a refusal, a
truncation and a usage record are spelled. The prompt, the schema's accepted value
set, the rubric and the post-processing are identical.

NO ADAPTER CAN REACH THE NETWORK unless the caller passed live=True explicitly
AND the caller supplied an explicit spending cap it has not yet reached. The
default is a dry run: everything downstream of the request - schema validation,
scoring, analysis - works offline, so you can exercise the whole pipeline before
spending anything. MockAdapter never touches the network under any circumstance.

Credentials are read from the environment ONLY (ANTHROPIC_API_KEY / OPENAI_API_KEY),
never from a file, a prompt, a log, an argument or a record. No adapter ever writes a
key, a key prefix, a key length or a key hash anywhere.
"""
from __future__ import annotations
import json, os, time, urllib.error, urllib.request

import frontier_protocol as P

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2026-10-21"
OPENAI_URL = "https://api.openai.com/v1/responses"
SCHEMA_NAME = "corr_v1_judgement"           # OpenAI requires a 1-64 char [A-Za-z0-9_-] name


class Refused(RuntimeError):
    """Raised when something would spend money without authorization."""


class TransportError(RuntimeError):
    def __init__(self, msg, status=None, billable=False):
        super().__init__(msg)
        self.status, self.billable = status, billable


# --------------------------------------------------------------------- base
class Adapter:
    provider = model = None
    live = False

    def __init__(self, model, cfg, live=False, effort="low",
                 max_output=P.MAX_OUTPUT_TOKENS, timeout=300, budget=None):
        self.model, self.cfg, self.effort = model, cfg, effort
        self.max_output, self.timeout = max_output, timeout
        self.live = bool(live)
        # The caller must opt in to spending twice: once by asking for live
        # transport, and once by naming a cap. An unset cap is not "unlimited",
        # it is a refusal.
        self.budget = budget
        if self.live and (budget is None or budget.limit_usd <= 0):
            raise Refused(
                "REFUSED: live transport requires an explicit positive spending "
                "cap. Pass --max-spend-usd. No cap, no network call, no spend.")

    # ---- the parts a subclass supplies
    def build_payload(self, unit): raise NotImplementedError
    def _headers(self): raise NotImplementedError
    def _url(self): raise NotImplementedError
    def parse(self, body): raise NotImplementedError

    # ---- the part nobody overrides
    def send(self, payload):
        if not self.live:
            raise Refused("REFUSED: adapter is not live. No network call was attempted.")
        if self.budget is not None and self.budget.exhausted():
            raise Refused(
                f"REFUSED: spending cap of ${self.budget.limit_usd:.2f} reached "
                f"(estimated ${self.budget.spent_usd:.4f} so far). Stopping before "
                f"the next request. Raise --max-spend-usd and resume to continue.")
        key = os.environ.get(self.ENV_KEY)
        if not key:
            raise Refused(
                f"REFUSED: {self.ENV_KEY} is not set in the environment. This is "
                f"YOUR key and YOUR spend; this project ships no credentials and "
                f"proxies no account.")
        req = urllib.request.Request(
            self._url(), method="POST",
            data=json.dumps(payload).encode(),
            headers={**self._headers(key), "content-type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode()), time.time() - t0
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors="replace")[:600]
            # 4xx other than 429 is a rejected request: not billed.
            # 429 and 5xx may follow partial server work; treat as possibly billed.
            raise TransportError(f"HTTP {e.code}: {_scrub(raw)}", status=e.code,
                                 billable=e.code == 429 or e.code >= 500)
        except Exception as e:
            raise TransportError(f"{type(e).__name__}: {_scrub(str(e))[:300]}",
                                 billable=True)


def _scrub(s: str) -> str:
    """Belt and braces: never let an echoed key reach a log."""
    out = []
    for tok in s.split():
        if tok.startswith(("sk-", "sk_")) or len(tok) > 60 and tok.isalnum():
            out.append("<redacted>")
        else:
            out.append(tok)
    return " ".join(out)


# ---------------------------------------------------------------- anthropic
class AnthropicAdapter(Adapter):
    provider = "anthropic"
    ENV_KEY = "ANTHROPIC_API_KEY"

    def _url(self):
        return ANTHROPIC_URL

    def _headers(self, key):
        return {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}

    def build_payload(self, unit):
        # APPROVED 2026-12-20: thinking OFF via {"type": "between_tools"}.
        # On claude-sonnet-5-5 this is the lowest thinking setting and is the
        # documented replacement for {"type": "disabled"}, which returns 400.
        # The model does no extended thinking. Its only other effect is that short
        # progress notes written BETWEEN TOOL CALLS come back as thinking blocks --
        # and this request sends no tools, so there are none.
        #
        # Every documented 400 for between_tools is avoided by construction:
        #   * effort is "low" (400 only at xhigh/max)
        #   * the thinking object carries "type" and nothing else
        #     (display / budget_tokens / block_binding beside it is a 400)
        #   * effort is set once at the top level; no per-message effort change
        #   * the body is never re-sent to another model (no fallback, no router)
        th = self.cfg["reasoning"]["configured"]
        payload = {
            "model": self.model,
            "max_tokens": self.max_output,
            "system": P.SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": P.build_user(unit)}],
            "thinking": dict(th),
            "output_config": {
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": P.anthropic_schema()},
            },
            # NO temperature, NO top_p, NO top_k: non-default sampling returns 400.
            # NO tools and NO tool_choice: forced tool_choice returns 400, and
            #   between_tools needs no tools to mean "do not think".
            # NO fallbacks: a server-side fallback re-serves the SAME body on another
            #   model, every one of which rejects between_tools; and a silent model
            #   substitution would corrupt the one-judge-one-population correspondence.
        }
        assert set(payload["thinking"]) == {"type"}, \
            "between_tools takes no sibling field inside `thinking`"
        assert payload["output_config"]["effort"] in ("low", "medium", "high"), \
            "between_tools returns 400 at effort xhigh/max"
        return payload

    def parse(self, body):
        stop = body.get("stop_reason")
        u = body.get("usage") or {}
        usage = {"input_tokens": u.get("input_tokens", 0),
                 "output_tokens": u.get("output_tokens", 0),
                 "cached_input_tokens": u.get("cache_read_input_tokens", 0),
                 "reasoning_tokens": None}   # Anthropic bills thinking inside output_tokens
        meta = {"stop_reason": stop, "model_returned": body.get("model"),
                "stop_details": body.get("stop_details"), "id": body.get("id")}
        if stop == "refusal":
            return "REFUSAL", None, usage, meta
        if stop == "max_tokens":
            return "TRUNCATED", None, usage, meta
        text = "".join(b.get("text", "") for b in body.get("content", [])
                       if b.get("type") == "text")
        meta["raw"] = text[:3000]
        return "COMPLETE", text, usage, meta


# ------------------------------------------------------------------- openai
class OpenAIAdapter(Adapter):
    provider = "openai"
    ENV_KEY = "OPENAI_API_KEY"

    def _url(self):
        return OPENAI_URL

    def _headers(self, key):
        return {"authorization": f"Bearer {key}"}

    def build_payload(self, unit):
        return {
            "model": self.model,
            "max_output_tokens": self.max_output,
            "instructions": P.SYSTEM_PROMPT,
            "input": [{"role": "user", "content": P.build_user(unit)}],
            # APPROVED 2026-12-20 for gpt-6.1-terra: reasoning.effort "none".
            # The model page lists "none" among the supported values for THIS model.
            # gpt-6.2-sol rejects it, which is why that model is not the one selected.
            "reasoning": dict(self.cfg["reasoning"]["configured"]),
            "text": {"format": {"type": "json_schema", "name": SCHEMA_NAME,
                                "strict": True, "schema": P.openai_schema()}},
            "store": False,                          # no application-state retention
            # NO temperature, NO top_p: not documented as accepted on these models.
        }

    def parse(self, body):
        u = body.get("usage") or {}
        usage = {
            "input_tokens": u.get("input_tokens", 0),
            "output_tokens": u.get("output_tokens", 0),
            "cached_input_tokens": (u.get("input_tokens_details") or {}).get("cached_tokens", 0),
            "reasoning_tokens": (u.get("output_tokens_details") or {}).get("reasoning_tokens"),
        }
        status = body.get("status")
        inc = (body.get("incomplete_details") or {}).get("reason")
        meta = {"status": status, "incomplete_reason": inc,
                "model_returned": body.get("model"), "id": body.get("id")}
        # A refusal content part can appear even when status == "completed".
        texts = []
        for item in body.get("output", []):
            for c in (item.get("content") or []):
                if c.get("type") == "refusal":
                    meta["refusal"] = c.get("refusal", "")[:300]
                    return "REFUSAL", None, usage, meta
                if c.get("type") in ("output_text", "text"):
                    texts.append(c.get("text", ""))
        if status == "incomplete":
            meta["raw"] = "".join(texts)[:3000]
            return ("TRUNCATED" if inc == "max_output_tokens" else "INCOMPLETE",
                    None, usage, meta)
        text = "".join(texts)
        meta["raw"] = text[:3000]
        return "COMPLETE", text, usage, meta


# --------------------------------------------------------------------- mock
class MockAdapter(Adapter):
    """Offline integration transport. Physically cannot reach the network."""
    provider = "mock"
    ENV_KEY = "MOCK_NO_KEY_REQUIRED"

    def __init__(self, inner, script):
        self.inner, self.script, self.i = inner, list(script), 0
        self.model, self.cfg = inner.model, inner.cfg
        self.effort, self.max_output = inner.effort, inner.max_output
        self.provider = inner.provider
        self.live = False
        self.sent = []

    def build_payload(self, unit):
        return self.inner.build_payload(unit)

    def parse(self, body):
        return self.inner.parse(body)

    def send(self, payload):
        self.sent.append(payload)
        item = self.script[self.i % len(self.script)]
        self.i += 1
        if isinstance(item, Exception):
            raise item
        return item, 0.01


ADAPTERS = {"anthropic": AnthropicAdapter, "openai": OpenAIAdapter}


def make(model, live=False, effort=None, **kw):
    """Build the adapter for `model` using its FROZEN configured settings.

    `effort` defaults to the setting this study actually ran, so a caller cannot
    silently reproduce the study at a different reasoning depth and report it as
    the same experiment. Override it deliberately if you mean to.
    """
    if model not in P.JUDGE_CONFIG:
        raise SystemExit(
            f"unknown judge {model!r}. The study ran: "
            f"{', '.join(sorted(P.JUDGE_CONFIG))}. Adding another model is a new "
            f"experiment, not a reproduction, and should be reported as one.")
    cfg = P.JUDGE_CONFIG[model]
    if effort is None:
        effort = cfg.get("effort") or "low"
    return ADAPTERS[cfg["provider"]](model, cfg, live=live, effort=effort, **kw)
