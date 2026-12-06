"""Tool implementations shared by the MCP server and the in-process gateway.

The agent always talks to tools through a Gateway, so the same loop runs over real MCP (stdio)
or in-process (fast tests). Both gateways return the same JSON.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .config import PROFILES_PATH, ROOT
from .profiles import ProfileStore
from .search import Index
from .state import StateStore


class ToolError(Exception):
    pass


def _clean_raw(raw: dict) -> dict:
    """Copy of the raw profile with injected sentences removed from free text."""
    from .sanitize import clean_text
    r = json.loads(json.dumps(raw))
    if isinstance(r.get("summary"), str):
        r["summary"] = clean_text(r["summary"])[0]
    for j in r.get("jobs") or []:
        if isinstance(j, dict) and isinstance(j.get("description"), str):
            j["description"] = clean_text(j["description"])[0]
    return r


def profile_to_wire(p) -> dict:
    from dataclasses import asdict
    return {"id": p.id, "name": p.name, "title": p.title, "city": p.city, "years_field": p.years_field,
            "years_jobs": p.years_jobs, "years": p.years, "years_status": p.years_status, "has_jobs": p.has_jobs,
            "flags": p.flags, "injection_removed": len(p.injected), "dup_of": p.dup_of,
            "units": [asdict(u) for u in p.units], "raw": _clean_raw(p.raw)}


def profile_from_wire(d: dict):
    from .profiles import Profile, Unit
    return Profile(id=d["id"], raw=d["raw"], name=d.get("name"), title=d.get("title"), city=d.get("city"),
                   years_field=d.get("years_field"), years_jobs=d.get("years_jobs"), years=d.get("years"),
                   years_status=d.get("years_status", "missing"), has_jobs=d.get("has_jobs", False),
                   units=[Unit(**u) for u in d.get("units", [])], flags=list(d.get("flags", [])),
                   injected=["(removed)"] * int(d.get("injection_removed", 0)), dup_of=d.get("dup_of"))


class Tools:
    def __init__(self, profiles_path: str | Path = PROFILES_PATH, state: StateStore | None = None):
        self.store = ProfileStore.from_file(profiles_path)
        self.index = Index(self.store)
        self.state = state or StateStore()

    def search_profiles(self, skill_groups: list[list[str]], mode: str = "synonyms", order: list[str] | None = None,
                        cities: list[str] | None = None, min_years: float | None = None, limit: int = 15,
                        exclude: list[str] | None = None) -> dict:
        if mode not in ("literal", "synonyms", "adjacent"):
            raise ToolError(f"bad mode {mode!r}")
        if not isinstance(skill_groups, list) or not all(isinstance(g, list) for g in skill_groups):
            raise ToolError("skill_groups must be a list of lists")
        limit = max(1, min(int(limit), 50))
        return self.index.search(skill_groups, mode, order, cities, min_years, limit, exclude)

    def read_profile(self, profile_id: str) -> dict:
        p = self.store.get(profile_id)
        if not p:
            raise ToolError(f"profile {profile_id} not found")
        return profile_to_wire(p)

    def save_shortlist(self, session_id: str, shortlist: dict, approval_token: str) -> dict:
        ok, why = self.state.consume_approval(approval_token, session_id, "save_shortlist", shortlist)
        if not ok:
            raise ToolError(f"save refused: {why}. A human must approve this exact shortlist first.")
        self.state.save_shortlist(session_id, shortlist, approval_token)
        out = ROOT / "outputs" / "saved_shortlists"
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{session_id}.json").write_text(json.dumps(shortlist, indent=1, default=str))
        return {"saved": True, "session_id": session_id, "at": time.time()}


class InProcessGateway:
    name = "in-process"

    def __init__(self, tools: Tools):
        self.tools = tools

    def call(self, tool: str, args: dict) -> dict:
        fn = getattr(self.tools, tool, None)
        if fn is None or tool.startswith("_"):
            raise ToolError(f"unknown tool {tool}")
        return fn(**args)
