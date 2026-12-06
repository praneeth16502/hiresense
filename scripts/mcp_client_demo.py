"""Independent MCP client: talks to the HireSense MCP server over stdio with the official SDK only.
It does not import the agent. Shows: tool discovery, search, read, and the approval gate refusing a save.

python scripts/mcp_client_demo.py
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


async def main():
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    params = StdioServerParameters(command=sys.executable, args=["-m", "hiresense.mcp_server"], env=env, cwd=str(ROOT))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("tools:", [t.name for t in tools.tools])

            def body(res):
                return json.loads(next(c.text for c in res.content if getattr(c, "text", None)))

            r = body(await session.call_tool("search_profiles", {"skill_groups": [["go"], ["payments"]], "mode": "synonyms", "limit": 5}))
            print("search go+payments ->", [x["id"] for x in r["data"]["results"]], "doc freq", r["data"]["skill_doc_freq"])
            pid = r["data"]["results"][0]["id"]
            p = body(await session.call_tool("read_profile", {"profile_id": pid}))["data"]
            print(f"read {pid}: {p['title']}, {p['city']}, {p['years']} yrs, first evidence: {p['units'][1]['text'][:90]}")
            bad = body(await session.call_tool("save_shortlist", {"session_id": "demo", "shortlist": {"x": 1}, "approval_token": "forged"}))
            print("save without human approval ->", bad)
            missing = body(await session.call_tool("read_profile", {"profile_id": "NOPE"}))
            print("read missing profile ->", missing)


if __name__ == "__main__":
    asyncio.run(main())
