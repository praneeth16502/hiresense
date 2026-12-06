"""Check the live model before spending a run: provider, model, one tiny JSON call, latency and tokens.
Never prints the key. Exit code 1 if not configured or the call fails.

python scripts/check_llm.py
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hiresense.config import Budget, LLMSettings  # noqa: E402
from hiresense.llm import OpenAICompatLLM  # noqa: E402


def main():
    s = LLMSettings()
    if not s.enabled:
        print("No live model configured. Set LLM_BASE_URL, LLM_MODEL and LLM_API_KEY (see README / .env.example).")
        sys.exit(1)
    key = s.api_key
    print(f"provider: {s.base_url}\nmodel:    {s.model}\nkey:      {'set (' + str(len(key)) + ' chars, ends …' + key[-4:] + ')' if key else 'not set'}")
    llm = OpenAICompatLLM(s, Budget())
    t0 = time.perf_counter()
    try:
        out = llm.chat_json("smoke", "Reply with JSON only.", 'Return {"ok": true, "action": "finish"}.',
                            validate=lambda o: o.get("ok") is True or (_ for _ in ()).throw(ValueError("expected ok=true")))
    except Exception as e:
        print(f"FAILED: {e}")
        for ev in llm.events:
            print("  ", {k: v for k, v in ev.items() if k != "provider_said"} | ({"provider_said": ev["provider_said"][:160]} if ev.get("provider_said") else {}))
        sys.exit(1)
    ms = (time.perf_counter() - t0) * 1000
    m = llm.meter
    dropped = [e["param"] for e in llm.events if e["type"] == "llm_param_dropped"]
    print(f"OK: {out}  ·  {ms:.0f} ms  ·  {m.tokens_in}+{m.tokens_out} tokens" + (f"  ·  provider rejected {dropped}, retried without" if dropped else ""))


if __name__ == "__main__":
    main()
