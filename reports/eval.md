# Baseline vs improved

Conditions: 5 runs per brief per system, 5 briefs, same labels and data; LLM = mock; CPython 3.13.18 on x86_64 (2 CPU), in-process tools, no network.

| Metric | Baseline | Improved | Change |
|---|---|---|---|
| Recall of labelled-qualified people (found + assessed) | 0.97 | 0.91 | -7% |
| Shortlist precision (judged) | 0.80 | 0.95 | +18% |
| nDCG@5 (judged, unjudged = 0) | 0.89 | 0.96 | +8% |
| Evidence accuracy, all judged verdicts | 0.887 | 0.993 | +12% |
| Evidence accuracy, held-out labels only | 0.907 | 0.992 | +9% |
| Quoted evidence found verbatim in profile | n/a | 1.00 |  |
| Constraint violations in shortlists (sum) | 2 | 0 | -100% |
| LLM calls (all 5 briefs) | 116 | 32 | -72% |
| Tokens (all 5 briefs) | 52289 | 22311 | -57% |
| Est. cost USD (all 5 briefs, list price) | 0.01103 | 0.00435 | -61% |
| Wall latency per brief, median ms | 30.3 | 29.1 | -4% |
| Wall latency per brief, P95 ms | 47.3 | 47.7 | +1% |
| LLM time per brief, median ms | 1.4 | 0.3 | -79% |

## Per brief

| Brief | System | Recall | Precision | nDCG@5 | Evidence acc | Violations | Assessed | Steps | Strategy changes | LLM calls | Tokens | Shortlist |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1_clear | baseline | 1.00 | 1.00 | 1.00 | 0.84 | 0  | 30 | 6 | 0 | 31 | 14825 | P174, P185, P216, P001, P164 |
| B1_clear | improved | 1.00 | 1.00 | 1.00 | 1.00 | 0  | 15 | 4 | 0 | 2 | 1399 | P216, P185, P174, P001, P164 |
| B2_vague | baseline | 0.87 | 1.00 | 0.87 | 0.96 | 0  | 30 | 6 | 0 | 31 | 12772 | P012, P052, P088, P111, P116 |
| B2_vague | improved | 0.53 | 1.00 | 0.87 | 1.00 | 0  | 15 | 4 | 0 | 2 | 1385 | P052, P088, P111, P163, P096 |
| B3_complex | baseline | 1.00 | 0.75 | 0.98 | 0.91 | 0  | 16 | 5 | 0 | 17 | 9091 | P075, P030, P183, P200 |
| B3_complex | improved | 1.00 | 0.75 | 0.94 | 0.96 | 0  | 16 | 11 | 5 | 10 | 8015 | P075, P183, P030, P200 |
| B4_hard | baseline | 1.00 | 0.67 | 1.00 | 0.85 | 1 ['P242'] | 5 | 3 | 0 | 6 | 2572 | P113, P226, P242 |
| B4_hard | improved | 1.00 | 1.00 | 1.00 | 1.00 | 0  | 11 | 9 | 5 | 11 | 7112 | P226, P113 |
| B5_transferable | baseline | 1.00 | 0.60 | 0.60 | 0.88 | 1 ['P056'] | 30 | 6 | 0 | 31 | 13029 | P056, P082, P208, P215, P244 |
| B5_transferable | improved | 1.00 | 1.00 | 1.00 | 1.00 | 0  | 34 | 10 | 1 | 7 | 4400 | P244, P215, P082, P187, P216 |
