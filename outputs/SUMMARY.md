# HireSense run - all briefs

Model: openai-compatible:openai/gpt-oss-120b. Tools: MCP stdio. As-of date for recency: 2026-12.


## B1_clear

> Senior backend engineer in Bengaluru, 5-8 years, strong Java and Kafka, preferably product engineering experience, with experience building scalable distributed systems.

**Clarifying questions:** Is 8 years a hard upper limit, or can candidates with more experience be considered?
**Scripted answers:** {'q_years_cap': "No, it's soft - strong people with more experience are fine."}
**Stopped because:** 6 qualified people with confident evidence; more searching would only cost more

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P216 Senior Backend Engineer | 5+ years: met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | low | Meets 5/5 must-haves. Strongest evidence: "Designed and owned the Java order pipeline on Kafka processing 40k events per second; sharded the inventory service across 3 regions." (jobs[0].description). Preferences met: company:product, pref:payments|trading. |
| 2 | P185 SDE III | 5+ years: met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | low | Meets 5/5 must-haves. Strongest evidence: "Architected horizontally scalable catalog services in Java 17 with Apache Kafka streams; led migration to k8s." (jobs[0].description). Preferences met: company:product. |
| 3 | P174 Member of Technical Staff | 5+ years: met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | low | Meets 5/5 must-haves. Strongest evidence: "Owned the Java ingestion tier; built Kafka-based replication across regions handling 2 billion events per day." (jobs[0].description). Preferences met: company:product. |
| 4 | P001 Lead Engineer | 5+ years: met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | medium | Meets 5/5 must-haves. Strongest evidence: "Migrated a monolith to Kafka microservices backed by Java." (jobs[0].description). Preferences met: company:product. |
| 5 | P197 Lead Engineer | 5+ years: met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | medium | Meets 5/5 must-haves. Strongest evidence: "Migrated a monolith to Spring Boot microservices backed by Kafka." (jobs[0].description). Preferences met: company:product. |

**Provisional (a must-have is unknown):** P054 - Meets 2/5 must-haves. Strongest evidence: "Java microservices for the analytics API." (jobs[1].description). Needs checking: 5+ years, kafka, distributed_systems. Preferences met: company:product.; P071 - Meets 0/5 must-haves. Needs checking: 5+ years, location: bengaluru, java, kafka, distributed_systems.; P126 - Meets 2/5 must-haves. Needs checking: java, kafka, distributed_systems.

**Near misses (fail exactly one must-have):** P155 fails distributed_systems; P100 fails distributed_systems

**Feedback:** [{'type': 'reject_candidate', 'candidate_id': 'P164', 'reason': 'too junior for this team'}, {'type': 'prefer', 'term': 'fintech'}] -> removed ['P164'], added ['P197'] (session preferences only; no model weights changed).

_Usage: 4 agent steps, LLM calls 1, tokens 761, est. cost $0.000159._

## B2_vague

> We need a strong data person who can help us scale our pipelines. Startup experience is a plus.

**Clarifying questions:** What level of seniority does 'strong' imply (e.g., years of experience, proven impact)? / Which pipeline technologies are preferred (e.g., Airflow, dbt, Spark, Kafka)? / Is there a location requirement or is remote work acceptable?
**Scripted answers:** {'q_seniority': 'At least 4 years; Spark or Airflow experience preferred.', 'q_stack': 'Spark, Airflow or Kafka are all fine.', 'q_location': 'Anywhere in India is fine.'}
**Gate:** run refused while a must-have change was pending (HTTP 409).
**Approved must-have change:** Minimum experience 4 years
**Stopped because:** 15 qualified people with confident evidence; more searching would only cost more

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P163 Analytics Engineer | data_pipelines: met | low | Meets 1/1 must-haves. Strongest evidence: "Scaled ingestion pipelines on Python; reduced pipeline failures by 56%." (jobs[0].description). Preferences met: pref:spark, pref:airflow, pref:kafka. |
| 2 | P052 Big Data Engineer | data_pipelines: met | low | Meets 1/1 must-haves. Strongest evidence: "Built batch and streaming data pipelines with Python and SQL processing 22 TB per day." (jobs[0].description). Preferences met: company:startup, pref:spark. |
| 3 | P111 Lead Data Engineer | data_pipelines: met | low | Meets 1/1 must-haves. Strongest evidence: "Built batch and streaming data pipelines with Kafka and SQL processing 29 TB per day." (jobs[0].description). Preferences met: company:startup, pref:kafka. |
| 4 | P138 Big Data Engineer | data_pipelines: met | low | Meets 1/1 must-haves. Strongest evidence: "Scaled ingestion pipelines on Spark; reduced pipeline failures by 36%." (jobs[0].description). Preferences met: pref:spark. |
| 5 | P061 Big Data Engineer | data_pipelines: met | low | Meets 1/1 must-haves. Strongest evidence: "Scaled ingestion pipelines on Python; reduced pipeline failures by 22%." (jobs[0].description). Preferences met: pref:airflow. |

**Feedback:** [{'type': 'prefer', 'term': 'Kafka'}] -> removed [], added [] (session preferences only; no model weights changed).

_Usage: 4 agent steps, LLM calls 1, tokens 759, est. cost $0.000175._

## B3_complex

> Staff ML platform engineer, Hyderabad or remote within India. Must have 8+ years, production Python, Kubernetes, and hands-on experience building model serving or a feature store. Must have led a team or been a tech lead. Nice to have: Kafka or other streaming, GCP. We are not looking for pure research profiles.

**Clarifying questions:** Should "remote" be limited to specific Indian cities or truly any location within India? / Is experience with either model serving OR a feature store sufficient, or is both preferred? / What level of leadership experience is required (e.g., size of team, years as tech lead)? / Are there any mandatory cloud platforms besides GCP, or is GCP purely a nice‑to‑have?
**Scripted answers:** {1: 'No preference.', 2: 'No preference.', 3: 'No preference.', 4: 'No preference.'}
**Strategy changes:** literal/none -> literal/target:ml_platform (bottleneck); literal/target:ml_platform -> adjacent/rarest_first (bottleneck); adjacent/rarest_first -> adjacent/target:ml_platform (bottleneck)
**Stopped because:** 5 qualified people with confident evidence; more searching would only cost more

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P075 Staff ML Platform Engineer | 8+ years: met; python: met; kubernetes: met; ml_platform: met; leadership: met | low | Meets 5/5 must-haves. Strongest evidence: "Tech lead for 5 engineers; built the feature store and real-time model serving on Kubernetes (GKE) with Python; streaming features from Kafka." (jobs[0].description). Preferences met: skill:kafka, skill:gcp, location, pref:gcp. |
| 2 | P183 Staff ML Engineer | 8+ years: met; python: met; kubernetes: met; ml_platform: met; leadership: met | low | Meets 5/5 must-haves. Strongest evidence: "Led a team of 11 engineers building GCP on Python." (jobs[0].description). Preferences met: skill:gcp, location, pref:gcp. |
| 3 | P030 Staff ML Engineer | 8+ years: met; python: met; kubernetes: met; ml_platform: met; leadership: met | low | Meets 5/5 must-haves. Strongest evidence: "Designed real-time Kubernetes on Python serving 15k predictions per second." (jobs[1].description). Preferences met: skill:kafka, location. |
| 4 | P200 MLOps Engineer | 8+ years: met; python: met; kubernetes: met; ml_platform: met; leadership: met | low | Meets 5/5 must-haves. Strongest evidence: "Designed real-time Python on PyTorch serving 18k predictions per second." (jobs[0].description). Preferences met: location. |
| 5 | P180 Staff ML Engineer | 8+ years: met; python: met; kubernetes: met; ml_platform: met; leadership: met | medium | Meets 5/5 must-haves. Strongest evidence: "Built the Python platform on AWS used by 44 data scientists." (jobs[0].description). Preferences met: skill:gcp, pref:gcp. |

**Feedback:** [{'type': 'prefer', 'term': 'GCP'}] -> removed ['P232'], added ['P200'] (session preferences only; no model weights changed).

_Usage: 10 agent steps, LLM calls 11, tokens 12512, est. cost $0.003554._

## B4_hard

> Principal engineer for a low-latency trading platform, on-site in Pune. Must have 10+ years, C++ or Rust, and hands-on low-latency trading systems experience (market data, order books, matching engines). Kernel bypass or FPGA exposure is a bonus.

**Clarifying questions:** Should candidates outside Pune who are willing to relocate be considered?
**Scripted answers:** {'q_relocation': 'No - on-site in Pune is non-negotiable for now.'}
**Strategy changes:** literal/none -> synonyms/none (2 qualified so far; expand with ontology synonyms (k8s, golang, Apache Kafka...)); synonyms/none -> adjacent/none (the last search returned nothing; broaden with adjacent); adjacent/none -> synonyms/target:trading (7 of 7 rejected people fail 'trading'; search only people who have it); synonyms/target:trading -> literal/target:trading (bottleneck); literal/target:trading -> adjacent/none (bottleneck); adjacent/none -> adjacent/target:trading (bottleneck); adjacent/target:trading -> adjacent/rarest_first (bottleneck); adjacent/rarest_first -> synonyms/rarest_first (2 qualified; rank only people with the rarest must-have); synonyms/rarest_first -> literal/target:trading (bottleneck)
**Stopped because:** 83% of the budget used; stopping with what is verified

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P226 Principal Engineer | 8+ years: met; location: pune: met; cpp or rust: met; trading: met; low_latency: met | low | Meets 5/5 must-haves. Strongest evidence: "Architected the C++20 matching engine and order book with sub-5 microsecond latency; introduced kernel bypass (DPDK)." (jobs[0].description). |
| 2 | P113 Lead Engineer | 8+ years: met; location: pune: met; cpp or rust: met; trading: met; low_latency: met | low | Meets 5/5 must-haves. Strongest evidence: "Leads the Rust order management and exchange connectivity layer; market data normalisation at microsecond latency." (jobs[0].description). |

**Provisional (a must-have is unknown):** P144 - Meets 0/5 must-haves. Needs checking: 8+ years, location: pune, cpp or rust, trading, low_latency.; P242 - Meets 3/5 must-haves. Strongest evidence: "Built low-latency C++ order routing for algorithmic trading." (jobs[1].description). Needs checking: cpp or rust, low_latency.

**Scenario comparison:** strict 2 qualified vs relaxed 3; relaxed-only: [{'id': 'P205', 'trade_off': 'in mumbai, needs relocation'}]. Strict finds 2 fully qualified people with no compromises; relaxed finds 3. Relaxed widens the pool at the cost of relocation risk and/or less seniority; each extra person is listed with what was traded. Cost: strict 20 LLM calls vs relaxed 19. Adopting the relaxed must-haves is a must-have change and requires recruiter approval.

_Usage: 16 agent steps, LLM calls 23, tokens 26312, est. cost $0.008227._

## B5_transferable

> Backend engineer for our payments platform, written in Go. 4+ years. Payments domain experience is required. Go is preferred, but strong Java or Kotlin backend engineers who can switch to Go are welcome. Bengaluru or remote.

**Clarifying questions:** Is fully remote work allowed for any location, or only for candidates based in India?
**Scripted answers:** {'q_remote': 'No preference.'}
**Stopped because:** 5 qualified people with confident evidence; more searching would only cost more

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P215 Backend Engineer | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin: met | medium | Meets 4/4 must-haves. Strongest evidence: "Built settlement and reconciliation services in Go for card acquiring." (jobs[0].description). Preferences met: skill:go, pref:go. |
| 2 | P082  | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin: met | low | Meets 4/4 must-haves. Strongest evidence: "Built Go services for the payments platform using Redis." (jobs[0].description). Preferences met: skill:go, pref:go. |
| 3 | P056 SDE II | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin: met | medium | Meets 4/4 must-haves. Strongest evidence: "Owned microservices APIs and PostgreSQL infrastructure for core payments flows." (jobs[1].description). Preferences met: skill:go, pref:go. |
| 4 | P187 Senior Software Engineer | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin: met | low | Meets 4/4 must-haves. Strongest evidence: "Designed the double-entry ledger and card processing services in Java; led PCI compliance work." (jobs[0].description). |
| 5 | P203 Senior Android Engineer | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin: met | low | Meets 4/4 must-haves. Strongest evidence: "Built the Android payments app in Kotlin; integrated UPI intent flows on the client." (jobs[0].description). |

**Provisional (a must-have is unknown):** P208 - Meets 3/4 must-haves. Strongest evidence: "Built Go matchmaking services and leaderboards with Redis." (jobs[0].description). Needs checking: payments. Preferences met: skill:go, pref:go.

**Near misses (fail exactly one must-have):** P186 fails payments; P031 fails payments; P223 fails payments; P162 fails payments; P221 fails payments

**Feedback:** [{'type': 'prefer', 'term': 'Go'}, {'type': 'reject_candidate', 'candidate_id': 'P244', 'reason': 'already interviewed last quarter'}] -> removed ['P244'], added ['P203'] (session preferences only; no model weights changed).

_Usage: 4 agent steps, LLM calls 4, tokens 3207, est. cost $0.000999._

## Failure recovery (injected faults)

Malformed LLM output x3, a search disconnect and periodic read timeouts, step cap 6. Events: {'llm_malformed': 5, 'llm_fallback': 2, 'tool_error': 8, 'llm_ok': 2, 'stop': 1}. Final status AWAITING_APPROVAL, stop reason: 6 qualified people with confident evidence; more searching would only cost more, shortlist ['P216', 'P185', 'P174', 'P001', 'P197']. Every failed tool call was retried once; malformed JSON got one repair prompt, then the deterministic policy took over. Trace: traces/failure_recovery.jsonl
