"""HTTP API (standard library only, so setup needs no web framework).

POST /sessions                    {"brief": "...", "brief_id": optional, "auto_run": false}
GET  /sessions/{id}               inspect state
POST /sessions/{id}/clarify       {"answers": {"q_id": "answer"}, "run": true}
POST /sessions/{id}/run           run the agent (if no clarification needed / to re-run)
POST /sessions/{id}/refine        {"feedback": [{"type": "reject_candidate"|"prefer"|"change_must_have", ...}]}
POST /sessions/{id}/approve       {"target": "shortlist" | "<change id>"}
POST /sessions/{id}/reject        {"target": "shortlist" | "<change id>", "reason": "..."}
POST /sessions/{id}/scenarios     compare strict vs relaxed searches (what-if)
POST /sessions/{id}/answer        {"answer": "approve"|"keep"}  reply to a question the agent asked mid-run
GET  /sessions/{id}/results       shortlist, provisional, near misses, evidence
GET  /sessions/{id}/trace         structured trace
GET  /health
Mutating requests accept an `Idempotency-Key` header: a replay returns the stored response.
"""
from __future__ import annotations

import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import scoring
from .agent import HireSenseService, compare_scenarios
from .state import StateStore
from .tools import InProcessGateway, Tools

_locks: dict[str, threading.Lock] = {}
_glock = threading.Lock()


def _lock(sid):
    with _glock:
        return _locks.setdefault(sid, threading.Lock())


def build_service(use_mcp: bool = False, state: StateStore | None = None) -> HireSenseService:
    state = state or StateStore()
    tools = Tools(state=state)
    scoring.set_corpus(list(tools.store.profiles.values()))
    if use_mcp:
        from .mcp_gateway import MCPGateway
        gw = MCPGateway(env={"HIRESENSE_DB": state.path})
    else:
        gw = InProcessGateway(tools)
    return HireSenseService(gw, state)


def make_handler(svc: HireSenseService):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj, extra=None):
            body = json.dumps(obj, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 1_000_000:
                raise ValueError("body too large")
            raw = self.rfile.read(n) if n else b"{}"
            try:
                d = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                raise ValueError("body must be JSON")
            if not isinstance(d, dict):
                raise ValueError("body must be a JSON object")
            return d

        def _guard(self, fn):
            try:
                return fn()
            except KeyError as e:
                self._send(404, {"error": str(e).strip("'")})
            except PermissionError as e:
                self._send(409, {"error": str(e)})
            except RuntimeError as e:
                self._send(409, {"error": str(e)})
            except ValueError as e:
                self._send(400, {"error": str(e)})
            except Exception as e:  # pragma: no cover
                self._send(500, {"error": f"{type(e).__name__}: {e}"})

        def do_GET(self):
            p = self.path.split("?")[0].rstrip("/")
            if p == "/health":
                return self._send(200, {"ok": True, "live": True})
            if p in ("", "/ui", "/index.html"):
                ui = os.path.join(os.path.dirname(__file__), "..", "ui", "index.html")
                if not os.path.exists(ui):
                    return self._send(404, {"error": "UI not built; run: python scripts/build_ui.py"})
                body = open(ui, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            m = re.fullmatch(r"/sessions/([\w-]+)(/results|/trace)?", p)
            if not m:
                return self._send(404, {"error": "not found"})
            sid, sub = m.group(1), m.group(2)

            def go():
                if sub == "/results":
                    r = svc.results(sid)
                    r.pop("shortlist_payload", None)
                    return self._send(200, r)
                if sub == "/trace":
                    return self._send(200, {"session_id": sid, "events": svc.trace(sid)})
                return self._send(200, svc.view(sid))
            self._guard(go)

        def do_POST(self):
            p = self.path.rstrip("/")
            key = self.headers.get("Idempotency-Key")
            if key:
                with _lock("idem:" + key):     # concurrent duplicates wait, then replay
                    prev = svc.state.idem_get(key)
                    if prev is not None:
                        return self._send(prev["code"], prev["body"], {"Idempotent-Replay": "true"})
                    return self._post(p, key)
            return self._post(p, None)

        def _post(self, p, key):
            def go():
                body = self._body()
                if p == "/sessions":
                    brief = body.get("brief")
                    if not brief and body.get("brief_id"):
                        briefs = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "briefs.json")))
                        brief = next((b["text"] for b in briefs if b["id"] == body["brief_id"]), None)
                    res, sid = svc.start(brief or "", body.get("brief_id"), bool(body.get("auto_run"))), None
                    sid = res["session_id"]
                    code = 201
                else:
                    m = re.fullmatch(r"/sessions/([\w-]+)/(clarify|run|refine|approve|reject|scenarios|answer)", p)
                    if not m:
                        return self._send(404, {"error": "not found"})
                    sid, op = m.groups()
                    with _lock(sid):
                        if op == "clarify":
                            res = svc.clarify(sid, body.get("answers") or {}, bool(body.get("run", True)))
                        elif op == "run":
                            res = svc.run(sid)
                        elif op == "answer":
                            res = svc.answer(sid, str(body.get("answer", "")), bool(body.get("resume", True)))
                        elif op == "refine":
                            res = svc.refine(sid, body.get("feedback") or [])
                        elif op == "approve":
                            res = svc.approve(sid, body.get("target", "shortlist"), str(body.get("note", "")))
                        elif op == "reject":
                            res = svc.reject(sid, body.get("target", "shortlist"), str(body.get("reason", "")))
                        else:
                            res = compare_scenarios(svc, sid)
                    code = 200
                if key:
                    svc.state.idem_put(key, sid, p, {"code": code, "body": res})
                return self._send(code, res)
            self._guard(go)
    return H


def serve(host="127.0.0.1", port=8000, use_mcp=False):
    svc = build_service(use_mcp=use_mcp)
    httpd = ThreadingHTTPServer((host, port), make_handler(svc))
    print(f"HireSense API on http://{host}:{port}  (tools via {'MCP stdio' if use_mcp else 'in-process'})")
    httpd.serve_forever()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--mcp", action="store_true", help="route tool calls through the MCP server (stdio)")
    a = ap.parse_args()
    serve(port=a.port, use_mcp=a.mcp)
