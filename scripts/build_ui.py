"""Bundle recorded runs + evaluation into ui/index.html (one self-contained page).

python scripts/build_ui.py      (run after `make demo` and `make eval`)
The page replays the five recorded briefs anywhere; when served by the API (`make api`, open
http://127.0.0.1:8000/) it also offers a live mode that calls the HTTP endpoints.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

KIND = {"B1_clear": "Clear", "B2_vague": "Vague", "B3_complex": "Complex", "B4_hard": "Hard to fill", "B5_transferable": "Transferable"}


def slim(e):
    keep = {k: v for k, v in e.items() if k not in ("t",)}
    for k, v in list(keep.items()):
        if isinstance(v, str) and len(v) > 240:
            keep[k] = v[:240] + "…"
    return keep


def heldout_verdicts():
    """Per-verdict confidence and correctness on held-out skill labels (for the routing slider + confusion)."""
    from hiresense import scoring
    from hiresense.gold import GOLD, load_labels
    from hiresense.profiles import ProfileStore
    st = ProfileStore.from_file(ROOT / "data" / "profiles.json")
    scoring.set_corpus(list(st.profiles.values()))
    rows, _ = load_labels()
    out = []
    for r in rows:
        req = GOLD[r["brief_id"]][r["requirement"]]
        if r["split"] != "heldout" or req.kind != "skill":
            continue
        v = scoring.assess(st.get(r["profile_id"]), req)
        b = scoring.baseline_assess(st.get(r["profile_id"]), req)
        out.append({"brief": r["brief_id"], "pid": r["profile_id"], "req": r["requirement"], "label": r["verdict"],
                    "pred": v.verdict, "conf": v.confidence, "base": b.verdict})
    return out


def trace_digest(path):
    if not path.exists():
        return {}
    ev = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    c = Counter(e["type"] for e in ev)
    return {
        "decisions": [{"action": e["action"], "args": e.get("args"), "reason": e.get("reason"), "by": e.get("decided_by"), "diagnosis": e.get("diagnosis")} for e in ev if e["type"] == "decision" and not e.get("scenario")],
        "counts": {"tool calls": c["tool_call"], "tool errors": c["tool_error"], "model calls": c["llm_call"],
                   "fallbacks": c["llm_fallback"], "injection quarantined": c["injection_quarantined"],
                   "guards": c["guard"] + c["decision_rejected"], "audits": c["audit"], "verifications": c["verified"]},
        "events": len(ev),
        "log": [slim(e) for e in ev],
    }


def scorer_table():
    t = (ROOT / "reports" / "scorer_eval.md").read_text()
    rows = re.findall(r"\| (tune|heldout) \| ([^|]+) \| (\d+) \| ([\d.]+) \| ([\d.]+) \|", t)
    return [{"split": a, "method": b.strip(), "n": int(c), "acc": float(d), "f1": float(e)} for a, b, c, d, e in rows]


def main():
    cases = []
    for bid in KIND:
        d = json.loads((ROOT / "outputs" / f"{bid}.json").read_text())
        r = d["results"]
        log = d["interaction_log"]
        gates = []
        for x in log:
            if x["step"] == "duplicate_start_replayed":
                gates.append({"kind": "replay", "text": "Sent the same start request twice; the second was replayed, so no duplicate session was created."})
            if x["step"] == "run_blocked_until_approval":
                gates.append({"kind": "block", "text": f"Tried to search before approving a must-have change; refused with HTTP {x['http']}."})
            if x["step"] == "agent_asked":
                gates.append({"kind": "ask", "text": f"The agent paused mid-run and asked: “{x['question']}” Recruiter answered “{x['answer']}”" +
                              (f", so this change was applied: {x['change']}." if x["answer"] == "approve" else ".")})
            if x["step"] == "approve_change":
                gates.append({"kind": "approve", "text": f"Approved must-have change: {x['change']}."})
            if x["step"] == "approve_shortlist":
                gates.append({"kind": "save", "text": "Approved the shortlist; the save tool accepted the single-use approval token" +
                              (" and a duplicate approval was replayed." if x.get("duplicate_approve_replayed") else ".")})
        cl = next((x for x in log if x["step"] == "clarify"), None)
        cases.append({
            "id": bid, "kind": KIND[bid], "brief": d["brief"]["text"], "parsed": d.get("parsed"), "answers": (cl or {}).get("answers", {}),
            "gates": gates, "searches": r["searches"], "strategy_changes": r["strategy_changes"], "stop_reason": r["stop_reason"],
            "shortlist": r["shortlist"], "provisional": r["provisional"], "near_misses": r["near_misses"], "excluded": r["excluded_count"],
            "first_shortlist": d.get("first_shortlist"), "counts": d.get("counts"), "feedback": d.get("feedback"), "scenario": (d.get("scenarios") or {}).get("comparison"),
            "usage": r["usage"], "trace": trace_digest(ROOT / "traces" / f"{bid}.jsonl"),
        })
    ev = json.loads((ROOT / "reports" / "eval.json").read_text())
    fr = trace_digest(ROOT / "traces" / "failure_recovery.jsonl")
    onto = json.loads((ROOT / "data" / "skills_ontology.json").read_text())
    model = json.loads((ROOT / "models" / "evidence_lr.json").read_text())
    data = {"cases": cases, "eval": ev, "heldout": heldout_verdicts(),
            "weights": {"features": model["features"], "classes": model["classes"], "coef": model["coef"], "C": model.get("C")},
            "pool_size": len(json.loads((ROOT / "data" / "profiles.json").read_text())), "scorer": scorer_table(), "failure_recovery": fr,
            "aliases": {k: v["aliases"] for k, v in onto["skills"].items()}, "cities": onto["cities"],
            "failure": {"before": (ROOT / "reports" / "failure_before.txt").read_text(), "after": (ROOT / "reports" / "failure_after.txt").read_text()}}
    tpl = (ROOT / "ui" / "template.html").read_text()
    blob = json.dumps(data, default=str).replace("</", "<\\/")
    (ROOT / "ui" / "index.html").write_text(tpl.replace("/*__DATA__*/null", blob))
    print("wrote ui/index.html", len(blob) // 1024, "KB of data")


if __name__ == "__main__":
    main()
