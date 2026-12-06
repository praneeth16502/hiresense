# HireSense: agentic AI shortlist service

This service works like a technical recruiter. It reads a hiring brief, asks clarifying questions, searches profiles through **MCP tools** and changes search strategy when results are thin. It checks every must-have against **quoted work evidence** and recommends up to five qualified people. Nothing is saved until a human approves it.

Start with **`docs/ENGINEERING_NOTE.md`**. Decision log: `NOTES.md`. Plain-language brief and checklist: `ASSIGNMENT.md`.

## Setup (about 5 minutes, no credentials)

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.10+
pip install -r requirements.txt                         # mcp, scikit-learn, numpy, pytest
make test                                               # 50 tests, about 4 s  (or: python -m pytest -q tests)
```

Without LLM settings, everything runs on a deterministic **MockLLM**. To use a real model, set three environment variables (any OpenAI-compatible endpoint):

```bash
# Groq free tier (default; key from console.groq.com/keys)
export LLM_BASE_URL=https://api.groq.com/openai/v1
export LLM_MODEL=openai/gpt-oss-120b
export LLM_API_KEY=<your key>   LLM_TEMPERATURE=0

# or local Ollama:  LLM_BASE_URL=http://localhost:11434/v1   LLM_MODEL=qwen3:8b   LLM_API_KEY=ollama
# or Claude (paid): LLM_BASE_URL=https://api.anthropic.com/v1/   LLM_MODEL=claude-haiku-5-5
make demo eval ui        # regenerate outputs, traces, evaluation and the console with the live model
```

**Keys are never committed or logged.** `.env` is git-ignored, and traces record model name, tokens and cost but no headers. Reviewers use their own key through the same three variables; without one, everything runs offline.

The client handles provider quirks itself. For Claude it leaves out `temperature` and `json_object` mode, which Claude's compatibility layer rejects. For unknown providers, a 400 response makes it drop optional parameters and retry, so nothing silently falls back to the offline policy.

## See it

`make api`, then open **http://127.0.0.1:8000/**. The console has three areas:

- **Recorded runs (one per brief).**
  - *Overview:* the brief with must-haves highlighted, a pool-to-shortlist funnel, each search step and why it was taken, run cost, questions asked and human-control events.
  - *Shortlist:* a verdict matrix in which every row opens the exact quoted evidence; plus the provisional list, near misses, the strict-vs-relaxed scenario and the feedback diff.
  - *Trace:* a filterable, searchable event log.
- **Evaluation:** an interactive breakdown.
  - Where the model's tokens go, baseline vs improved.
  - A per-brief comparison chart with a metric switcher.
  - A *routing threshold slider* showing the cost/accuracy trade-off on the 120 held-out verdicts.
  - A confusion matrix (scorer vs keyword match) and the scorer's learned weights per class.
  - The failure story and the fault-injection run.
- **New run:** live against the API. Type any brief, answer the agent's questions, approve must-have changes, then approve and save.

`ui/index.html` also works when opened as a plain file (replay only). Rebuild it with `make ui` after `make demo eval`.

## Commands

| Command | What it does |
|---|---|
| `make test` | 50 functional and quality tests (one command) |
| `make demo` | Runs all 5 briefs through the **HTTP API with tools over MCP stdio**: clarification, an approved must-have change, scenario comparison, feedback, approval, failure recovery. Writes `outputs/*.json`, `outputs/SUMMARY.md` and `traces/*.jsonl` |
| `make eval` | Baseline vs improved on the same tests → `reports/eval.md` |
| `make train` | Refits the evidence scorer on the **tune** split → `models/evidence_lr.json`, `reports/scorer_eval.md` |
| `make ui` | Bundle recorded runs + evaluation into `ui/index.html` |
| `make mcp-demo` | Independent MCP client (official SDK only) |
| `make api` | HTTP API on :8000 (`python -m hiresense.api --mcp` routes tools through MCP) |
| `make data` / `make labels` | Regenerate the seeded data / rebuild `labels.csv` from the hand labels |

**Unseen inputs:** `python scripts/run_all_briefs.py --profiles path/profiles.json --briefs path/briefs.json`. Only `id` is required in profiles.

## HTTP API

```bash
curl -s -XPOST localhost:8000/sessions -H 'Idempotency-Key: k1' -d '{"brief":"Senior backend engineer in Bengaluru, 5-8 years, strong Java and Kafka"}'
curl -s -XPOST localhost:8000/sessions/$SID/clarify -d '{"answers":{"q_years_cap":"soft"}}'   # runs the agent
curl -s localhost:8000/sessions/$SID/results          # shortlist, provisional, near misses, quoted evidence
curl -s -XPOST localhost:8000/sessions/$SID/refine  -d '{"feedback":[{"type":"prefer","term":"fintech"}]}'
curl -s -XPOST localhost:8000/sessions/$SID/approve -d '{"target":"shortlist"}'   # issues token → save_shortlist
curl -s localhost:8000/sessions/$SID/trace
```

Other endpoints: `GET /sessions/{id}`, `POST /sessions/{id}/run`, `POST /sessions/{id}/answer` (reply `approve`/`keep` when the agent pauses to ask), `POST /sessions/{id}/reject`, `POST /sessions/{id}/scenarios`, and `approve`/`reject` with `{"target":"chg_1"}` for must-have changes.

## Layout

```
data/        profiles.json (250) · briefs.json (5) · skills_ontology.json · messy_manifest.json (28 trap profiles)
labels/      RUBRIC.md · labels_raw.txt (hand labels) · labels.csv (630 verdicts, split tune/heldout) · sample.json
hiresense/   profiles · sanitize · ontology · requirements · search · scoring · agent · llm · state · tools · mcp_server · mcp_gateway · api
scripts/     generate_data · make_label_sheet · build_labels · train_scorer · run_eval · run_all_briefs · mcp_client_demo
models/      evidence_lr.json
reports/     scorer_eval.md · eval.md/json · failure_before.txt · failure_after.txt
outputs/     per-brief results + SUMMARY.md     traces/  per-brief JSONL traces + failure_recovery.jsonl
docs/        ENGINEERING_NOTE.md
ui/          template.html → index.html (demo UI, served at / by the API)
```

## AI-tool disclosure

Claude (Anthropic) helped plan the work, scaffold the code, write the data generator and draft the documentation. It also drafted the label verdicts by reading each profile against the rubric before the scorer existed; I reviewed a stratified sample of 30 pairs by hand and confirmed all 30. I can explain and change any part of this live.
