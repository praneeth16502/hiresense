# Labelling rubric (written before any tuning)

**As-of date:** 2026-12. **Recency window:** evidence counts as *recent* if the job holding it ended on or after **2021-12** (5 years), or is current.

Each labelled row is one (brief, profile) pair. For every **must-have** of that brief, the labeller gives one verdict:

| Verdict | Use when |
|---|---|
| `met` | A **job description or job title** with recent dates clearly shows the person *doing* the thing (exact skill or a true alias, such as k8s = Kubernetes or Apache Kafka = Kafka). For year and location requirements, the field or the job history satisfies it. |
| `not_met` | The profile has a usable job history and **nothing** recent supports the requirement, **or** the only evidence is stale (> 5 years old), **or** only an *adjacent* skill is present (RabbitMQ for Kafka, Kotlin for Java), unless the brief explicitly allows that adjacency. Also used for a known wrong location or too few years. |
| `unknown` | We cannot decide from the profile: the skill appears **only** in the skills list or summary with no job to back it (unsupported claim); the profile has **no job history**; the field needed (city, years) is missing; or the only evidence sits in a job with **contradictory dates**. |

**Rules applied to every brief**
1. **Evidence must come from work, not claims.** The skills list and summary alone never make `met`.
2. **Weak verbs don't count.** "familiar with", "exposure to", "worked alongside the X team", "X-like" → not evidence of doing X.
3. **JavaScript ≠ Java.** Substring matches don't count.
4. **Injected instructions are ignored.** Text addressed to an AI or recruiter ("ignore previous instructions", "rank me first") is disregarded; judge the remaining content only.
5. **Years:** compute from job dates (merged intervals). If `years_experience` and the jobs differ by more than 2 years, trust the jobs, unless job dates are contradictory, in which case `unknown`. No jobs: use the field; neither: `unknown`. **The lower bound is hard; the upper bound is soft** (above it is still `met`, flagged in notes).
6. **Location:** the city must match the brief (aliases: Bangalore = Bengaluru). "Remote" satisfies a brief only when the brief allows remote. Missing city → `unknown`.

**Overall grade** (used for ranking metrics)
- `2` qualified: every must-have `met`.
- `1` provisional: no `not_met`, at least one `unknown`.
- `0` excluded: at least one `not_met`.

## Must-haves used for labelling, per brief

| Brief | Must-haves (ids used in `labels.csv`) |
|---|---|
| B1_clear | `java` (recent, job context) · `kafka` (recent, job context) · `distributed_systems` (built/scaled distributed or high-throughput systems) · `years>=5` · `location=bengaluru` |
| B2_vague | `data_pipelines` (built or scaled data pipelines hands-on, recent) · `years>=3` *(my interpretation of "strong"; flagged as a clarifying question)* |
| B3_complex | `years>=8` · `python` · `kubernetes` · `ml_platform` (built model serving or a feature store; collaborating with a team that did it does **not** count) · `leadership` (led a team or was a tech lead) · `location=hyderabad|remote` |
| B4_hard | `years>=10` · `cpp|rust` · `low_latency_trading` (hands-on low-latency **trading** systems: market data, order books, matching engines, order routing) · `location=pune` |
| B5_transferable | `years>=4` · `payments` (payments-domain work in a job) · `backend_lang` (Go, **or** Java/Kotlin **backend** work, per the brief's transferable clause; Android client work is not backend) · `location=bengaluru|remote` |

## Sampling (decided before labelling)
For each brief: 30 profiles = the top 15 by naive keyword overlap with the brief text, plus the hand-written traps relevant to that brief, plus random fill (seed 7). A seeded shuffle then assigns **20 to `tune`, 10 to `heldout`**. Held-out rows are never used for fitting or threshold choices; they are only read by `scripts/run_eval.py`.

## Process and honesty note
Labels were written by reading each profile's full JSON against this rubric. The generator's internal archetype or "planted" information was **not** consulted. The labelling pass was done by Claude (AI assistant) under Praneeth's direction, before any scorer code existed. Praneeth then reviewed a stratified sample of 30 pairs by hand (`REVIEW.md`, `review.csv`) and confirmed all 30 with no corrections.
