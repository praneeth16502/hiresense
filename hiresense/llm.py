"""OpenAI-compatible LLM client with budgets, JSON repair, metering and an offline MockLLM.

Config from env: LLM_BASE_URL, LLM_MODEL, LLM_API_KEY (+ optional LLM_PRICE_IN_PER_M / OUT_PER_M).
If LLM_BASE_URL/LLM_MODEL are not set, MockLLM is used: it returns a deterministic answer
computed by the caller-supplied `fallback`, while metering the real prompt size, so cost and token
comparisons stay meaningful offline. Every call records purpose, tokens, cost and latency (never the
model's hidden reasoning).
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .config import Budget, LLMSettings


class BudgetExceeded(Exception):
    pass


class LLMError(Exception):
    pass


def est_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def parse_json(text: str):
    """Tolerant JSON extraction: strips code fences / prose around the first JSON object."""
    if text is None:
        raise ValueError("empty")
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start = t.find("{")
    depth = 0
    for i in range(start, len(t)) if start >= 0 else []:
        if t[i] == "{":
            depth += 1
        elif t[i] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(t[start:i + 1])
    raise ValueError("no JSON object found")


@dataclass
class Meter:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    ms: float = 0.0
    repairs: int = 0
    failures: int = 0
    by_purpose: dict = field(default_factory=dict)

    def to_dict(self):
        return {"calls": self.calls, "tokens_in": self.tokens_in, "tokens_out": self.tokens_out,
                "cost_usd": round(self.cost_usd, 6), "llm_ms": round(self.ms, 1), "repairs": self.repairs,
                "failures": self.failures, "by_purpose": self.by_purpose}


class BaseLLM:
    def __init__(self, settings: LLMSettings | None = None, budget: Budget | None = None):
        self.s = settings or LLMSettings()
        self.budget = budget or Budget()
        self.meter = Meter()
        self.events: list[dict] = []        # drained into the session trace

    @property
    def kind(self):
        return "mock" if isinstance(self, MockLLM) else f"openai-compatible:{self.s.model}"

    def _check_budget(self, prompt_tokens: int):
        m, b = self.meter, self.budget
        if m.calls >= b.max_llm_calls:
            raise BudgetExceeded(f"LLM call cap {b.max_llm_calls} reached")
        if m.tokens_in + m.tokens_out + prompt_tokens > b.max_tokens:
            raise BudgetExceeded(f"token cap {b.max_tokens} reached")
        if m.cost_usd >= b.max_cost_usd:
            raise BudgetExceeded(f"spend cap ${b.max_cost_usd} reached")

    def _record(self, purpose, tin, tout, ms, ok, note=""):
        m = self.meter
        m.calls += 1
        m.tokens_in += tin
        m.tokens_out += tout
        c = tin / 1e6 * self.s.price_in_per_m + tout / 1e6 * self.s.price_out_per_m
        m.cost_usd += c
        m.ms += ms
        bp = m.by_purpose.setdefault(purpose, {"calls": 0, "tokens": 0})
        bp["calls"] += 1
        bp["tokens"] += tin + tout
        self.events.append({"type": "llm_call", "purpose": purpose, "model": self.kind, "tokens_in": tin, "tokens_out": tout,
                            "cost_usd": round(c, 6), "ms": round(ms, 1), "ok": ok, "note": note})

    def chat_json(self, purpose: str, system: str, user: str, fallback=None, validate=None) -> dict:
        """Return a dict. One repair retry on malformed JSON or failed validation; then fallback."""
        self._check_budget(est_tokens(system + user))
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        for attempt in range(2):
            t0 = time.perf_counter()
            try:
                text, tin, tout = self._complete(msgs, purpose, fallback)
                ms = (time.perf_counter() - t0) * 1000
            except BudgetExceeded:
                raise
            except Exception as e:  # network / provider error
                self._record(purpose, est_tokens(system + user), 0, (time.perf_counter() - t0) * 1000, False, f"error: {e}")
                self.meter.failures += 1
                break
            try:
                obj = parse_json(text)
                if validate:
                    validate(obj)
                self._record(purpose, tin, tout, ms, True, "repaired" if attempt else "")
                return obj
            except Exception as e:
                self._record(purpose, tin, tout, ms, False, f"malformed output: {str(e)[:80]}")
                self.meter.repairs += 1
                msgs = msgs + [{"role": "assistant", "content": text[:2000]},
                               {"role": "user", "content": f"That was not valid for the schema ({str(e)[:120]}). Reply with ONLY the JSON object."}]
                try:
                    self._check_budget(est_tokens(json.dumps(msgs)))
                except BudgetExceeded:
                    break
        self.events.append({"type": "llm_fallback", "purpose": purpose, "note": "using deterministic fallback"})
        if fallback is None:
            raise LLMError(f"{purpose}: no valid output and no fallback")
        return fallback()

    def _complete(self, msgs, purpose, fallback):
        raise NotImplementedError


class OpenAICompatLLM(BaseLLM):
    """Any OpenAI-compatible /chat/completions endpoint: Groq, Ollama, OpenRouter, Claude's compatibility layer...

    Provider quirks are handled here, not in the agent:
      * optional params (temperature, response_format) are only sent when they are known to work;
        on a 400 the client drops the optional params one at a time and retries, so an unknown
        provider degrades to plain chat + our own JSON repair instead of failing;
      * Claude (api.anthropic.com/v1/): no temperature (rejected below 1 on current models), no
        json_object response_format (only strict json_schema is accepted), max_tokens always sent.
    """

    def _body(self, msgs):
        s = self.s
        body = {"model": s.model, "messages": msgs, "max_tokens": s.max_tokens}
        if s.temperature != "" and not s.is_claude:
            body["temperature"] = float(s.temperature)
        if s.json_mode == "on" or (s.json_mode == "auto" and not s.is_claude):
            body["response_format"] = {"type": "json_object"}
        return body

    def _complete(self, msgs, purpose, fallback):
        url = self.s.base_url.rstrip("/") + "/chat/completions"
        body = self._body(msgs)
        # Explicit User-Agent: Cloudflare-fronted providers (e.g. Groq) reject urllib's default
        # "Python-urllib/x.y" with HTTP 403 "error code: 1010".
        headers = {"Content-Type": "application/json", "User-Agent": "hiresense/1.0"}
        if self.s.api_key:
            headers["Authorization"] = f"Bearer {self.s.api_key}"
        if self.s.workspace_id:
            headers["anthropic-workspace-id"] = self.s.workspace_id
        optional = [k for k in ("response_format", "temperature", "top_p") if k in body]
        last = None
        for attempt in range(5):   # retries: transient errors / 429 backoff / dropping unsupported params
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.s.timeout_s) as r:
                    d = json.loads(r.read())
                text = d["choices"][0]["message"]["content"] or ""
                u = d.get("usage") or {}
                return text, u.get("prompt_tokens") or est_tokens(json.dumps(msgs)), u.get("completion_tokens") or est_tokens(text)
            except urllib.error.HTTPError as e:
                last = e
                detail = ""
                try:
                    detail = e.read().decode()[:300]
                except Exception:
                    pass
                if e.code == 400 and optional:
                    dropped = optional.pop(0)
                    body.pop(dropped, None)
                    self.events.append({"type": "llm_param_dropped", "purpose": purpose, "param": dropped, "provider_said": detail})
                    continue
                if e.code in (429, 500, 502, 503, 504, 529):
                    time.sleep(min(8, 1.5 * (attempt + 1)))
                    continue
                raise LLMError(f"HTTP {e.code}: {detail}")
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
                time.sleep(1.0 * (attempt + 1))
        raise LLMError(f"LLM request failed: {last}")


class MockLLM(BaseLLM):
    """Deterministic offline stand-in. `fail_next` lets tests inject malformed output."""

    def __init__(self, *a, fail_next: int = 0, **kw):
        super().__init__(*a, **kw)
        self.fail_next = fail_next

    def _complete(self, msgs, purpose, fallback):
        prompt = json.dumps(msgs)
        if self.fail_next > 0:
            self.fail_next -= 1
            return "Sure! Here is the answer: {not json", est_tokens(prompt), 12
        obj = fallback() if fallback else {}
        text = json.dumps(obj, default=str)
        return text, est_tokens(prompt), est_tokens(text)


def make_llm(budget: Budget | None = None, force_mock: bool = False, **kw) -> BaseLLM:
    s = LLMSettings()
    if s.enabled and not force_mock:
        return OpenAICompatLLM(s, budget)
    return MockLLM(s, budget, **kw)
