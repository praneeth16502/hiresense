"""Central settings. Everything that matters for reproducibility or spend lives here."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

AS_OF = os.getenv("HIRESENSE_AS_OF", "2026-12")          # recency is judged from this month
RECENT_YEARS = int(os.getenv("HIRESENSE_RECENT_YEARS", "5"))


def ym_index(s: str | None) -> int | None:
    """'2024-03' -> months since year 0. Returns None if unparseable."""
    if not s or not isinstance(s, str):
        return None
    try:
        y, m = s.strip()[:7].split("-")
        y, m = int(y), int(m)
        if not (1950 <= y <= 2100 and 1 <= m <= 12):
            return None
        return y * 12 + m - 1
    except Exception:
        return None


AS_OF_IDX = ym_index(AS_OF)
RECENT_CUTOFF_IDX = AS_OF_IDX - RECENT_YEARS * 12


@dataclass
class Budget:
    max_steps: int = int(os.getenv("HIRESENSE_MAX_STEPS", "18"))
    max_llm_calls: int = int(os.getenv("HIRESENSE_MAX_LLM_CALLS", "60"))
    max_tokens: int = int(os.getenv("HIRESENSE_MAX_TOKENS", "120000"))
    max_cost_usd: float = float(os.getenv("HIRESENSE_MAX_COST_USD", "0.50"))
    max_assess_per_step: int = 12


@dataclass
class LLMSettings:
    base_url: str = field(default_factory=lambda: os.getenv("LLM_BASE_URL", ""))
    model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", ""))
    api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""))
    # USD per 1M tokens. Free tiers are $0, but we still report a "list price" cost so the
    # baseline-vs-improved comparison means something. Defaults are illustrative.
    price_in_per_m: float = field(default_factory=lambda: float(os.getenv("LLM_PRICE_IN_PER_M", "0.15")))
    price_out_per_m: float = field(default_factory=lambda: float(os.getenv("LLM_PRICE_OUT_PER_M", "0.60")))
    timeout_s: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT_S", "60")))
    # Optional knobs. Unset = not sent (some providers reject them, e.g. Claude rejects temperature < 1).
    temperature: str = field(default_factory=lambda: os.getenv("LLM_TEMPERATURE", ""))
    max_tokens: int = field(default_factory=lambda: int(os.getenv("LLM_MAX_TOKENS", "2048")))
    json_mode: str = field(default_factory=lambda: os.getenv("LLM_JSON_MODE", "auto"))   # auto | on | off
    workspace_id: str = field(default_factory=lambda: os.getenv("LLM_WORKSPACE_ID", ""))  # Claude org-scoped keys only

    @property
    def is_claude(self) -> bool:
        return "anthropic.com" in self.base_url

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.model)


DB_PATH = Path(os.getenv("HIRESENSE_DB", str(ROOT / "hiresense_state.db")))
PROFILES_PATH = Path(os.getenv("HIRESENSE_PROFILES", str(DATA_DIR / "profiles.json")))
