"""Exercises the real OpenAI-compatible code path against a local fake server (no network, no key)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from hiresense.agent import HireSenseService
from hiresense.config import Budget, LLMSettings
from hiresense.llm import OpenAICompatLLM
from hiresense.tools import InProcessGateway

from conftest import BRIEFS


def _fake_server(state):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            sysm, user = body["messages"][0]["content"], body["messages"][-1]["content"]
            state["n"] += 1
            if "hiring brief" in sysm:
                out = json.loads(user.split("Draft:\n", 1)[1])
                out["must_haves"].append({"kind": "skill", "any_of": ["Quantum Basket Weaving"], "label": "invented"})
                content = json.dumps(out)
            elif "control a candidate search" in sysm:
                state["decide"] += 1
                content = json.dumps({"action": "delete_database", "args": {}, "reason": "x"}) if state["decide"] == 2 else \
                    ("not json at all" if state["decide"] == 4 else json.dumps({"action": "finish", "args": {}, "reason": "enough"}) if state["decide"] > 6 else None)
                if content is None:
                    obs = json.loads(user)
                    content = json.dumps({"action": "assess", "args": {"n": 12}, "reason": "r"} if obs["unassessed"] else
                                         {"action": "search", "args": {"mode": "synonyms", "order": "none"}, "reason": "r"})
            else:
                content = json.dumps({"verdict": "met", "quote": "this sentence is not in the profile", "reason": "hallucinated"})
            b = json.dumps({"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 100, "completion_tokens": 20}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_openai_compatible_path_guards_against_bad_model_output(tools):
    state = {"n": 0, "decide": 0}
    srv = _fake_server(state)
    try:
        s = LLMSettings(base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1", model="fake", api_key="k")
        b = Budget()
        svc = HireSenseService(InProcessGateway(tools), tools.state, llm_factory=lambda: OpenAICompatLLM(s, b), budget=b)
        v = svc.start(BRIEFS["B1"])
        assert v["parsed"]["parser"] == "llm+ontology"
        assert "invented" not in [r["label"] for r in v["parsed"]["must_haves"]]          # hallucinated must-have demoted
        v = svc.run(v["session_id"])
        tr = svc.trace(v["session_id"])
        assert any(e["type"] == "llm_call" and not e["ok"] for e in tr)                     # illegal action + bad JSON caught
        assert v["shortlist"] and v["status"] == "AWAITING_APPROVAL"
        st = svc.state.load(v["session_id"])
        for pid in v["shortlist"]:                                                           # hallucinated quotes never accepted
            for ver in st["pool"][pid]["verdicts"].values():
                assert ver["method"] != "llm-adjudicated" or ver["verdict"] != "met"
        assert v["usage"]["llm"]["tokens_in"] > 0
    finally:
        srv.shutdown()


def test_claude_compatible_endpoint_quirks(tools, monkeypatch):
    """Imitates Claude's OpenAI-compatibility rules: temperature < 1 and response_format=json_object are 400s,
    max_tokens is expected. The client must still get model decisions (no silent fallback)."""
    seen = {"bad": 0, "ok": 0}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if ("temperature" in body and body["temperature"] < 1) or body.get("response_format", {}).get("type") == "json_object" or "max_tokens" not in body:
                seen["bad"] += 1
                b = json.dumps({"error": {"message": "invalid request"}}).encode()
                self.send_response(400)
            else:
                seen["ok"] += 1
                sysm = body["messages"][0]["content"]
                if "hiring brief" in sysm:
                    content = body["messages"][-1]["content"].split("Draft:\n", 1)[1]
                elif "candidate search" in sysm:
                    content = json.dumps({"action": "finish", "args": {}, "reason": "model chose to stop"})
                else:
                    content = json.dumps({"verdict": "unknown", "quote": "", "reason": "x"})
                b = json.dumps({"choices": [{"message": {"content": content}}], "usage": {"prompt_tokens": 50, "completion_tokens": 10}}).encode()
                self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        # pretend to be Claude (host check) via a hosts-style URL is not possible locally, so test both paths:
        s = LLMSettings(base_url=f"http://127.0.0.1:{srv.server_address[1]}/v1", model="claude-haiku-5-5", api_key="k", temperature="0")
        llm = OpenAICompatLLM(s, Budget())
        out = llm.chat_json("next_action", "You run a candidate search", "{}", fallback=lambda: {"action": "assess"})
        assert out["action"] == "finish"                                   # model's answer, not the fallback
        assert {e["param"] for e in llm.events if e["type"] == "llm_param_dropped"} == {"response_format", "temperature"}
        s2 = LLMSettings(base_url="https://api.anthropic.com/v1/", model="claude-haiku-5-5", api_key="k", temperature="0")
        body = OpenAICompatLLM(s2, Budget())._body([{"role": "user", "content": "x"}])
        assert "temperature" not in body and "response_format" not in body and body["max_tokens"] > 0
    finally:
        srv.shutdown()
