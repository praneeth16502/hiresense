"""Baseline vs improved on the same briefs, labels and conditions.

baseline = fixed chain (one synonym search, 2 pages) + LLM reads every candidate's full profile and judges all must-haves.
improved = adaptive agent (LLM picks actions) + evidence scorer + LLM only for ambiguous verdicts + trimmed context.

Metrics are computed on JUDGED profiles (the hand-labelled 30 per brief); unlabelled profiles are
reported as 'unjudged', never counted as hits. Held-out vs tune labels are reported separately for
evidence accuracy.

python scripts/run_eval.py [--runs 5]     -> reports/eval.md, reports/eval.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hiresense import scoring  # noqa: E402
from hiresense.agent import HireSenseService  # noqa: E402
from hiresense.config import Budget  # noqa: E402
from hiresense.gold import GOLD, PARSER_TO_LABEL, load_labels  # noqa: E402
from hiresense.llm import make_llm  # noqa: E402
from hiresense.state import StateStore  # noqa: E402
from hiresense.tools import InProcessGateway, Tools  # noqa: E402


def label_name(brief, req_id):
    for name, g in GOLD[brief].items():
        if g.id == req_id:
            return name
    return PARSER_TO_LABEL.get(brief, {}).get(req_id)


def ndcg5(ranked, grades):
    gains = [grades.get(pid, 0) for pid in ranked[:5]]
    dcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(gains))
    ideal = sorted(grades.values(), reverse=True)[:5]
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def run_once(mode, brief, tools, state):
    budget = Budget()
    svc = HireSenseService(InProcessGateway(tools), state, llm_factory=lambda: make_llm(budget), mode=mode, budget=budget)
    t0 = time.perf_counter()
    v = svc.start(brief["text"], brief["id"])
    v = svc.run(v["session_id"])
    wall = (time.perf_counter() - t0) * 1000
    s = state.load(v["session_id"])
    llm = s["usage"]["llm_total"]
    parse = s["usage"].get("llm_parse", {})
    bp = {}
    for src in (s["usage"].get("llm", {}).get("by_purpose", {}), parse.get("by_purpose", {})):
        for k, v in src.items():
            d = bp.setdefault(k, {"calls": 0, "tokens": 0})
            d["calls"] += v["calls"]
            d["tokens"] += v["tokens"]
    return s, wall, {"by_purpose": bp, "calls": llm["calls"] + parse.get("calls", 0), "tokens": llm["tokens_in"] + llm["tokens_out"] + parse.get("tokens_in", 0) + parse.get("tokens_out", 0),
                     "cost": llm["cost_usd"] + parse.get("cost_usd", 0), "llm_ms": llm["llm_ms"] + parse.get("llm_ms", 0)}


def score_session(s, brief_id, pairs, store):
    grades = {pid: d["_grade"] for (b, pid), d in pairs.items() if b == brief_id}
    qualified = {pid for pid, g in grades.items() if g == 2 and not store.get(pid).dup_of}
    found = {pid for pid, p in s["pool"].items() if p.get("assessed")}
    sl = s["shortlist"]
    judged = [pid for pid in sl if pid in grades]
    violations = [pid for pid in judged if grades[pid] == 0]
    # evidence accuracy on judged candidates the system assessed
    ev_ok = ev_n = 0
    ev_split = {"tune": [0, 0], "heldout": [0, 0]}
    quotes_ok = quotes_n = 0
    for pid in found:
        p = s["pool"][pid]
        raw = json.dumps(store.get(pid).raw, ensure_ascii=False)
        for rid, v in p["verdicts"].items():
            if v["verdict"] == "met":
                for e in [e for e in v.get("evidence", []) if e.get("kind") != "computed"][:1]:
                    quotes_n += 1
                    quotes_ok += int(bool(e.get("quote")) and json.dumps(e["quote"], ensure_ascii=False)[1:-1] in raw)
            if (brief_id, pid) not in pairs:
                continue
            ln = label_name(brief_id, rid)
            gold = pairs[(brief_id, pid)].get(ln) if ln else None
            if gold is None:
                continue
            if ln == "low_latency_trading":   # parser splits it into two requirements; compare the conjunction
                vs = [p["verdicts"][r]["verdict"] for r in p["verdicts"] if label_name(brief_id, r) == ln]
                pred = "not_met" if "not_met" in vs else ("unknown" if "unknown" in vs else "met")
            else:
                pred = v["verdict"]
            sp = pairs[(brief_id, pid)]["_split"]
            ev_split[sp][0] += int(pred == gold)
            ev_split[sp][1] += 1
            ev_ok += int(pred == gold)
            ev_n += 1
    return {
        "recall_qualified": len(found & qualified) / len(qualified) if qualified else None,
        "precision_at_5_judged": (sum(1 for pid in judged if grades[pid] == 2) / len(judged)) if judged else None,
        "unjudged_in_shortlist": len(sl) - len(judged),
        "ndcg5": ndcg5([pid for pid in sl + s["provisional"] if pid in grades] + [pid for pid in sl if pid not in grades], grades),
        "violations": len(violations), "violation_ids": violations,
        "evidence_acc": ev_ok / ev_n if ev_n else None, "evidence_n": ev_n,
        "evidence_acc_heldout": (ev_split["heldout"][0] / ev_split["heldout"][1]) if ev_split["heldout"][1] else None,
        "quote_valid": quotes_ok / quotes_n if quotes_n else None,
        "assessed": len(found), "steps": s["usage"]["steps"], "strategy_changes": len(s["strategy_changes"]),
        "shortlist": sl,
    }


def pct(xs, q):
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return xs[f] if f == c else xs[f] + (xs[c] - xs[f]) * (k - f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    a = ap.parse_args()
    db = Path(tempfile.mkdtemp()) / "eval.db"
    state = StateStore(db)
    tools = Tools(state=state)
    scoring.set_corpus(list(tools.store.profiles.values()))
    _, pairs = load_labels()
    briefs = json.load(open(ROOT / "data" / "briefs.json"))
    model_kind = make_llm().kind
    results = {}
    for mode in ("baseline", "improved"):
        per_brief, walls, cost = {}, [], []
        for b in briefs:
            runs = []
            for _ in range(a.runs):
                s, wall, c = run_once(mode, b, tools, state)
                walls.append(wall + 0)
                cost.append(c)
                runs.append((s, wall, c))
            s, _, c = runs[-1]
            m = score_session(s, b["id"], pairs, tools.store)
            m.update(calls=c["calls"], tokens=c["tokens"], cost=c["cost"], wall_ms_median=statistics.median(r[1] for r in runs))
            per_brief[b["id"]] = m
        purposes = {}
        for x in cost:
            for k, v in x["by_purpose"].items():
                d = purposes.setdefault(k, {"calls": 0, "tokens": 0})
                d["calls"] += v["calls"] / a.runs
                d["tokens"] += v["tokens"] / a.runs
        results[mode] = {"by_purpose": purposes, "per_brief": per_brief, "wall_ms_p50": statistics.median(walls), "wall_ms_p95": pct(walls, 0.95),
                         "llm_ms_p50": statistics.median(x["llm_ms"] for x in cost), "llm_ms_p95": pct([x["llm_ms"] for x in cost], 0.95),
                         "calls": sum(x["calls"] for x in cost) / len(cost) * len(briefs), "tokens": sum(x["tokens"] for x in cost) / len(cost) * len(briefs),
                         "cost": sum(x["cost"] for x in cost) / len(cost) * len(briefs)}

    def agg(mode, key):
        vals = [m[key] for m in results[mode]["per_brief"].values() if m[key] is not None]
        return sum(vals) / len(vals) if vals else float("nan")

    conditions = (f"{a.runs} runs per brief per system, 5 briefs, same labels and data; LLM = {model_kind}; "
                  f"{platform.python_implementation()} {platform.python_version()} on {platform.machine()} ({os.cpu_count()} CPU), in-process tools, no network.")
    B, I = results["baseline"], results["improved"]
    rows = [
        ("Recall of labelled-qualified people (found + assessed)", agg("baseline", "recall_qualified"), agg("improved", "recall_qualified"), "{:.2f}"),
        ("Shortlist precision (judged)", agg("baseline", "precision_at_5_judged"), agg("improved", "precision_at_5_judged"), "{:.2f}"),
        ("nDCG@5 (judged, unjudged = 0)", agg("baseline", "ndcg5"), agg("improved", "ndcg5"), "{:.2f}"),
        ("Evidence accuracy, all judged verdicts", agg("baseline", "evidence_acc"), agg("improved", "evidence_acc"), "{:.3f}"),
        ("Evidence accuracy, held-out labels only", agg("baseline", "evidence_acc_heldout"), agg("improved", "evidence_acc_heldout"), "{:.3f}"),
        ("Quoted evidence found verbatim in profile", agg("baseline", "quote_valid"), agg("improved", "quote_valid"), "{:.2f}"),
        ("Constraint violations in shortlists (sum)", sum(m["violations"] for m in B["per_brief"].values()), sum(m["violations"] for m in I["per_brief"].values()), "{:.0f}"),
        ("LLM calls (all 5 briefs)", B["calls"], I["calls"], "{:.0f}"),
        ("Tokens (all 5 briefs)", B["tokens"], I["tokens"], "{:.0f}"),
        ("Est. cost USD (all 5 briefs, list price)", B["cost"], I["cost"], "{:.5f}"),
        ("Wall latency per brief, median ms", B["wall_ms_p50"], I["wall_ms_p50"], "{:.1f}"),
        ("Wall latency per brief, P95 ms", B["wall_ms_p95"], I["wall_ms_p95"], "{:.1f}"),
        ("LLM time per brief, median ms", B["llm_ms_p50"], I["llm_ms_p50"], "{:.1f}"),
    ]
    lines = ["# Baseline vs improved", "", f"Conditions: {conditions}", "",
             "| Metric | Baseline | Improved | Change |", "|---|---|---|---|"]
    for name, b, i, f in rows:
        ch = f"{(i - b) / b * 100:+.0f}%" if isinstance(b, (int, float)) and b not in (0,) and not math.isnan(b) else ""
        fb = "n/a" if isinstance(b, float) and math.isnan(b) else f.format(b)
        lines.append(f"| {name} | {fb} | {f.format(i)} | {ch} |")
    lines += ["", "## Per brief", "", "| Brief | System | Recall | Precision | nDCG@5 | Evidence acc | Violations | Assessed | Steps | Strategy changes | LLM calls | Tokens | Shortlist |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda x: "-" if x is None else (f"{x:.2f}" if isinstance(x, float) else str(x))  # noqa: E731
    for bid in GOLD:
        for mode in ("baseline", "improved"):
            m = results[mode]["per_brief"][bid]
            lines.append(f"| {bid} | {mode} | {fmt(m['recall_qualified'])} | {fmt(m['precision_at_5_judged'])} | {fmt(m['ndcg5'])} | {fmt(m['evidence_acc'])} | "
                         f"{m['violations']} {m['violation_ids'] or ''} | {m['assessed']} | {m['steps']} | {m['strategy_changes']} | {m['calls']} | {m['tokens']} | {', '.join(m['shortlist'])} |")
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "eval.md").write_text("\n".join(lines) + "\n")
    (ROOT / "reports" / "eval.json").write_text(json.dumps({"conditions": conditions, "results": results}, indent=1, default=str))
    print("\n".join(lines[:20]))


if __name__ == "__main__":
    main()
