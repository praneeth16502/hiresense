# HireSense: agentic AI shortlist service

This service works like a technical recruiter. It reads a hiring brief, asks clarifying questions, searches profiles through **MCP tools** and changes search strategy when results are thin. It checks every must-have against **quoted work evidence** and recommends up to five qualified people. Nothing is saved until a human approves it.

Start with **`docs/ENGINEERING_NOTE.md`**. Decision log: `NOTES.md`. Plain-language brief and checklist: `ASSIGNMENT.md`.

## Quick look

| How | What you get | Setup |
|---|---|---|
| **[Watch the demo](docs/demo.mp4)** | 76-second captioned walkthrough of the console | none |
| **[Open the hosted console](https://praneeth16502.github.io/hiresense/ui/)** | All five live-model runs and the evaluation, in replay mode | none |
| Open `ui/index.html` in a browser | The same console from your clone, offline | none |
| `make api`, then open http://127.0.0.1:8000/ | Live mode: type any brief, answer the agent's questions, approve and save | [Setup](#setup-about-5-minutes-no-credentials) |

The hosted and local copies are built from the live Groq `openai/gpt-oss-120b` run described [below](#live-model-results).

## Demo video

<video src="docs/demo.mp4" controls width="720"></video>

**[Watch the demo (`docs/demo.mp4`)](docs/demo.mp4)**: a 76-second captioned walkthrough of the console (recorded runs, shortlist evidence, trace, evaluation, and a new run with clarifying questions). It was recorded from the offline MockLLM build; the live-model results are below.

## Live-model results

One full `make live` run against **Groq `openai/gpt-oss-120b`** (temperature 0, 2026-12-06) is kept as a frozen copy in **[`runs/live_groq_gpt-oss-120b_2026-12-06/`](runs/live_groq_gpt-oss-120b_2026-12-06/README.md)**: per-brief outputs, traces, the baseline-vs-improved evaluation (3 runs per brief per system) and the console built from them. The top-level `outputs/`, `traces/`, `reports/` and `ui/` are overwritten by every rerun; that folder is not.

| 5 briefs × 3 runs, live model | Baseline | Improved |
|---|---|---|
| Shortlist precision (judged) | 0.80 | **0.95** |
| Recall of labelled-qualified people | **0.97** | 0.91 |
| nDCG@5 | 0.83 | **0.96** |
| Evidence accuracy, held-out labels | 0.893 | **0.992** |
| Quoted evidence found verbatim | 0.65 | **1.00** |
| Constraint violations in shortlists | 2 | **0** |
| LLM calls / tokens (all 5 briefs) | 116 / 68,510 | **32 / 19,817** |
| Est. cost USD (all 5 briefs) | 0.02082 | **0.00364** |

The improved system trades about 6 points of recall for much higher precision and evidence accuracy at roughly a quarter of the calls. Wall-clock times in that run are dominated by free-tier rate-limit back-off, so they compare the two systems with each other, not with a paid tier.

## Setup (about 5 minutes, no credentials)

```bash
python3.12 -m venv .venv && source .venv/bin/activate  # any Python 3.10+ (macOS's python3 is 3.9: use python3.12, or `uv venv --python 3.12`)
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
| `make check-llm` | One tiny call to verify the live model and key (never prints the key) |
| `make live` | `check-llm`, then briefs + evaluation (3 runs) + console with the live model |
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
docs/        ENGINEERING_NOTE.md · demo.mp4
runs/        frozen live-model runs (outputs, traces, eval, console), one folder per run
ui/          template.html → index.html (demo UI, served at / by the API)
```

## AI-tool disclosure

Claude (Anthropic) helped plan the work, scaffold the code, write the data generator and draft the documentation. It also drafted the label verdicts by reading each profile against the rubric before the scorer existed; I reviewed a stratified sample of 30 pairs by hand and confirmed all 30. I can explain and change any part of this live.
