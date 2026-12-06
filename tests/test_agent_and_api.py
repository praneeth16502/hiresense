"""Agent behaviour, human-in-the-loop gates, reliability, HTTP API and MCP."""
import hashlib
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from hiresense.config import Budget, ROOT
from hiresense.gold import load_labels
from hiresense.tools import InProcessGateway, ToolError

from conftest import BRIEFS


def _run(svc, text):
    v = svc.start(text)
    return svc.run(v["session_id"])


def test_shortlist_rules_hold(make_svc):
    svc = make_svc()
    v = _run(svc, BRIEFS["B1"])
    s = svc.state.load(v["session_id"])
    musts = [r["id"] for r in s["parsed"]["must_haves"]]
    assert 1 <= len(s["shortlist"]) <= 5
    for pid in s["shortlist"]:
        assert all(s["pool"][pid]["verdicts"][m]["verdict"] == "met" for m in musts)
    for pid in s["provisional"]:
        vs = [s["pool"][pid]["verdicts"][m]["verdict"] for m in musts]
        assert "not_met" not in vs and "unknown" in vs
    assert "P230" not in s["shortlist"]      # duplicate never shortlisted


def test_no_shortlisted_candidate_fails_a_labelled_must_have(make_svc):
    _, pairs = load_labels()
    for key, text in BRIEFS.items():
        bid = {"B1": "B1_clear", "B2": "B2_vague", "B4": "B4_hard", "B5": "B5_transferable"}[key]
        s = make_svc().state.load(_run(make_svc(), text)["session_id"])
        bad = [pid for pid in s["shortlist"] if pairs.get((bid, pid), {}).get("_grade") == 0]
        assert not bad, (bid, bad)


def test_agent_changes_strategy_on_hard_brief(make_svc):
    svc = make_svc()
    v = _run(svc, BRIEFS["B4"])
    assert len(v["strategy_changes"]) >= 2 and v["stop_reason"]
    tr = svc.trace(v["session_id"])
    assert any(e["type"] == "decision" and e["action"] == "search" for e in tr)


def test_step_cap_respected(make_svc):
    svc = make_svc(budget=Budget(max_steps=2))
    v = _run(svc, BRIEFS["B4"])
    assert v["usage"]["steps"] <= 2 and "step cap" in v["stop_reason"] and v["status"] == "AWAITING_APPROVAL"


def test_llm_call_budget_stops_gracefully(make_svc):
    svc = make_svc(budget=Budget(max_llm_calls=3))
    v = _run(svc, BRIEFS["B4"])
    assert v["stop_reason"].startswith("budget") and v["status"] == "AWAITING_APPROVAL"


def test_malformed_llm_output_is_repaired_or_falls_back(make_svc):
    svc = make_svc(fail_next=3)
    v = _run(svc, BRIEFS["B1"])
    tr = svc.trace(v["session_id"])
    assert any(e["type"] == "llm_call" and not e["ok"] for e in tr)
    assert any(e["type"] == "llm_fallback" for e in tr)
    assert v["shortlist"]


def test_tool_failures_are_retried_and_isolated(make_svc, tools):
    class Flaky(InProcessGateway):
        def call(self, tool, args):
            if tool == "read_profile" and args["profile_id"] in ("P216", "P185"):
                raise ToolError("simulated outage")
            return super().call(tool, args)
    svc = make_svc(gateway=Flaky(tools))
    v = _run(svc, BRIEFS["B1"])
    s = svc.state.load(v["session_id"])
    assert s["pool"]["P216"]["status"] == "error" and "P216" not in s["shortlist"]
    assert sum(1 for e in svc.trace(v["session_id"]) if e["type"] == "tool_error") >= 4   # 2 profiles x 2 attempts
    assert s["shortlist"]


def test_save_requires_human_approval_token(make_svc, tools):
    svc = make_svc()
    v = _run(svc, BRIEFS["B1"])
    sid = v["session_id"]
    payload = svc.results(sid)["shortlist_payload"]
    with pytest.raises(ToolError):
        tools.save_shortlist(sid, payload, "forged-token")
    tok = tools.state.issue_approval(sid, "save_shortlist", payload)
    with pytest.raises(ToolError):
        tools.save_shortlist(sid, {**payload, "shortlist": []}, tok)     # tampered after approval
    tok2 = tools.state.issue_approval(sid, "save_shortlist", payload)
    assert tools.save_shortlist(sid, payload, tok2)["saved"]
    with pytest.raises(ToolError):
        tools.save_shortlist(sid, payload, tok2)                            # single use


def test_must_have_change_needs_approval(make_svc):
    svc = make_svc()
    v = svc.start(BRIEFS["B2"])
    sid = v["session_id"]
    v = svc.clarify(sid, {"q_seniority": "at least 5 years"})
    assert v["status"] == "PENDING_REQUIREMENT_CHANGE"
    assert next(r for r in v["parsed"]["must_haves"] if r["kind"] == "years")["min_years"] == 3    # unchanged yet
    with pytest.raises(PermissionError):
        svc.run(sid)
    ch = v["pending_changes"][0]["id"]
    v = svc.approve(sid, ch)
    assert next(r for r in v["parsed"]["must_haves"] if r["kind"] == "years")["min_years"] == 5
    v = svc.run(sid)
    assert v["status"] == "AWAITING_APPROVAL"


def test_approved_change_continues_instead_of_restarting(make_svc):
    svc = make_svc()
    sid = svc.start(BRIEFS["B1"])["session_id"]
    v = svc.clarify(sid, {"q_years_cap": "no, soft"})
    s0 = svc.state.load(sid)
    judged = {k for k, p in s0["pool"].items() if p.get("assessed")}
    v = svc.refine(sid, [{"type": "change_must_have", "op": "add_skill", "value": "kubernetes", "summary": "Add must-have: Kubernetes"}])
    assert v["status"] == "PENDING_REQUIREMENT_CHANGE"
    v = svc.approve(sid, v["pending_changes"][-1]["id"])
    s2 = svc.state.load(sid)
    assert judged <= set(s2["pool"])                                   # earlier work kept
    assert all("skill:kubernetes" in s2["pool"][k]["verdicts"] for k in judged)   # only the new must-have re-judged
    ev = [e for e in svc.trace(sid) if e["type"] == "must_have_changed"][-1]
    assert ev["mode"] == "incremental" and ev["kept_candidates"] >= len(judged)
    v = svc.run(sid)
    final = svc.state.load(sid)
    assert all(final["pool"][p]["verdicts"]["skill:kubernetes"]["verdict"] == "met" for p in v["shortlist"])


def test_feedback_reranks_without_changing_model(make_svc):
    model = ROOT / "models" / "evidence_lr.json"
    h0 = hashlib.sha256(model.read_bytes()).hexdigest()
    svc = make_svc()
    v = _run(svc, BRIEFS["B1"])
    sid, first = v["session_id"], v["shortlist"][0]
    v = svc.refine(sid, [{"type": "reject_candidate", "candidate_id": first, "reason": "too junior"}, {"type": "prefer", "term": "fintech"}])
    s = svc.state.load(sid)
    assert first not in v["shortlist"] and s["feedback"]["last_diff"]["removed"] == [first]
    assert any(p["id"] == "pref:payments|trading" for p in s["feedback"]["extra_prefs"])
    assert hashlib.sha256(model.read_bytes()).hexdigest() == h0


def test_scenario_comparison_hard_brief(make_svc):
    from hiresense.agent import compare_scenarios
    svc = make_svc()
    v = _run(svc, BRIEFS["B4"])
    out = compare_scenarios(svc, v["session_id"])
    c = out["comparison"]
    assert c["relaxed_qualified"] >= c["strict_qualified"] and c["trade_offs"]
    assert all(x["trade_off"] for x in c["only_relaxed"])
    s = svc.state.load(v["session_id"])
    assert any(r["kind"] == "location" for r in s["parsed"]["must_haves"])     # what-if did not change the session


@pytest.fixture
def api(make_svc):
    from hiresense.api import make_handler
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(make_svc()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _req(base, method, path, body=None, key=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    h = {"Content-Type": "application/json", **({"Idempotency-Key": key} if key else {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(base + path, data=data, method=method, headers=h), timeout=60) as r:
            return r.status, json.loads(r.read()), r.headers
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), e.headers


def test_http_full_flow_and_idempotency(api):
    c, v, _ = _req(api, "POST", "/sessions", {"brief": BRIEFS["B1"]}, key="k1")
    assert c == 201 and v["status"] == "AWAITING_CLARIFICATION"
    c2, v2, h2 = _req(api, "POST", "/sessions", {"brief": BRIEFS["B1"]}, key="k1")
    assert v2["session_id"] == v["session_id"] and h2.get("Idempotent-Replay") == "true"
    sid = v["session_id"]
    c, v, _ = _req(api, "POST", f"/sessions/{sid}/clarify", {"answers": {"q_years_cap": "no, soft"}})
    assert c == 200 and v["status"] == "AWAITING_APPROVAL"
    c, r, _ = _req(api, "GET", f"/sessions/{sid}/results")
    assert r["shortlist"] and all(m["evidence"] for m in r["shortlist"][0]["must_haves"])
    c, v, _ = _req(api, "POST", f"/sessions/{sid}/approve", {"target": "shortlist"})
    assert v["status"] == "SAVED"
    c, t, _ = _req(api, "GET", f"/sessions/{sid}/trace")
    types = {e["type"] for e in t["events"]}
    assert {"human", "parsed", "decision", "tool_call", "llm_call", "stop"} <= types


def test_http_errors(api):
    assert _req(api, "GET", "/sessions/s_nope")[0] == 404
    assert _req(api, "POST", "/sessions", raw=b"{not json")[0] == 400
    assert _req(api, "POST", "/sessions", {"brief": ""})[0] == 400
    c, v, _ = _req(api, "POST", "/sessions", {"brief": BRIEFS["B4"]})
    assert _req(api, "POST", f"/sessions/{v['session_id']}/approve", {"target": "shortlist"})[0] == 409   # nothing to approve yet


def test_real_mcp_stdio_roundtrip():
    from hiresense.mcp_gateway import MCPGateway
    g = MCPGateway()
    try:
        r = g.call("search_profiles", {"skill_groups": [["rust", "cpp"], ["trading"]], "mode": "synonyms", "limit": 5})
        assert r["results"] and r["skill_doc_freq"]["trading"] > 0
        p = g.call("read_profile", {"profile_id": r["results"][0]["id"]})
        assert p["units"] and "raw" in p
        with pytest.raises(ToolError):
            g.call("save_shortlist", {"session_id": "x", "shortlist": {}, "approval_token": "nope"})
    finally:
        g.close()
