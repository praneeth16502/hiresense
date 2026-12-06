# HireSense: engineering note

**What it is.** A small Python service that works like a technical recruiter. It reads a hiring brief, asks useful questions, searches a profile pool through MCP tools, judges every must-have against quoted work evidence, and proposes up to five qualified people. Nothing is saved until a human approves it.

**Run it.** `pip install -r requirements.txt && make test` (Python 3.10+) runs 50 tests in about 12 s with no credentials. `make demo` runs all five briefs through HTTP and MCP. `make eval` writes the baseline-vs-improved report. Unseen data: `python scripts/run_all_briefs.py --profiles their_profiles.json --briefs their_briefs.json`.

---

## 1. Architecture

```mermaid
flowchart LR
    R[Recruiter / test script] -- HTTP JSON + Idempotency-Key --> API[api.py<br/>stdlib HTTP server + console UI]
    API --> SVC[HireSenseService<br/>session ops · approvals · answers]
    SVC <--> DB[(SQLite<br/>sessions · approvals ·<br/>idempotency · traces)]
    SVC --> AG
    subgraph AG[Agent harness]
      direction TB
      OB[observe] --> DX[diagnose<br/>named symptoms] --> DE{decide}
      DE -- forced move --> VA
      DE -- real choice --> LLM[(OpenAI-compatible LLM<br/>env: base URL / model / key)]
      LLM -- action JSON --> VA[validate<br/>schema · allowances · dead searches]
      VA --> AC[act: search · assess · verify ·<br/>ask_recruiter · propose_change · finish]
      AC -- finish --> AU[audit shortlist<br/>quotes verbatim? all met?]
      AU -- problems --> OB
    end
    AC -- tool calls --> GW{Gateway}
    GW -- stdio --> MCP[MCP server<br/>search_profiles · read_profile ·<br/>save_shortlist*]
    GW -. tests .-> TL[in-process tools]
    MCP --> IDX[Profile store + normaliser<br/>injection guard · BM25 + literal terms]
    MCP -- *checks approval token --> DB
    AC --> SC[Evidence scorer<br/>16 features + logistic regression]
    SC -. low confidence only .-> LLM
    C[Independent MCP client] -- stdio --> MCP
```

Plain-text version: `Recruiter → HTTP API → Service (SQLite state) → Agent harness [observe → diagnose → decide (LLM on real choices) → validate → act → audit] → {MCP tools for data, evidence scorer for verdicts} → shortlist → human approve → save_shortlist (token-checked)`.

| Module | Responsibility |
|---|---|
| `profiles.py` | Tolerant loader (only `id` guaranteed). Splits text into quotable units with JSON paths and dates. Computes years from merged job intervals. Flags contradictions, overlaps and duplicates. |
| `sanitize.py` | Detects prompt injection and removes it from evidence and LLM context. Fences untrusted text. |
| `ontology.py` + `data/skills_ontology.json` | 52 canonical skills with aliases (k8s = Kubernetes), adjacency (Pulsar ~ Kafka) and false friends (JavaScript ≠ Java, "Kafka-like" ≠ Kafka). Skills it doesn't know become literal `term:` skills (Salesforce, Apex, S/4HANA), which flow through search, scoring and audit unchanged. |
| `requirements.py` | Turns a brief into must-haves, preferences, inferred assumptions, unknowns and questions. A rule parser gives the draft (including unknown tech terms); the LLM corrects it; every skill is re-normalised through the ontology, and must-haves the brief doesn't mention are demoted. |
| `search.py` | BM25 with three modes (`literal`, `synonyms`, `adjacent`), staged *rarest-first* retrieval and soft filters (unknown values pass). |
| `scoring.py` | **The applied-AI component** (§4). |
| `agent.py` | The harness (§5): diagnosis, policy, validation, actions, audit; plus ranking, shortlist rules, feedback, mid-run questions, incremental requirement changes and scenario comparison. |
| `llm.py` | OpenAI-compatible client: budgets, JSON repair, metering, 429 backoff, `MockLLM` for offline runs. |
| `mcp_server.py` / `mcp_gateway.py` | MCP tools over stdio (works with SDK v1 and v2). The agent calls tools only through a gateway. |
| `state.py` / `api.py` | Session state machine, approval tokens, idempotency and traces. Standard-library HTTP, so setup has no web-framework dependency. Serves the console (`ui/`) at `/`. |

## 2. State design

```
CREATED → AWAITING_CLARIFICATION ─clarify→ READY ─run→ SEARCHING ─┬→ AWAITING_APPROVAL ─approve→ SAVED
                │                                                 └→ AWAITING_RECRUITER ─answer→ SEARCHING (continues)
                └─ answer implies a must-have change → PENDING_REQUIREMENT_CHANGE ─approve <chg>→ READY (work kept)
AWAITING_APPROVAL ─refine(feedback)→ AWAITING_APPROVAL (re-ranked)    ─reject→ AWAITING_FEEDBACK
```

- **One SQLite file** with five tables: `sessions` (JSON document + version), `approvals` (single-use tokens bound to session, action and payload hash), `idempotency` (key → stored response), `traces` (append-only events) and `saved_shortlists`.
- **Optimistic concurrency:** every save checks the version, and per-session locks in the API serialise mutations. Concurrent duplicate requests with the same `Idempotency-Key` wait on a per-key lock and then replay the stored response (`Idempotent-Replay: true`).
- State survives restarts and the gaps between human actions. Tests script the answers and approvals over HTTP.
- **Human gates are enforced in code, not prompts.**
  1. `save_shortlist` (the MCP tool itself) refuses unless it receives a token from `POST /approve` for *that exact payload*. The token is single-use, and editing the payload after approval invalidates it.
  2. Any clarification answer or feedback that would change a must-have becomes a *pending change*. `run` returns **409** until a human approves or rejects it. Approval is **incremental**: candidates already judged are kept, years/location are recomputed from stored facts, only new skill must-haves are re-judged (one profile read each), and the agent keeps searching in a new search epoch. The history records before/after.
  3. When the agent itself pauses to ask (`AWAITING_RECRUITER`), the question names the exact change; only an explicit "approve" applies it.

## 3. What the LLM decides vs. what code decides

| LLM decides | Code decides |
|---|---|
| Corrections to the brief parse (re-validated through the ontology; skills it invents are dropped) | Whether a must-have is met / not met / unknown (scorer + rules) |
| Clarifying-question wording | Shortlist rules: ≤ 5, every must-have met, unknowns → provisional, duplicates out |
| **The next action on real choices**: which search strategy, which candidate to re-check, whether to ask the recruiter, when to stop | The diagnosis (named symptoms); forced moves (judge waiting candidates, stop when enough / budget low); action validation and allowances; dead-search and no-progress guards; the pre-finish audit; step, call, token and spend caps |
| Verdicts in the ambiguous band (confidence < 0.6), with an exact quote that code checks is verbatim | Years and location (deterministic), ranking, approval and save |

The LLM never sees raw profile JSON in the improved system, only fenced, injection-stripped evidence. It cannot change a must-have, and it cannot save. **Grounding:** a must-have the LLM proposes is kept only if it is in the rule draft or names a skill the brief text mentions; anything else is demoted to an unknown. This came from testing the real-model path against a fake OpenAI-compatible server that hallucinates a requirement, proposes illegal actions, returns broken JSON and fabricates quotes (`tests/test_real_llm_path.py`).

## 4. Applied-AI component: evidence scorer

- **Problem.** Given (must-have, profile), predict *met / not_met / unknown*, return the exact quoted evidence, and give a calibrated confidence. Keyword matching fails on the messy cases: claims with no work behind them, stale experience, adjacent skills, hedged wording, JavaScript ≠ Java, mobile work offered as backend, and contradictory dates.
- **Representation.** A profile becomes quotable units (job sentences, titles, summary, skills entries) carrying dates. A pair becomes 16 features: evidence in a recent job / any job / only in jobs with bad dates; number of recent jobs; months; years since last use; claim-only; adjacent-only; strong-verb depth; hedges; client-side context; maintenance-only; title-only; no jobs; and TF-IDF similarity between the requirement expansion and recent work text.
- **Model.** Multinomial logistic regression trained on the **tune split only**. C=0.3 was chosen by 5-fold profile-grouped CV on tune. Inference is ~20 lines of plain Python reading `models/evidence_lr.json`. Hard constraints from the brief stay as rules on top (e.g. a *backend* language requirement can't be met by Android work).
- **Generalisation.** The features describe *where and when* a skill appears (recent job vs. claim, depth, hedges, dates), not *which* skill. So the same weights judge skills never seen in training: literal `term:` skills like Apex or ABAP are scored with no retraining (tested on an unseen pool in `tests/test_unseen_inputs.py`).
- **Baseline.** Keyword-anywhere (alias substring anywhere in the profile JSON).
- **Evaluation** (`reports/scorer_eval.md`, skill must-haves only):

| Held-out (120 verdicts, never used for fitting or thresholds) | Accuracy | Macro-F1 |
|---|---|---|
| Keyword baseline | 0.892 | 0.799 |
| Rubric heuristic (hand rules) | 0.975 | 0.951 |
| **Learned scorer** | **0.975** | **0.951** |

- **Reading this honestly.** The learned model *ties* a carefully hand-written rule set on accuracy. It beats keyword matching clearly (+8 pts accuracy, +15 pts macro-F1). Its extra value is a **probability**, which the agent uses to send only uncertain verdicts (≈5% of them) to the LLM. That routing is what makes the cost cut possible without losing quality. Calibration is moderate: mean confidence is 0.84 on correct verdicts vs 0.76 on wrong ones, and 1 of the 3 held-out errors falls inside the routed band.
- **Why not LLM-only.** One call per candidate × must-have is the baseline in §6: 2.6× the calls and 2.4× the tokens. It also varies run to run, gives injected text a direct path into the verdict, and can't be unit-tested. The scorer is deterministic, explainable (each verdict lists its reasons) and testable.

## 5. Agentic adaptability: the harness

The loop is **observe → diagnose → decide → validate → act → trace**. Before every step, the harness turns raw state into **named symptoms**, and the decision is made against those, not against a fixed order.

| Symptom (computed by code) | Typical action |
|---|---|
| `not_started` | search with the brief's own words |
| `productive` (last page yielded qualified people) | fetch the next page of the same strategy |
| `no_results` | broaden: synonyms → adjacent skills |
| `noisy_results` (full page, < 25% qualify) | rarest must-have first |
| `bottleneck` (one must-have rejects ≥ 50% of excluded people) | **targeted search**: only people who have that skill |
| `borderline_candidates` (could qualify, but a must-have is unknown or low-confidence) | **verify**: re-read and adjudicate that candidate's weak verdicts |
| `unknown_hotspot` | surfaced to the decision-maker |
| `scarce` (all strategies tried, < 3 qualified) | **ask_recruiter** whether to relax the most restrictive must-have the recruiter hasn't already ruled on; else **propose_change** |
| `enough` / `budget_low` | finish |

**Actions:** `search(mode, order, target)`, `assess(n)`, `verify(id)`, `ask_recruiter(...)` (pauses the run; `POST /answer` resumes it), `propose_change(...)` (pending until approved), `finish`.

**Who decides.** Forced moves are taken by the harness without spending a model call: judge waiting candidates, stop when there are enough strong people, stop when the budget is nearly gone. Every *real* choice goes to the model. It sees a compact observation (the diagnosis, recent searches, allowances, blocked searches, topics already answered) and returns `{action, args, reason}`. The deterministic policy above is the model's fallback, never its input.

**Guard rails (code, not prompt)**
- *Validator:* action schema, legal targets, allowances (1 question, 1 proposal, 4 verifications per run). Relaxing filters or changing must-haves directly is refused.
- *Dead-search block:* a search that returns nothing new is blocked for the rest of that requirement set.
- *No-progress guard:* the same action with an unchanged state ends the run.
- *Assess-first rule; budget at ≥ 80% forces finish.*
- *No repeat questions:* topics answered in clarification are never asked again. B4's recruiter refused relocation up front, so the agent asked about years instead.
- *Must-have immutability:* a mid-run change applies only when the recruiter explicitly answers "approve" to a question naming the exact change. The searches after it start a new "epoch", so earlier dead ends don't block them.
- **Audit before finishing:** every shortlisted person is re-read over MCP. All must-haves must be met, every "met" quote must be verbatim in the profile, and no duplicates or rejected people are allowed. Failures are excluded and the agent **keeps working** (up to 2 audit rounds). Tested by planting a fabricated quote.

**Observed routes, same code** (`traces/`, "How the harness behaved" in the UI):
- **Clear / vague:** search → judge → finish (enough strong people after one page).
- **Transferable:** "payments" rejects most people → targeted payments-only search → +1 qualified; verifies a borderline payments claim.
- **Complex:** targeted search on leadership, the bottleneck → synonyms → adjacent → finish.
- **Hard to fill:** literal → synonyms → adjacent → targeted low-latency → rarest-first → *scarce* → asks the recruiter (years 10 → 8, approved) → searches again under the new requirement → audit → finish.

## 6. Evaluation (`reports/eval.md`)

**Conditions.** Live model: **Groq `openai/gpt-oss-120b`**, temperature 0, free tier, run on 2026-12-06. 3 runs per brief per system; same data, labels and parse. In-process tools; CPython 3.12.16 on x86_64 macOS. A frozen copy of this run (outputs, traces, report, console) is in `runs/live_groq_gpt-oss-120b_2026-12-06/`.

| Metric | Baseline (fixed chain, LLM reads every profile) | Improved (adaptive + scorer) |
|---|---|---|
| Shortlist precision (judged) | 0.80 | **0.95** |
| nDCG@5 (judged) | 0.83 | **0.96** |
| Evidence accuracy, held-out labels | 0.893 | **0.992** |
| Evidence accuracy, all judged verdicts | 0.871 | **0.993** |
| Quoted evidence verbatim in profile | 0.65 | **1.00** |
| Constraint violations in shortlists | 2 | **0** |
| Recall of labelled-qualified people | **0.97** | 0.91 |
| LLM calls / tokens (5 briefs) | 116 / 68.5k | **32 / 19.8k** |
| Est. cost (list price) | $0.0208 | **$0.0036 (−83%)** |
| Median / P95 wall per brief | 374 s / 697 s | **147 s / 244 s** |

- **The 50% cost stretch goal is met with a real model: −83% cost, −73% calls, −71% tokens, while quality rises.** Offline (MockLLM, which meters real prompt sizes) the same comparison gave −61%; the live gap is wider because real token counts moved apart: the baseline used 68.5k (52.3k metered offline) and the improved system 19.8k (22.3k metered).
- **A real model did not rescue the fixed chain.** Offline, the baseline's "LLM" judgement was a keyword judge, and I expected a real model to raise its quality. It did not: live baseline evidence accuracy is 0.893 on held-out labels, 35% of its quotes are not verbatim in the profile, and it still shortlists 2 people who fail a must-have (B4 P242, B5 P056). The improved system's gains come from the evidence scorer and the audit, not from the model.
- **Recall drops on B2** (0.53 vs 0.87), deliberately: the improved agent stops once it has 5 strongly qualified people instead of reading everyone. For a recruiter that is the right trade, but it is a trade.
- **Latency is dominated by free-tier rate limits.** LLM time is over 99% of wall time, and many calls waited about 11 s on 429 back-off instead of 1–3 s. The numbers compare the two systems on the same tier, not the model's speed; the improved system's advantage comes from making 73% fewer calls.
- **Live behaviour the mock could not show.** gpt-oss-120b sometimes proposed an invalid next action (verifying an unassessed candidate, a disallowed proposal); the validator rejected it and a repair retry fixed it. On B4 (hard), 5 of 17 next-action decisions failed twice and that step fell back to the deterministic policy; the run finished, each fallback is in the trace and the audit passed. Shortlists also vary slightly between live runs at temperature 0 (B1's fifth pick was P197 in the demo run and P164 in the last eval run).

**Labels.** About 30 profiles per brief (150 pairs, 630 verdicts) under `labels/RUBRIC.md`, written **before any scorer code existed**. Sampling: top keyword matches + relevant traps + random fill. A third (10 per brief) is held out, chosen by seeded shuffle before labelling. **The verdicts were AI-drafted against the rubric, then human-reviewed:** a stratified sample of 30 pairs (6 per brief, covering qualified, provisional and excluded cases and both splits; `labels/REVIEW.md`, `labels/review.csv`) was checked by hand against the full profiles, and **30/30 were confirmed with no corrections.** The remaining 120 pairs are AI-drafted and unreviewed.

## 7. Failure analysis: one real error

- **Symptom.** On the tune split, every "low-latency **trading**" verdict for embedded/C++ engineers came out `unknown` instead of `not_met`. Embedded engineer P085 (Pune, 11.7 yrs, C++) appeared on B4's **provisional** list for a trading role.
- **Cause.** `claim_only` fired when *any one* part of a multi-part requirement appeared in the skills list ("low-latency"). The rule ignored that the *trading* part appeared nowhere. A second contributor: "order book / matching engine" were mapped only to low-latency, not to trading, even though the brief defines trading experience with exactly those words.
- **Fix.** A requirement counts as claimed only if *every* part is mentioned somewhere and some part is only claimed (`scoring.py`, marked `FIX (failure story)`). The domain terms were also added to `trading` (ontology v3 changelog). A regression test covers it.
- **Measured impact** (`reports/failure_before.txt` / `failure_after.txt`):
  - low_latency_trading verdict errors: **7/30 → 0/30**
  - B4 provisional list: **['P085', 'P226'] → []**. P226, a genuinely qualified person, moved to the shortlist.
  - Held-out skill-verdict accuracy / macro-F1: **0.942 / 0.900 → 0.975 / 0.955** (final, after the backend-context rule and CV-chosen regularisation: 0.975 / 0.951).

## 8. Safety and reliability

- **Prompt injection.** Detected per sentence (13 patterns) and removed from evidence and LLM context. LLM prompts fence profile text as data. The trace records "quarantined, no rank effect". **A test checks the injected and clean versions of a real match get identical verdicts**, so detection is neither a penalty nor a boost.
- **Job-relevant signals only.** Ranking uses must-have confidence, preferences and the soft experience cap. Name, gender, age proxies, school and employment gaps are never features. A test checks that changing the name changes nothing. City matters only when the brief makes location a requirement.
- **Malformed output.** Tolerant JSON extraction → one repair prompt → deterministic fallback. Adjudications must quote verbatim or they are rejected.
- **Tool failure.** Each call is retried once. Persistent failure isolates the candidate (`status=error`, never shortlisted) and the run continues. `traces/failure_recovery.jsonl` shows injected faults: 3 malformed outputs, a disconnect, periodic timeouts.
- **Spend.** Caps on steps, LLM calls, tokens and USD. The 429/5xx backoff suits free tiers.
- **Duplicates.** Idempotency keys on every POST, duplicate *profiles* detected by signature, duplicate ids rejected at load.

## 9. Feedback vs. learning

`POST /refine` turns recruiter reactions into **session state**:
- `reject_candidate`: the candidate is excluded. If the reason is "too junior", a soft preference for more years is added.
- `prefer <term>`: "fintech" maps to payments|trading evidence.
- `change_must_have`: becomes a pending change that needs approval.

The shortlist is re-ranked and the diff is returned (`removed`, `added`). **No model weights change.** A test checks the scorer file's hash is unchanged. *Model learning* would mean pooling reviewed feedback across many sessions, turning it into labelled (requirement, profile, verdict) rows, retraining the scorer offline, re-checking held-out metrics, then versioning and rolling out the new weights. That affects every future session; session feedback affects only this one.

## 10. Scenario comparison (hard-to-fill brief B4)

| | Strict (as written) | Relaxed what-if (location → preference, years −2) |
|---|---|---|
| Qualified | 2 (P226, P113) | 3 (+P205) |
| What you trade | nothing | P205 is in Mumbai, so relocation is needed |
| LLM calls | 10 | 14 |

The what-if does not change the session. Adopting it is a must-have change and needs approval.

## 11. Limitations of synthetic data

- Template sentences are repetitive ("Built X and Y services handling Nk rps"). That flatters keyword and BM25 methods and makes "scaled them to N users" a learnable artefact.
- Two template oddities ("Migrated a monolith to Kafka microservices backed by Java") read unnaturally.
- Only 17 `unknown` training examples, so calibration for that class is weak.
- Only 4 client-side examples, which is why that constraint is a rule, not a learned weight.
- Labels were AI-drafted by one labeller; a 30-pair human review agreed 30/30, which is encouraging but small, and is not a full inter-annotator agreement study.
- The held-out set was *read* during labelling, as all labels are, though no fixes were chosen from held-out errors.
- Company "kind" (product vs services) is inferred from names, which is unreliable on real data.
- Skills outside the ontology are matched literally: no synonyms or adjacency ("SFDC" won't match "Salesforce"). Offline, lowercase tool names in a brief ("elixir") are not detected; the LLM parse catches them.
- Real profiles carry PDFs, gaps, non-English text and far more title noise.

## 12. Design for 10M profiles and 1,000 concurrent users

- **Offline ingestion pipeline (queue + workers).** Normalise, detect injection, extract units with dates, tag skills with the ontology, embed recent-work units. Store:
  - units and features in Postgres, partitioned by profile id
  - a sparse index (OpenSearch BM25, fields per skill)
  - a vector index (HNSW / pgvector / Vespa)

  Re-run only on profile change. Precompute per-profile skill feature vectors, so scoring at query time is a dot product.
- **Query path.** Hybrid retrieval (BM25 + ANN, filters pushed down to the index), top ~500 → scorer on precomputed features (≈µs each) → LLM only on the ambiguous band of the top 50. The cost per brief stays nearly flat as the pool grows. The `search_profiles` contract is unchanged; only its backend changes.
- **Sessions.** Stateless API pods behind a load balancer. Session state in Postgres (same document + version model), approvals and idempotency in Postgres/Redis. Agent runs as jobs on a worker queue (with per-tenant concurrency limits), each polled by `GET /sessions/{id}`.
- **1k concurrent sessions × ~10 LLM calls** at peak is about 170 calls/s. That needs a pooled LLM gateway with per-tenant budgets, caching of brief parses, batching of adjudications, and fallback across providers. A self-hosted model behind vLLM handles the high-volume, low-difficulty calls.
- **Observability.** Traces go to an OLAP store (ClickHouse) for cost per brief, P95 by step type and strategy effectiveness. Feedback goes to a labelling queue for offline retraining (§9).
- **MCP.** Move to streamable-HTTP transport behind auth; tools become thin clients of the services above.

## 13. Assumptions and disclosures

- **Recency.** As-of date **2026-12**; evidence is recent if its job ended ≥ 2021-12. A range like "5–8 years" has a hard lower and soft upper bound (asked as a question; a recruiter can make it hard, with approval).
- **Inferred requirement.** "Strong" with no number is read as ≥ 3 years. This is flagged as inferred, and a question is asked.
- **Offline MCP / LLM.** Tests run tools in-process for speed; the demo, one test and the independent client use real MCP over stdio. The model that produced the committed outputs is named at the top of `outputs/SUMMARY.md`, in every `llm_call` trace event and in the console header. `make check-llm` verifies a key with one tiny call; `make live` regenerates outputs, traces, evaluation and the console with that model. Offline runs use the deterministic MockLLM: the real code path, with the policy standing in for the model's answer.
- **Model:** Groq free tier, `openai/gpt-oss-120b` (OpenAI-compatible, JSON mode). Ollama `qwen3:8b` runs locally. Claude Haiku 5.5 is also supported through Anthropic's OpenAI-compatible endpoint; the same three env variables work for any provider.
  - *Why Haiku:* the model makes short JSON decisions only; at $0.10 / $0.50 per million tokens the five briefs cost under a cent.
  - *Client changes:* Claude rejects `temperature` below 1 and `json_object` mode, so the client omits them for Claude and drops optional parameters on a 400 elsewhere (tested).
  - Keys are never committed or logged; reviewers supply their own through the env variables.
- **AI tools.** Claude (Anthropic) was used for planning, code scaffolding, the data generator and drafting this note. The 630 label verdicts were drafted by Claude reading every profile against the rubric before any scorer existed. I reviewed a stratified sample of 30 pairs by hand and confirmed all 30. All decisions are logged in `NOTES.md`. I can explain and change any part live.
