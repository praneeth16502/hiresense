# Baseline vs improved

Conditions: 3 runs per brief per system, 5 briefs, same labels and data; LLM = openai-compatible:openai/gpt-oss-120b; CPython 3.12.16 on x86_64 (12 CPU), in-process tools, no network.

| Metric | Baseline | Improved | Change |
|---|---|---|---|
| Recall of labelled-qualified people (found + assessed) | 0.97 | 0.91 | -7% |
| Shortlist precision (judged) | 0.80 | 0.95 | +18% |
| nDCG@5 (judged, unjudged = 0) | 0.83 | 0.96 | +15% |
| Evidence accuracy, all judged verdicts | 0.871 | 0.993 | +14% |
| Evidence accuracy, held-out labels only | 0.893 | 0.992 | +11% |
| Quoted evidence found verbatim in profile | 0.65 | 1.00 | +53% |
| Constraint violations in shortlists (sum) | 2 | 0 | -100% |
| LLM calls (all 5 briefs) | 116 | 32 | -73% |
| Tokens (all 5 briefs) | 68510 | 19817 | -71% |
| Est. cost USD (all 5 briefs, list price) | 0.02082 | 0.00364 | -83% |
| Wall latency per brief, median ms | 373972.7 | 147487.1 | -61% |
| Wall latency per brief, P95 ms | 697383.1 | 243735.5 | -65% |
| LLM time per brief, median ms | 373897.0 | 147365.0 | -61% |

## Per brief

| Brief | System | Recall | Precision | nDCG@5 | Evidence acc | Violations | Assessed | Steps | Strategy changes | LLM calls | Tokens | Shortlist |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1_clear | baseline | 1.00 | 1.00 | 0.72 | 0.76 | 0  | 30 | 6 | 0 | 31 | 36698 | P197 |
| B1_clear | improved | 1.00 | 1.00 | 1.00 | 1.00 | 0  | 15 | 4 | 0 | 2 | 1007 | P216, P185, P174, P001, P164 |
| B2_vague | baseline | 0.87 | 1.00 | 0.87 | 0.96 | 0  | 30 | 6 | 0 | 31 | 11527 | P012, P052, P088, P111, P116 |
| B2_vague | improved | 0.53 | 1.00 | 0.87 | 1.00 | 0  | 15 | 4 | 0 | 2 | 980 | P052, P088, P111, P163, P096 |
| B3_complex | baseline | 1.00 | 0.75 | 0.98 | 0.91 | 0  | 16 | 5 | 0 | 17 | 7596 | P075, P030, P183, P200 |
| B3_complex | improved | 1.00 | 0.75 | 0.94 | 0.96 | 0  | 16 | 11 | 5 | 10 | 6766 | P075, P183, P030, P200 |
| B4_hard | baseline | 1.00 | 0.67 | 1.00 | 0.85 | 1 ['P242'] | 5 | 3 | 0 | 6 | 2263 | P113, P226, P242 |
| B4_hard | improved | 1.00 | 1.00 | 1.00 | 1.00 | 0  | 11 | 9 | 5 | 11 | 6953 | P226, P113 |
| B5_transferable | baseline | 1.00 | 0.60 | 0.60 | 0.88 | 1 ['P056'] | 30 | 6 | 0 | 31 | 10425 | P056, P082, P208, P215, P244 |
| B5_transferable | improved | 1.00 | 1.00 | 1.00 | 1.00 | 0  | 34 | 10 | 1 | 7 | 4070 | P244, P215, P082, P187, P216 |
