"""MCP server exposing search_profiles, read_profile and save_shortlist over stdio.

Run:  python -m hiresense.mcp_server        (env HIRESENSE_PROFILES / HIRESENSE_DB pick data + state)
Works with the official `mcp` Python SDK v1 (FastMCP) and v2 (MCPServer).
"""
from __future__ import annotations

import json

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

from .tools import Tools, ToolError

server = _Server("hiresense")
_tools: Tools | None = None


def tools() -> Tools:
    global _tools
    if _tools is None:
        _tools = Tools()
    return _tools


def _wrap(fn, **kw) -> str:
    try:
        return json.dumps({"ok": True, "data": fn(**kw)}, default=str)
    except ToolError as e:
        return json.dumps({"ok": False, "error": str(e)})
    except Exception as e:  # never crash the server on bad input
        return json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"})


@server.tool()
def search_profiles(skill_groups: list[list[str]], mode: str = "synonyms", order: list[str] | None = None,
                    cities: list[str] | None = None, min_years: float | None = None, limit: int = 15,
                    exclude: list[str] | None = None) -> str:
    """Search candidate profiles. skill_groups: list of any-of groups of canonical skills, e.g. [["java"],["kafka"]].
    mode: literal | synonyms | adjacent. order: rank only profiles mentioning order[0] (rarest-first search).
    cities / min_years are soft filters (unknown values pass). Returns ids, light metadata and skill document frequencies."""
    return _wrap(tools().search_profiles, skill_groups=skill_groups, mode=mode, order=order, cities=cities,
                 min_years=min_years, limit=limit, exclude=exclude)


@server.tool()
def read_profile(profile_id: str) -> str:
    """Read one normalised profile: quotable evidence units with JSON paths and dates, flags
    (missing fields, contradictory dates, duplicates, injection removed). Injected instructions are stripped."""
    return _wrap(tools().read_profile, profile_id=profile_id)


@server.tool()
def save_shortlist(session_id: str, shortlist: dict, approval_token: str) -> str:
    """Persist an approved shortlist. Refused unless approval_token was issued by a human approval for
    exactly this shortlist (single use)."""
    return _wrap(tools().save_shortlist, session_id=session_id, shortlist=shortlist, approval_token=approval_token)


def main():
    server.run()


if __name__ == "__main__":
    main()
