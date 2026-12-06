.PHONY: install test data labels train eval demo ui api mcp-demo all check-llm live review
install:
	pip install -r requirements.txt
test:            ## the one command: 50 functional + quality tests
	python -m pytest -q tests
data:            ## regenerate data/profiles.json (seeded)
	python scripts/generate_data.py
labels:          ## rebuild labels/labels.csv from the hand labels
	python scripts/build_labels.py
train:           ## fit the evidence scorer on the tune split, report held-out
	python scripts/train_scorer.py
eval:            ## baseline vs improved -> reports/eval.md
	python scripts/run_eval.py --runs 5
demo:            ## all five briefs through HTTP + MCP -> outputs/, traces/
	python scripts/run_all_briefs.py
ui:              ## bundle recorded runs + eval into ui/index.html
	python scripts/build_ui.py
mcp-demo:        ## independent MCP client
	python scripts/mcp_client_demo.py
api:             ## HTTP API + UI on http://127.0.0.1:8000/ (add --mcp to route tools through MCP)
	python -m hiresense.api --port 8000
check-llm:       ## verify the live model + key with one tiny call (never prints the key)
	python scripts/check_llm.py
live: check-llm  ## regenerate outputs, traces, eval and UI with the live model
	python scripts/run_all_briefs.py && python scripts/run_eval.py --runs 3 && python scripts/build_ui.py
review:          ## label review summary (after filling labels/review.csv)
	python scripts/make_review_sheet.py --summary
all: test train eval demo ui
