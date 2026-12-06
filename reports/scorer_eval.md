# Evidence scorer evaluation

Trained on 240 tune verdicts (skill requirements). Class counts: {'met': 92, 'not_met': 131, 'unknown': 17}.

Regularisation chosen by 5-fold grouped CV on the tune split: C=0.3 (CV macro-F1 by C: {0.3: 0.939, 1.0: 0.931, 3.0: 0.928, 10.0: 0.929, 30.0: 0.926}).

Skill must-haves only (years/location are deterministic rules and are 100% consistent with the rubric).

| Split | Method | Verdicts | Accuracy | Macro-F1 |
|---|---|---|---|---|
| tune | keyword baseline | 240 | 0.854 | 0.710 |
| tune | rubric heuristic (hand rules) | 240 | 0.975 | 0.973 |
| tune | learned scorer (LR) | 240 | 0.971 | 0.970 |
| heldout | keyword baseline | 120 | 0.892 | 0.799 |
| heldout | rubric heuristic (hand rules) | 120 | 0.975 | 0.951 |
| heldout | learned scorer (LR) | 120 | 0.975 | 0.951 |

Held-out confusion matrix, learned scorer (rows = label, cols = prediction):

| label \ pred | met | not_met | unknown |
|---|---|---|---|
| met | 58 | 0 | 0 |
| not_met | 1 | 51 | 0 |
| unknown | 2 | 0 | 8 |

Feature weights (class 'met'):

- years_since_last: -1.11
- exact_recent_job: +0.88
- title_only: -0.85
- depth_strong: +0.61
- months_recent: +0.56
- n_jobs_recent: +0.53
- exact_any_job: +0.49
- bias: -0.46
- client_ctx: -0.28
- depth_weak: -0.27
- exact_only_invalid_dates: -0.25
- claim_only: -0.25
- no_jobs: -0.20
- semantic_sim: +0.17
- adjacent_only_recent: +0.14
- maintenance_only: -0.06
