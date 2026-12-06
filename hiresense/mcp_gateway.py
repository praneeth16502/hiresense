"""Synchronous gateway that drives the MCP server over stdio (used by the agent)."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .config import ROOT
from .tools import ToolError


def _text(result) -> str:
    for c in getattr(result, "content", []) or []:
        t = getattr(c, "text", None)
        if t is not None:
            return t
    sc = getattr(result, "structuredContent", None) or getattr(result, "structured_content", None)
    if isinstance(sc, dict):
        return sc.get("result", json.dumps(sc))
    raise ToolError("empty MCP tool result")


class MCPGateway:
    name = "mcp-stdio"

    def __init__(self, env: dict | None = None, timeout: float = 30):
        self.timeout = timeout
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        e = dict(os.environ)
        e.update(env or {})
        e["PYTHONPATH"] = str(ROOT) + os.pathsep + e.get("PYTHONPATH", "")
        self.params = StdioServerParameters(command=sys.executable, args=["-m", "hiresense.mcp_server"], env=e, cwd=str(ROOT))
        self._stack = None
        self.session = None
        self._run(self._open())

    def _run(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(self.timeout)

    async def _open(self):
        self._stack = AsyncExitStack()
        read, write = await self._stack.enter_async_context(stdio_client(self.params))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()

    async def _call(self, tool, args):
        return await self.session.call_tool(tool, args)

    def call(self, tool: str, args: dict) -> dict:
        res = self._run(self._call(tool, args))
        payload = json.loads(_text(res))
        if not payload.get("ok"):
            raise ToolError(payload.get("error", "tool failed"))
        return payload["data"]

    def close(self):
        try:
            self._run(self._stack.aclose())
        except Exception:
            pass
        self.loop.call_soon_threadsafe(self.loop.stop)
