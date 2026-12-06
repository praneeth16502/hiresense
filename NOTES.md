# NOTES: decision log

One entry per decision, newest at the bottom. Each has the **Decision**, *Why*, *Alternatives*, and *Status*.
Status values: `PROPOSED` · `CONFIRMED` (built and verified) · `REVISED` (changed; see the linked entry).
Every assumption here also appears in `docs/ENGINEERING_NOTE.md` §13.

---

### D01 · Scope: thin everywhere except 4 pillars
- **Decision:** Go deep on the adaptive loop, the evidence scorer, the approval gate and evaluation. Keep the API, MCP and data generation minimal but working.
- *Why:* The brief says so directly, and those areas carry about 70% of the score.
- *Status:* CONFIRMED

### D02 · "As of" date = 2026-12
- **Decision:** Fixed `AS_OF=2026-12` (env `HIRESENSE_AS_OF`). `end: null` runs to AS_OF.
- *Why:* Reproducible, stable tests.
- *Status:* CONFIRMED

### D03 · Recency
- **Decision:** Evidence counts if its job ended ≥ 5 years before AS_OF (≥ 2021-12). Stale-only evidence = not met.
- *Revised from:* the 2/5-year buckets in the first draft. A single cut-off is simpler to label consistently; the scorer still gets *years since last use* as a continuous feature.
- *Status:* REVISED → CONFIRMED

### D04 · Data: seeded generator + 28 hand-written trap profiles
- **Decision:** `scripts/generate_data.py` (seed 42) builds 222 template profiles across 10 archetypes plus 28 hand-written traps covering all 9 messy-case types and duplicates. Ids are shuffled; `messy_manifest.json` lists the traps. No LLM was used.
- *Alternatives:* fully LLM-generated (rejected: varies run to run, hides the traps).
- *Status:* CONFIRMED

### D05 · Missing data → unknown, never not_met
- **Decision:** Tolerant loader. Missing fields, no jobs or contradictory dates → `unknown`. Malformed records are skipped with a load error, never a crash.
- *Status:* CONFIRMED (tests: only-id profile, malformed records)

### D06 · LLM access: OpenAI-compatible from env + MockLLM
- **Decision:** `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`. MockLLM is used when unset. It returns the deterministic policy's answer but meters the real prompt size.
- *Status:* CONFIRMED

### D07 · Applied-AI component = evidence scorer
- **Decision:** 16 hand-designed features per (requirement, profile) → 3-class logistic regression trained on the tune split, with plain-Python inference. Baseline: keyword-anywhere.
- **Result (held-out, 120 verdicts):** 0.975 accuracy / 0.951 macro-F1 vs keyword 0.892 / 0.799. It ties the hand-rule heuristic on accuracy; its added value is the confidence used to route ≈5% of verdicts to the LLM.
- *Status:* CONFIRMED

### D08 · Semantic similarity: own TF-IDF, no sentence-transformers
- **Decision:** Small TF-IDF cosine in plain Python.
- *Revised from:* MiniLM embeddings with a TF-IDF fallback. The build environment couldn't install packages, and embeddings add a download to the "10 minutes, no credentials" setup. On this synthetic text TF-IDF is enough; embeddings belong in the 10M design.
- *Status:* REVISED

### D09 · Retrieval: BM25 with literal / synonyms / adjacent modes + rarest-first
- **Decision:** In-memory BM25 over raw tokens (literal) or ontology-normalised skill tokens (synonyms / adjacent). Staged rarest-first retrieval uses document frequencies returned by the tool.
- *Status:* CONFIRMED

### D10 · Agent: LLM picks from a fixed action menu; code validates
- **Decision:** Actions `search(mode, order, relax_filters)`, `assess(n)`, `finish`. Invalid proposals are rejected and traced, and the deterministic policy is used instead.
- **Stopping:** 5 qualified people with weakest confidence ≥ 0.7; strategies exhausted; step cap 14; LLM-call / token / spend caps.
- **Observed:** B3 and B4 make 3 strategy changes each; B5's switch to synonyms adds a qualified person; B1 correctly stops after one search.
- *Status:* CONFIRMED

### D11 · Ranking signals
- **Decision:** Must-have confidence, preference matches, soft experience cap, recruiter feedback. City only when the brief requires a location. Name, gender, age, school and gaps are never used.
- *Status:* CONFIRMED (test: changing the name changes nothing)

### D12 · Prompt injection
- **Decision:** 13 sentence patterns. Matching sentences are removed from evidence and LLM context and fenced as data in prompts. Detection has no rank effect.
- *Status:* CONFIRMED (test: injected vs clean profile give identical verdicts)

### D13 · State: SQLite + versions + idempotency keys
- *Status:* CONFIRMED (tests: replay returns the same session; duplicate approve replays)

### D14 · Human approval enforced in code
- **Decision:** `save_shortlist` requires a single-use token bound to session, action and payload hash. Must-have changes become pending, and `run` returns 409 until they are approved.
- *Status:* CONFIRMED (tests: forged, tampered and reused tokens are refused)

### D15 · Feedback = session state, not learning
- *Status:* CONFIRMED (test: the scorer file's hash is unchanged after feedback)

### D16 · Labels
- **Decision:** 150 (brief, profile) pairs, 630 verdicts, written before any scorer code existed. Split 20 tune / 10 held-out per brief by seeded shuffle, fixed before labelling.
- **Who labelled:** Claude, reading every profile against `labels/RUBRIC.md` at Praneeth's request (EOD deadline). The generator's planted information was not consulted. **Praneeth to spot-check before submitting**; the note discloses this.
- *Status:* CONFIRMED. Human review of a stratified 30-pair sample on 2026-12-06: 30/30 agreed, no corrections.

### D17 · Baseline vs improved
- **Baseline:** a fixed chain (2 pages of one synonym search, assess everyone) in which the LLM reads every full profile and judges every must-have.
- **Improved:** the adaptive agent, the scorer, the LLM only for ambiguous verdicts, and trimmed, fenced context.
- **Result:** cost −60%, tokens −58%, calls −62%. Precision 0.80 → 0.95, violations 2 → 0. Recall 0.97 → 0.91 (early stop).
- *Status:* CONFIRMED

### D18 · Stack
- **Decision:** Python 3.10+, the official `mcp` SDK (v1 and v2 both supported), scikit-learn (training only), pytest, SQLite. **HTTP uses the standard library**, not FastAPI.
- *Revised from:* FastAPI. Fewer dependencies keeps the 10-minute setup safe, and the API is small.
- *Status:* REVISED

### D19 · AI-tool disclosure; commit hygiene
- **Decision:** The README and note disclose Claude's role, including labelling. Commits carry only Praneeth's name, with no co-author lines.
- *Status:* CONFIRMED

### D20 · Recommended model: Groq `openai/gpt-oss-120b`; local fallback Ollama `qwen3:8b`
- *Why:* The job is short JSON decisions: next action, ambiguous verdicts, parse corrections. Groq's free tier is OpenAI-compatible and gives about 1,000 requests and 200k tokens a day on gpt-oss-120b. The improved run needs about 22k tokens for all 5 briefs. Rate-limit (429) backoff is built in. Qwen3 is the strongest open tool-calling family at 8B (fits in ~8 GB).
- *Caveat (resolved):* the first committed outputs were produced with MockLLM (no network in the build environment). On 2026-12-06 a full `make live` ran on Groq `openai/gpt-oss-120b`; see D30.
- *Status:* CONFIRMED (Groq `openai/gpt-oss-120b`, run on 2026-12-06)

### D21 · Failure story = multi-part requirement wrongly marked "claimed"
- **Decision:** Fix `claim_only` to need every part to be covered; add trading-domain terms to the ontology.
- **Impact:** low_latency_trading errors 7/30 → 0/30; P085 removed from B4's provisional list.
- *Status:* CONFIRMED

### D22 · "Backend" qualifier is a hard rule, not a learned weight
- **Decision:** When the brief says "backend engineers", client-side (Android/iOS/UI) evidence cannot satisfy the language requirement.
- *Why:* Only 4 training examples, and CV-chosen regularisation (C=0.3) shrinks that weight. A brief-stated constraint should be deterministic anyway.
- *Status:* CONFIRMED (test: P203 not met, P187 met)

### D23 · Ontology changes only from tune-split observations
- **Decision:** v2 removed ambiguous aliases and added throughput phrases; v3 added trading terms, Spring Boot → Java, and hedges. Every change is logged in `_changelog`. None was chosen from held-out errors.
- *Status:* CONFIRMED

### D24 · Years range: hard lower bound, soft upper bound
- **Decision:** The upper bound only reduces ranking (−0.05), so experienced people aren't silently dropped. The agent asks a question about it, and a recruiter can make it hard (needs approval).
- *Status:* CONFIRMED

### D25 · Demo UI: one self-contained page, served by the API
- **Decision:** `ui/index.html` bundles the recorded runs (replay) and, when served by `make api`, adds a live mode that calls the HTTP endpoints. No framework and no build step beyond `scripts/build_ui.py`.
- **Design:** human-written text (briefs, quoted evidence) is set in a serif (Literata); the system's voice uses a grotesque (Familjen Grotesk). One highlighter mark links each must-have in the brief to the matching words in candidates' evidence. Verdicts use shape as well as colour.
- *Why:* reviewers can see the agent's reasoning (strategy changes, evidence, gates) in under a minute, and the live mode is ready for the interview.
- **v2 (console):** app shell with a sidebar of runs, a run-progress stepper, Overview / Shortlist / Trace tabs, and an evaluation page with interactive charts (token spend by purpose, per-brief comparison, routing-threshold slider, confusion matrix, learned weights). Chart colours were validated for colour-vision deficiency: blue = improved, orange = baseline; values are always labelled and every chart has a table view. Hash routing (#b4-shortlist, #evaluation) makes views linkable.
- *Status:* CONFIRMED

### D26 · Agent harness v2: diagnose → decide → validate → act → audit
- **Decision:** Before each step, code computes named symptoms (no_results, noisy_results, productive, bottleneck, borderline_candidates, scarce, enough, budget_low...). The policy, or the model, treats the symptom instead of walking a fixed strategy order.
- **New actions:** `verify(id)`, `ask_recruiter` (pauses; `POST /answer` resumes), `propose_change`, and targeted search (`order=target`).
- **Guard rails:** validator with allowances; dead-search block; no-progress stop; assess-first; budget at ≥ 80% → finish; no repeat questions; must-haves change only on an explicit "approve" answer (new search epoch after); **audit before finishing**, which re-reads the shortlist and checks quotes are verbatim, and keeps working if anyone fails.
- **Forced moves skip the model:** when there is only one sensible action (judge waiting candidates, enough strong people, low budget), the harness acts. The model is consulted only on real choices, with a compact observation.
- **Result:** routes now differ visibly by brief. Cost vs baseline is −61% (calls −72%); quality metrics unchanged; 50 tests.
- *Status:* CONFIRMED

### D27 · Use Claude through its OpenAI-compatible endpoint (not the native SDK)
- **Decision:** Run the submission on Claude, `claude-haiku-5-5` via `https://api.anthropic.com/v1/`, using the same `LLM_BASE_URL / LLM_MODEL / LLM_API_KEY` variables. The code stays provider-neutral.
- *Why not the native Anthropic SDK:* the brief requires an OpenAI-compatible API read from env so reviewers can plug in their own key. Claude's compatibility layer meets that without code changes.
- *Why Haiku 5.5:* the model only makes short JSON decisions (next action, the occasional uncertain verdict, brief parse). It is $0.10 / $0.50 per million input/output tokens, so the five briefs cost well under a cent.
- **Compatibility fixes found in Claude's docs:** temperature below 1 is rejected (400) on current models; `response_format` only accepts strict `json_schema` (`json_object` is a 400); `max_tokens` is always sent. The client now omits these for Claude and drops optional params on any 400 elsewhere. Before this fix every Claude call would have failed and silently fallen back to the offline policy. A test imitates these rules.
- *Caveat:* the brief says "free-tier, local or your own model", and the Claude API is paid. Groq (free) and Ollama (local) remain documented one-line alternatives. Stated as an assumption in the note.
- *Status:* REVISED: Claude stays supported, but the default for submission is back to Groq `openai/gpt-oss-120b` (free tier), which matches the brief's "free-tier, local or your own model" without needing an assumption. Ollama `qwen3:8b` is the local option.

### D28 · Unseen skills become literal requirements
- **Decision:** Tech terms the ontology doesn't know (capitalised words, acronyms, tokens with digits, slashes or + / #, minus generic role words, cities and years) become `term:` skills. They are matched literally in search, scored by the same evidence model, and audited the same way. LLM-proposed skills outside the ontology also become `term:` skills instead of always-unknown text requirements.
- *Why:* the audit found that "Salesforce developer with Apex" silently dropped the skills offline and would shortlist anyone in Mumbai with 3+ years. That violates must-haves on exactly the unseen inputs reviewers will try.
- *Result:* an unseen pool test shortlists only the real Salesforce developer; a skills-list-only claimant is provisional; others are excluded. The scorer generalises because its features are skill-agnostic.
- *Status:* CONFIRMED

### D29 · Approved must-have changes are incremental
- **Decision:** On approval, keep judged candidates, recompute structured verdicts, judge only new skill must-haves, re-rank and continue in a new search epoch. Previously everything was thrown away.
- *Status:* CONFIRMED (test: earlier work kept, only the new must-have re-judged)

### D30 · Live run on Groq `openai/gpt-oss-120b`; results frozen in `runs/`
- **What ran:** `make live` (temperature 0, Groq free tier, Python 3.12.16 on x86_64 macOS): all 5 briefs, then baseline vs improved with 3 runs per brief per system, then the console.
- **Bug found first:** every call failed with HTTP 403 "error code: 1010". Groq sits behind Cloudflare, which blocks urllib's default `Python-urllib/3.x` User-Agent. The fallback did its job (`llm_fallback` logged, `check-llm` reported FAILED instead of passing), but the run would have been offline. **Fix:** `hiresense/llm.py` now sends `User-Agent: hiresense/1.0`. Tests unchanged, 50 passed.
- **Results (live, 5 briefs × 3 runs):** shortlist precision 0.80 → 0.95; recall 0.97 → 0.91; nDCG@5 0.83 → 0.96; held-out evidence accuracy 0.893 → 0.992; verbatim quotes 0.65 → 1.00; shortlist violations 2 → 0; LLM calls 116 → 32; tokens 68,510 → 19,817; est. cost $0.02082 → $0.00364. The improved system gives up about 6 points of recall for precision and evidence accuracy.
- **Model behaviour seen in traces:** gpt-oss-120b sometimes proposed an invalid `next_action`: `verify` on a candidate not yet assessed, a proposal the brief did not allow, or a target that is not a must-have skill. The validator rejected each one. In B1, B2, B3 and B5 the repair retry always produced a valid action. **B4 (hard) is the weak spot:** 5 of its 17 `next_action` decisions failed both attempts and fell back to the deterministic policy for that step (24 LLM calls in the brief). The run still finished, every fallback is logged, and the shortlist passed the audit. B4 is where the model struggles with the action rules; tightening the prompt's list of allowed actions would be the next fix. (`traces/failure_recovery.jsonl` also shows fallbacks, but those are deliberate fault injection on MockLLM, not the live model.)
- **Timing:** the whole run took about 2 h 27 min, not the ~10 min estimated. Free-tier rate limits (429 → back-off retries) dominate: many calls took about 11 s instead of 1–3 s. Baseline runs took 2–11 min per brief and improved runs 45 s–4 min, so wall time compares the two systems, not model speed.
- **Frozen copy:** `runs/live_groq_gpt-oss-120b_2026-12-06/` holds the outputs, traces, `eval.md/json` and console from this run, with its own README. The top-level `outputs/`, `traces/`, `reports/` and `ui/` are overwritten by any rerun, and silently become MockLLM output if no key is set.
- **Setup found on a clean Mac:** system `python3` 3.9 cannot install `mcp` (needs 3.10+); used `uv venv --python 3.12`. The newest `cryptography` (pulled in by `mcp`) has no x86_64 macOS wheel and failed to build from source; installing with `--only-binary cryptography` picked 48.0.1.
- *Status:* CONFIRMED

---

## Open items before submission (only Praneeth can do these)
1. ~~Label review~~: done, 30/30 confirmed.
2. ~~Live run~~: done on 2026-12-06 (D30); results in `runs/live_groq_gpt-oss-120b_2026-12-06/`. Still to do: commit them with the `llm.py` fix, and revoke the Groq key used for the run.
3. **Push:** create an empty GitHub repo, then `git remote add origin <url> && git push -u origin main`. If the author email isn't yours: `git commit --amend --reset-author --no-edit` after setting `git config user.email`.
4. Optional: re-record the demo locally (fonts load there): `python scripts/record_demo.py`.
