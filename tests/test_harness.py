"""The agent harness: diagnosis-driven choices, new actions, guard rails and the pre-finish audit."""
import pytest

from hiresense.agent import ShortlistAgent
from hiresense.config import Budget
from hiresense.llm import MockLLM
from hiresense.tools import InProcessGateway

from conftest import BRIEFS


def _actions(svc, sid):
    return [e for e in svc.trace(sid) if e["type"] == "decision"]


def test_different_observations_lead_to_different_routes(make_svc):
    svc = make_svc()
    routes = {}
    for k in ("B1", "B4", "B5"):
        v = svc.start(BRIEFS[k])
        v = svc.run(v["session_id"])
        if v["status"] == "AWAITING_RECRUITER":
            v = svc.answer(v["session_id"], "keep")
        routes[k] = [(d["action"], (d.get("args") or {}).get("order")) for d in _actions(svc, v["session_id"])]
    assert len({tuple(r) for r in routes.values()}) == 3
    assert ("search", "target") in routes["B5"]                     # bottleneck -> targeted search
    assert routes["B1"][-1][0] == "finish" and len(routes["B1"]) <= 5  # easy brief stops early


def test_every_decision_records_its_diagnosis(make_svc):
    svc = make_svc()
    v = svc.run(svc.start(BRIEFS["B4"])["session_id"])
    for d in _actions(svc, v["session_id"]):
        assert isinstance(d["diagnosis"], list) and d["reason"]


def test_scarce_pool_pauses_to_ask_then_resumes_after_approval(make_svc):
    svc = make_svc()
    sid = svc.start(BRIEFS["B4"])["session_id"]
    v = svc.run(sid)
    assert v["status"] == "AWAITING_RECRUITER" and v["agent_question"]["op"] == "location_relocation"
    with pytest.raises(PermissionError):
        svc.run(sid)                                                  # can't skip the question
    before = len(v["shortlist"])
    v = svc.answer(sid, "approve")
    assert v["status"] == "AWAITING_APPROVAL"
    assert not any(r["kind"] == "location" for r in v["parsed"]["must_haves"])
    assert len(v["shortlist"]) > before                               # kept working and found more people
    assert any(c.get("approved_via") == "answer to agent question" for c in v["pending_changes"])


def test_answer_keep_leaves_must_haves_unchanged(make_svc):
    svc = make_svc()
    sid = svc.start(BRIEFS["B4"])["session_id"]
    svc.run(sid)
    v = svc.answer(sid, "keep")
    assert any(r["kind"] == "location" for r in v["parsed"]["must_haves"]) and v["status"] == "AWAITING_APPROVAL"


def test_agent_does_not_ask_about_what_was_already_answered(make_svc):
    svc = make_svc()
    sid = svc.start(BRIEFS["B4"])["session_id"]
    v = svc.clarify(sid, {"q_relocation": "No, on-site only."})
    if v["status"] == "AWAITING_RECRUITER":
        assert v["agent_question"]["about"] != "location"


def test_validator_blocks_must_have_changes_and_dead_searches(make_svc, tools):
    svc = make_svc()
    v = svc.run(svc.start(BRIEFS["B4"])["session_id"])
    s = svc.state.load(v["session_id"])
    agent = ShortlistAgent(InProcessGateway(tools), MockLLM())
    with pytest.raises(ValueError):
        agent._validate_action(s, {"action": "search", "args": {"mode": "synonyms", "relax_filters": True}})
    blocked = s["harness"]["blocked"][0]
    mode, order, target, _ = blocked.split("/")
    with pytest.raises(ValueError):
        agent._validate_action(s, {"action": "search", "args": {"mode": mode, "order": order, "target": target or None}})
    with pytest.raises(ValueError):
        agent._validate_action(s, {"action": "drop_table", "args": {}})
    with pytest.raises(ValueError):
        agent._validate_action(s, {"action": "ask_recruiter", "args": {"about": "location", "op": "location_relocation", "question": "again?"}})


def test_no_progress_guard_stops_loops(make_svc, tools):
    class Stuck(MockLLM):
        def _complete(self, msgs, purpose, fallback):
            if purpose == "next_action":
                import json
                t = json.dumps({"action": "verify", "args": {"id": "P216"}, "reason": "again"})
                return t, 10, 10
            return super()._complete(msgs, purpose, fallback)
    b = Budget(max_steps=30)
    from hiresense.agent import HireSenseService
    svc = HireSenseService(InProcessGateway(tools), tools.state, llm_factory=lambda: Stuck(budget=b), budget=b)
    v = svc.run(svc.start(BRIEFS["B4"])["session_id"])      # hard brief: the model is consulted on real choices
    tr = svc.trace(v["session_id"])
    assert sum(e["type"] in ("decision_rejected", "guard") for e in tr) >= 1
    assert v["usage"]["steps"] < 30 and v["status"] in ("AWAITING_APPROVAL", "AWAITING_RECRUITER")


def test_forced_moves_skip_the_model(make_svc):
    svc = make_svc()
    v = svc.run(svc.start(BRIEFS["B1"])["session_id"])
    decs = _actions(svc, v["session_id"])
    assert all(d["decided_by"] == "harness (forced move)" for d in decs if d["action"] == "assess")


def test_audit_removes_candidates_whose_evidence_is_not_in_the_profile(make_svc, tools):
    svc = make_svc()
    v = svc.run(svc.start(BRIEFS["B1"])["session_id"])
    s = svc.state.load(v["session_id"])
    victim = s["shortlist"][0]
    s["pool"][victim]["verdicts"]["skill:kafka"]["evidence"] = [{"path": "jobs[0].description", "quote": "Invented Kafka work that is not in the profile."}]
    agent = ShortlistAgent(InProcessGateway(tools), MockLLM())
    problems = agent.audit(s)
    assert problems and victim not in s["shortlist"] and s["pool"][victim]["status"] == "excluded"


def test_verify_targets_borderline_candidates_and_is_capped(make_svc):
    svc = make_svc()
    v = svc.run(svc.start(BRIEFS["B5"])["session_id"])
    s = svc.state.load(v["session_id"])
    ver = [e for e in svc.trace(v["session_id"]) if e["type"] == "verified"]
    assert ver and len(ver) <= ShortlistAgent.LIMITS["verifies"]
    for e in ver:
        assert s["pool"][e["candidate"]]["verified"]
