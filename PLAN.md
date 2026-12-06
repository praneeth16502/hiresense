# HireSense: build plan

> **Status (2026-12-06): built.** All phases are done. Changes from this plan: HTTP uses the standard library instead of FastAPI, and similarity uses TF-IDF instead of MiniLM (see NOTES D08 and D18). Definition of done is verified below.

The plan is ordered by **scoring weight × risk**. The "keep it small" advice is a rule here: one solid AI component, one agent loop that really adapts, honest evaluation. Everything else is thin.

---

## 1. Architecture at a glance

```
             HTTP API (FastAPI)  ◄── recruiter / test scripts
                    │  start · inspect · clarify · refine · approve/reject · results · traces
                    ▼
            ┌─────────────────┐     SQLite: sessions, state machine,
            │ Session manager │◄──► idempotency keys, approvals, traces
            └────────┬────────┘
                     ▼
            ┌─────────────────┐  LLM picks the NEXT ACTION from a fixed menu;
            │   Agent loop    │  code checks it, runs it, and enforces budget,
            │ (observe→decide)│  step limits and stopping rules
            └────────┬────────┘
       ┌─────────────┼───────────────────────┐
       ▼             ▼                       ▼
  Brief parser   MCP client ──stdio──► MCP server             Evidence scorer
  (LLM → JSON,                         search_profiles         (APPLIED-AI PIECE:
   schema-checked)                     read_profile             per must-have ×
                                       save_shortlist*          profile → met /
                                       (*needs approval token)  not met / unknown
                                                                + quoted span)
                                            │
                                     Profile store + index
                                     (normaliser, synonyms,
                                      BM25 / embeddings)
```

**Division of labour**
- **The LLM decides:** how to read the brief, which clarifying questions to ask, which action comes next, how to rewrite the search (synonyms, adjacent skills), and the rationale text.
- **Code decides:** whether a must-have is satisfied (the scorer plus rules), the hard filters, ranking, the approval gate, budgets, stopping, injection handling and the final shortlist rules (≤5, every must-have met, provisional list kept separate).

## 2. Repository layout

```
hiresense/
├── README.md                 # 10-minute setup, one-command test, AI-tool disclosure
├── ASSIGNMENT.md             # plain-language brief and master checklist
├── PLAN.md                   # this file
├── NOTES.md                  # decision log
├── docs/ENGINEERING_NOTE.md  # final write-up (architecture, eval, scale design)
├── pyproject.toml / requirements.txt
├── .env.example              # LLM_BASE_URL, LLM_MODEL, LLM_API_KEY, LLM_PRICE_*
├── data/
│   ├── profiles.json  briefs.json
│   ├── messy_manifest.json   # which profile ids carry which messy case
│   └── skills_ontology.json  # canonical skills, synonyms, adjacency
├── labels/
│   ├── RUBRIC.md
│   └── labels.csv            # brief_id, profile_id, must-have verdicts, overall grade, split(tune|heldout)
├── scripts/
│   ├── generate_data.py      # seeded generator (documents HOW data was made)
│   ├── mcp_client_demo.py    # independent MCP client
│   ├── run_all_briefs.py     # produces outputs/ and traces/
│   └── run_eval.py           # baseline vs improved report
├── hiresense/
│   ├── config.py             # env settings, budgets, AS_OF date
│   ├── llm.py                # OpenAI-compatible client, retry/repair, token & cost meter, MockLLM
│   ├── data/loader.py        # tolerant loader + normaliser (dates, synonyms, contradiction flags)
│   ├── data/sanitize.py      # prompt-injection detection / quarantine
│   ├── search/index.py       # BM25 (+ optional embeddings)
│   ├── scoring/evidence.py   # applied-AI evidence scorer
│   ├── agent/brief.py        # brief → requirements + clarifying questions
│   ├── agent/loop.py         # observe → decide → act controller
│   ├── agent/strategies.py   # expand-synonyms, adjacent-skills, reorder, relax/tighten
│   ├── agent/shortlist.py    # final selection rules, provisional list, rationale
│   ├── agent/feedback.py     # recruiter feedback → session preferences
│   ├── state/store.py        # SQLite session store, state machine, idempotency
│   ├── trace.py              # structured trace events
│   ├── mcp_server.py         # FastMCP: search_profiles, read_profile, save_shortlist
│   └── api.py                # FastAPI endpoints
├── outputs/  traces/         # committed results for all 5 briefs
└── tests/                    # ≥20 tests, `pytest` (or `make test`)
```

## 3. Session state machine

```
CREATED → PARSED → AWAITING_CLARIFICATION ─(clarify)→ SEARCHING ⇄ (agent steps)
   → AWAITING_APPROVAL ─approve→ APPROVED → SAVED
                       ─reject / refine(feedback)→ SEARCHING
 Any must-have change → PENDING_REQUIREMENT_CHANGE ─approve→ SEARCHING
 Budget / step cap hit → STOPPED (partial results kept, reason recorded)
```

## 4. Phases and time budget (72 h, about 40 h of real work)

| # | Phase | Main outputs | Est. | Score areas |
|---|---|---|---|---|
| 0 | **Setup** | repo skeleton, config, `.env.example`, MockLLM, trace module | 2 h | Code |
| 1 | **Data** | ontology, seeded generator, 250 profiles, 5 briefs, messy manifest, as-of date | 4 h | Applied AI, Eval |
| 2 | **Rubric + labels** (*before any tuning*) | RUBRIC.md, about 150 labels, held-out third frozen | 4 h | Evaluation 15% |
| 3 | **Loader + search + MCP server** | tolerant loader, normaliser, BM25 search, 3 MCP tools, independent client | 4 h | Code & MCP, Arch |
| 4 | **Evidence scorer** (applied AI) | baseline (keyword) vs model; eval on held-out labels | 6 h | Applied AI 20% |
| 5 | **Agent loop** | brief parser, clarifying questions, action menu, 2+ strategy changes, stopping rules, shortlist rules | 7 h | Adaptability 15%, Decision 10% |
| 6 | **API + state + human gate** | FastAPI endpoints, SQLite, idempotency, approval enforcement | 4 h | Architecture 20%, Safety |
| 7 | **Reliability** | step/spend caps, JSON repair/retry, tool-failure fallback, injection quarantine | 2 h | Safety, Efficiency |
| 8 | **Scenarios + feedback** | hard-to-fill strict vs relaxed comparison; feedback re-rank | 2 h | Decision |
| 9 | **Tests + eval harness** | ≥20 tests, baseline vs improved report (quality, cost, p50/p95) | 4 h | Evaluation, Efficiency |
| 10 | **Failure story** | find a real error, fix it, re-measure | 1 h | Evaluation |
| 11 | **Write-up + outputs** | ENGINEERING_NOTE.md, diagram, outputs/traces for all 5 briefs, README check from a clean clone | 3 h | All |

**Critical path:** 1 → 2 → 4 → 5 → 9. Labels must exist **before** the scorer is tuned. This is a rule in the brief.

**Cut line if time runs short** (cut in this order): optional embedding reranker → polish on scenario comparison → extra tests beyond 20. Never cut: the approval gate, the evidence quotes, held-out evaluation, or the failure story.

## 5. Definition of done
- Every box in `ASSIGNMENT.md › Master checklist` is ticked.
- `git clone && pip install -r requirements.txt && pytest` passes in under 10 minutes **with no API key** (MockLLM).
- `LLM_BASE_URL=… LLM_MODEL=… LLM_API_KEY=… python scripts/run_all_briefs.py` runs on a real model, and on their unseen `profiles.json` / `briefs.json` via `--profiles/--briefs` flags.
- Every major choice has an entry in `NOTES.md`.
