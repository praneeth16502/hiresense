"""End-to-end run of all five briefs through the real HTTP API, with tools served over MCP (stdio).

Scripts a recruiter: answers clarifying questions, approves a must-have change, compares scenarios on
the hard-to-fill brief, gives feedback, approves shortlists. Also exercises failure recovery
(malformed LLM output, tool failures, duplicate requests, an approval-gate bypass attempt).

python scripts/run_all_briefs.py [--briefs data/briefs.json] [--profiles data/profiles.json] [--no-mcp]
Writes outputs/<brief>.json, outputs/SUMMARY.md and traces/<brief>.jsonl.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Scripted recruiter answers, keyed by question id (unknown ids are ignored by the API).
ANSWERS = {
    "B1_clear": {"q_years_cap": "No, it's soft - strong people with more experience are fine.", "q_relocation": "No, Bengaluru only."},
    "B2_vague": {"q_seniority": "At least 4 years; Spark or Airflow experience preferred.", "q_stack": "Spark, Airflow or Kafka are all fine.",
                 "q_location": "Anywhere in India is fine."},
    "B3_complex": {},
    "B4_hard": {"q_relocation": "No - on-site in Pune is non-negotiable for now."},
    "B5_transferable": {"q_transfer": "Rank them equally if the payments experience is strong."},
}


# Scripted answers when the agent itself pauses to ask (mid-run). "approve" applies exactly the change it named.
AGENT_ANSWERS = {"B4_hard": "approve"}

# Scripted recruiter feedback after the first shortlist (a function of the results).
FEEDBACK = {
    "B1_clear": lambda r: [{"type": "reject_candidate", "candidate_id": r["shortlist"][-1]["id"], "reason": "too junior for this team"},
                           {"type": "prefer", "term": "fintech"}] if r["shortlist"] else [],
    "B2_vague": lambda r: [{"type": "prefer", "term": "Kafka"}],
    "B3_complex": lambda r: [{"type": "prefer", "term": "GCP"}],
    "B5_transferable": lambda r: [{"type": "prefer", "term": "Go"},
                                  {"type": "reject_candidate", "candidate_id": r["shortlist"][0]["id"], "reason": "already interviewed last quarter"}] if r["shortlist"] else [],
}


def call(base, method, path, body=None, key=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json", **({"Idempotency-Key": key} if key else {})})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, json.loads(r.read()), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), dict(e.headers)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--briefs", default=str(ROOT / "data" / "briefs.json"))
    ap.add_argument("--profiles", default=str(ROOT / "data" / "profiles.json"))
    ap.add_argument("--no-mcp", action="store_true")
    a = ap.parse_args()
    os.environ["HIRESENSE_PROFILES"] = str(Path(a.profiles).resolve())
    db = Path(tempfile.mkdtemp()) / "run.db"
    os.environ["HIRESENSE_DB"] = str(db)

    from hiresense.api import build_service, make_handler
    from hiresense.state import StateStore
    svc = build_service(use_mcp=not a.no_mcp, state=StateStore(db))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(svc))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    out_dir, tr_dir = ROOT / "outputs", ROOT / "traces"
    out_dir.mkdir(exist_ok=True)
    tr_dir.mkdir(exist_ok=True)
    briefs = json.load(open(a.briefs))
    summary = [f"# HireSense run - all briefs\n\nModel: {svc.llm_factory().kind}. Tools: {'MCP stdio' if not a.no_mcp else 'in-process'}. "
               f"As-of date for recency: {os.getenv('HIRESENSE_AS_OF', '2026-12')}.\n"]
    for b in briefs:
        t0 = time.time()
        log = []
        code, v, _ = call(base, "POST", "/sessions", {"brief": b["text"], "brief_id": b["id"]}, key=f"start-{b['id']}-{db.name}")
        sid = v["session_id"]
        log.append({"step": "start", "status": v["status"], "questions": v["parsed"]["questions"]})
        # duplicate request: same Idempotency-Key -> same session, no second parse
        c2, v2, h2 = call(base, "POST", "/sessions", {"brief": b["text"], "brief_id": b["id"]}, key=f"start-{b['id']}-{db.name}")
        log.append({"step": "duplicate_start_replayed", "same_session": v2.get("session_id") == sid, "replay_header": h2.get("Idempotent-Replay")})
        if v["status"] == "AWAITING_CLARIFICATION":
            answers = {q["id"]: ANSWERS.get(b["id"], {}).get(q["id"], "No preference.") for q in v["parsed"]["questions"]}
            code, v, _ = call(base, "POST", f"/sessions/{sid}/clarify", {"answers": answers})
            log.append({"step": "clarify", "answers": answers, "status": v["status"], "pending_changes": v["pending_changes"]})
            # gate check: running while a must-have change is pending must be refused
            if v["status"] == "PENDING_REQUIREMENT_CHANGE":
                c, r, _ = call(base, "POST", f"/sessions/{sid}/run", {})
                log.append({"step": "run_blocked_until_approval", "http": c, "error": r.get("error")})
                for ch in [c for c in v["pending_changes"] if c["status"] == "pending"]:
                    code, v, _ = call(base, "POST", f"/sessions/{sid}/approve", {"target": ch["id"]})
                    log.append({"step": "approve_change", "change": ch["summary"], "status": v["status"]})
                code, v, _ = call(base, "POST", f"/sessions/{sid}/run", {})
        else:
            code, v, _ = call(base, "POST", f"/sessions/{sid}/run", {})
        while v.get("status") == "AWAITING_RECRUITER":
            q = v["agent_question"]
            ans = AGENT_ANSWERS.get(b["id"], "approve")
            log.append({"step": "agent_asked", "question": q["question"], "change": q.get("change"), "answer": ans})
            code, v, _ = call(base, "POST", f"/sessions/{sid}/answer", {"answer": ans})
        log.append({"step": "run", "status": v["status"], "stop_reason": v["stop_reason"], "strategy_changes": v["strategy_changes"]})
        _, res, _ = call(base, "GET", f"/sessions/{sid}/results")
        first = {"shortlist": [c["id"] for c in res["shortlist"]], "provisional": [c["id"] for c in res["provisional"]]}
        scen = None
        if b["id"].startswith("B4"):
            _, scen, _ = call(base, "POST", f"/sessions/{sid}/scenarios", {})
            log.append({"step": "scenarios", "comparison": scen["comparison"]})
        fb = None
        feedback = FEEDBACK.get(b["id"], lambda r: [])(res)
        if feedback:
            _, v, _ = call(base, "POST", f"/sessions/{sid}/refine", {"feedback": feedback})
            _, res2, _ = call(base, "GET", f"/sessions/{sid}/results")
            fb = {"feedback": feedback, "diff": res2["feedback"]["last_diff"]}
            log.append({"step": "refine", **fb})
            res = res2
        # approval: saving is only possible through the human approve endpoint
        code, v, _ = call(base, "POST", f"/sessions/{sid}/approve", {"target": "shortlist"}, key=f"approve-{sid}")
        c_dup, v_dup, h_dup = call(base, "POST", f"/sessions/{sid}/approve", {"target": "shortlist"}, key=f"approve-{sid}")
        log.append({"step": "approve_shortlist", "status": v["status"], "duplicate_approve_replayed": h_dup.get("Idempotent-Replay")})
        _, res, _ = call(base, "GET", f"/sessions/{sid}/results")
        _, tr, _ = call(base, "GET", f"/sessions/{sid}/trace")
        _, view, _ = call(base, "GET", f"/sessions/{sid}")
        record = {"brief": b, "session_id": sid, "parsed": view["parsed"], "pending_changes": view["pending_changes"], "counts": view["counts"], "interaction_log": log, "first_shortlist": first, "results": res,
                  "scenarios": scen, "feedback": fb, "wall_s": round(time.time() - t0, 2)}
        (out_dir / f"{b['id']}.json").write_text(json.dumps(record, indent=1, default=str))
        with open(tr_dir / f"{b['id']}.jsonl", "w") as f:
            for e in tr["events"]:
                f.write(json.dumps(e, default=str) + "\n")
        summary.append(render(b, res, log, scen, fb))
        print(f"{b['id']}: shortlist={[c['id'] for c in res['shortlist']]} provisional={[c['id'] for c in res['provisional']]} ({record['wall_s']}s)")
    summary.append(failure_recovery_demo(tr_dir))
    (out_dir / "SUMMARY.md").write_text("\n".join(summary))
    httpd.shutdown()


def render(b, res, log, scen, fb):
    L = [f"\n## {b['id']}\n\n> {b['text']}\n"]
    start = next(x for x in log if x["step"] == "start")
    if start["questions"]:
        L.append("**Clarifying questions:** " + " / ".join(q["question"] for q in start["questions"]))
    cl = next((x for x in log if x["step"] == "clarify"), None)
    if cl:
        L.append(f"**Scripted answers:** {cl['answers']}")
    for x in log:
        if x["step"] == "run_blocked_until_approval":
            L.append(f"**Gate:** run refused while a must-have change was pending (HTTP {x['http']}).")
        if x["step"] == "approve_change":
            L.append(f"**Approved must-have change:** {x['change']}")
    run = next(x for x in log if x["step"] == "run")
    if run["strategy_changes"]:
        L.append("**Strategy changes:** " + "; ".join(f"{c['from']} -> {c['to']} ({c['reason']})" for c in run["strategy_changes"]))
    L.append(f"**Stopped because:** {run['stop_reason']}\n")
    L.append("| # | Candidate | Must-haves | Uncertainty | Rationale |\n|---|---|---|---|---|")
    for i, c in enumerate(res["shortlist"], 1):
        mh = "; ".join(f"{m['requirement']}: {m['verdict']}" for m in c["must_haves"])
        L.append(f"| {i} | {c['id']} {c.get('title') or ''} | {mh} | {c['uncertainty']['level']} | {c['rationale']} |")
    if res["provisional"]:
        L.append("\n**Provisional (a must-have is unknown):** " + "; ".join(f"{c['id']} - {c['rationale']}" for c in res["provisional"]))
    if res["near_misses"]:
        L.append("\n**Near misses (fail exactly one must-have):** " + "; ".join(f"{n['id']} fails {', '.join(n['fails'])}" for n in res["near_misses"]))
    if scen:
        c = scen["comparison"]
        L.append(f"\n**Scenario comparison:** strict {c['strict_qualified']} qualified vs relaxed {c['relaxed_qualified']}; "
                 f"relaxed-only: {c['only_relaxed']}. " + " ".join(c["trade_offs"]))
    if fb:
        L.append(f"\n**Feedback:** {fb['feedback']} -> removed {fb['diff']['removed']}, added {fb['diff']['added']} (session preferences only; no model weights changed).")
    u = res["usage"]
    L.append(f"\n_Usage: {u.get('steps')} agent steps, LLM calls {u.get('llm_total', {}).get('calls')}, tokens "
             f"{u.get('llm_total', {}).get('tokens_in', 0) + u.get('llm_total', {}).get('tokens_out', 0)}, est. cost ${u.get('llm_total', {}).get('cost_usd')}._")
    return "\n".join(L)


def failure_recovery_demo(tr_dir):
    """In-process run with injected faults: malformed LLM JSON, a flaky tool, a budget cap."""
    from hiresense import scoring
    from hiresense.agent import HireSenseService
    from hiresense.config import Budget
    from hiresense.llm import MockLLM
    from hiresense.state import StateStore
    from hiresense.tools import InProcessGateway, Tools

    class Flaky(InProcessGateway):
        def __init__(self, tools):
            super().__init__(tools)
            self.n = 0

        def call(self, tool, args):
            self.n += 1
            if tool == "read_profile" and self.n % 4 == 0:
                raise TimeoutError("simulated tool timeout")
            if tool == "search_profiles" and self.n == 1:
                raise ConnectionError("simulated MCP disconnect")
            return super().call(tool, args)

    st = StateStore(Path(tempfile.mkdtemp()) / "f.db")
    tools = Tools(state=st)
    scoring.set_corpus(list(tools.store.profiles.values()))
    budget = Budget(max_steps=6)
    svc = HireSenseService(Flaky(tools), st, llm_factory=lambda: MockLLM(budget=budget, fail_next=3), budget=budget)
    v = svc.start("Senior backend engineer in Bengaluru, 5-8 years, strong Java and Kafka.")
    v = svc.run(v["session_id"])
    tr = svc.trace(v["session_id"])
    with open(tr_dir / "failure_recovery.jsonl", "w") as f:
        for e in tr:
            f.write(json.dumps(e, default=str) + "\n")
    kinds = {}
    for e in tr:
        if e["type"] in ("tool_error", "llm_call", "llm_fallback", "stop"):
            k = e["type"] if e["type"] != "llm_call" else ("llm_malformed" if not e.get("ok") else "llm_ok")
            kinds[k] = kinds.get(k, 0) + 1
    return (f"\n## Failure recovery (injected faults)\n\nMalformed LLM output x3, a search disconnect and periodic read timeouts, step cap 6. "
            f"Events: {kinds}. Final status {v['status']}, stop reason: {v['stop_reason']}, shortlist {v['shortlist']}. "
            f"Every failed tool call was retried once; malformed JSON got one repair prompt, then the deterministic policy took over. "
            f"Trace: traces/failure_recovery.jsonl\n")


if __name__ == "__main__":
    main()
