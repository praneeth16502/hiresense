# HireSense run - all briefs

Model: mock. Tools: MCP stdio. As-of date for recency: 2026-12.


## B1_clear

> Senior backend engineer in Bengaluru, 5-8 years, strong Java and Kafka, preferably product engineering experience, with experience building scalable distributed systems.

**Clarifying questions:** Is 8 years a hard upper limit, or can strong people with more experience be considered? / Should candidates outside Bengaluru who are willing to relocate be considered?
**Scripted answers:** {'q_years_cap': "No, it's soft - strong people with more experience are fine.", 'q_relocation': 'No, Bengaluru only.'}
**Stopped because:** 6 qualified people with confident evidence; more searching would only cost more

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P216 Senior Backend Engineer | 5+ years (soft cap 8): met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | low | Meets 5/5 must-haves. Strongest evidence: "Designed and owned the Java order pipeline on Kafka processing 40k events per second; sharded the inventory service across 3 regions." (jobs[0].description). Preferences met: company:product, pref:payments|trading. |
| 2 | P185 SDE III | 5+ years (soft cap 8): met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | low | Meets 5/5 must-haves. Strongest evidence: "Architected horizontally scalable catalog services in Java 17 with Apache Kafka streams; led migration to k8s." (jobs[0].description). Preferences met: company:product. |
| 3 | P174 Member of Technical Staff | 5+ years (soft cap 8): met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | low | Meets 5/5 must-haves. Strongest evidence: "Owned the Java ingestion tier; built Kafka-based replication across regions handling 2 billion events per day." (jobs[0].description). Preferences met: company:product. |
| 4 | P001 Lead Engineer | 5+ years (soft cap 8): met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | medium | Meets 5/5 must-haves. Strongest evidence: "Migrated a monolith to Kafka microservices backed by Java." (jobs[0].description). Preferences met: company:product. |
| 5 | P197 Lead Engineer | 5+ years (soft cap 8): met; location: bengaluru: met; java: met; kafka: met; distributed_systems: met | medium | Meets 5/5 must-haves. Strongest evidence: "Migrated a monolith to Spring Boot microservices backed by Kafka." (jobs[0].description). Preferences met: company:product. |

**Provisional (a must-have is unknown):** P054 - Meets 2/5 must-haves. Strongest evidence: "Java microservices for the analytics API." (jobs[1].description). Needs checking: 5+ years (soft cap 8), kafka, distributed_systems. Preferences met: company:product.; P071 - Meets 0/5 must-haves. Needs checking: 5+ years (soft cap 8), location: bengaluru, java, kafka, distributed_systems.; P126 - Meets 2/5 must-haves. Needs checking: java, kafka, distributed_systems.

**Near misses (fail exactly one must-have):** P155 fails distributed_systems; P100 fails distributed_systems

**Feedback:** [{'type': 'reject_candidate', 'candidate_id': 'P164', 'reason': 'too junior for this team'}, {'type': 'prefer', 'term': 'fintech'}] -> removed ['P164'], added ['P197'] (session preferences only; no model weights changed).

_Usage: 4 agent steps, LLM calls 1, tokens 675, est. cost $0.000118._

## B2_vague

> We need a strong data person who can help us scale our pipelines. Startup experience is a plus.

**Clarifying questions:** What does 'strong' mean here: minimum years of experience, or specific tools (e.g. Spark, Airflow, Kafka)? / Which tools or stack should count (e.g. Spark, Airflow, Kafka, dbt), and is cloud experience needed? / Is there a location or remote constraint?
**Scripted answers:** {'q_seniority': 'At least 4 years; Spark or Airflow experience preferred.', 'q_stack': 'Spark, Airflow or Kafka are all fine.', 'q_location': 'Anywhere in India is fine.'}
**Gate:** run refused while a must-have change was pending (HTTP 409).
**Approved must-have change:** Minimum experience 4 years
**Stopped because:** 15 qualified people with confident evidence; more searching would only cost more

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P163 Analytics Engineer | data_pipelines: met; 4+ years: met | low | Meets 2/2 must-haves. Strongest evidence: "Scaled ingestion pipelines on Python; reduced pipeline failures by 56%." (jobs[0].description). Preferences met: pref:spark, pref:airflow, pref:kafka. |
| 2 | P052 Big Data Engineer | data_pipelines: met; 4+ years: met | low | Meets 2/2 must-haves. Strongest evidence: "Built batch and streaming data pipelines with Python and SQL processing 22 TB per day." (jobs[0].description). Preferences met: company:startup, pref:spark. |
| 3 | P111 Lead Data Engineer | data_pipelines: met; 4+ years: met | low | Meets 2/2 must-haves. Strongest evidence: "Built batch and streaming data pipelines with Kafka and SQL processing 29 TB per day." (jobs[0].description). Preferences met: company:startup, pref:kafka. |
| 4 | P138 Big Data Engineer | data_pipelines: met; 4+ years: met | low | Meets 2/2 must-haves. Strongest evidence: "Scaled ingestion pipelines on Spark; reduced pipeline failures by 36%." (jobs[0].description). Preferences met: pref:spark. |
| 5 | P061 Big Data Engineer | data_pipelines: met; 4+ years: met | low | Meets 2/2 must-haves. Strongest evidence: "Scaled ingestion pipelines on Python; reduced pipeline failures by 22%." (jobs[0].description). Preferences met: pref:airflow. |

**Feedback:** [{'type': 'prefer', 'term': 'Kafka'}] -> removed [], added [] (session preferences only; no model weights changed).

_Usage: 4 agent steps, LLM calls 1, tokens 636, est. cost $0.000112._

## B3_complex

> Staff ML platform engineer, Hyderabad or remote within India. Must have 8+ years, production Python, Kubernetes, and hands-on experience building model serving or a feature store. Must have led a team or been a tech lead. Nice to have: Kafka or other streaming, GCP. We are not looking for pure research profiles.

**Strategy changes:** literal/none -> synonyms/target:leadership (9 of 10 rejected people fail 'leadership'; search only people who have it); synonyms/target:leadership -> synonyms/none (the last search returned nothing; broaden with synonyms); synonyms/none -> adjacent/none (the last search returned nothing; broaden with adjacent); adjacent/none -> synonyms/rarest_first (4 qualified; rank only people with the rarest must-have); synonyms/rarest_first -> adjacent/rarest_first (only 4 qualified; adjacent skills can surface transferable people and near misses)
**Stopped because:** every useful strategy tried; 4 qualified, 2 provisional

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P075 Staff ML Platform Engineer | 8+ years: met; location: hyderabad or remote: met; ml_platform: met; python: met; kubernetes: met; leadership: met | low | Meets 6/6 must-haves. Strongest evidence: "Tech lead for 5 engineers; built the feature store and real-time model serving on Kubernetes (GKE) with Python; streaming features from Kafka." (jobs[0].description). Preferences met: skill:kafka, skill:gcp, pref:gcp. |
| 2 | P183 Staff ML Engineer | 8+ years: met; location: hyderabad or remote: met; ml_platform: met; python: met; kubernetes: met; leadership: met | low | Meets 6/6 must-haves. Strongest evidence: "Led a team of 3 engineers building MLflow on PyTorch." (jobs[3].description). Preferences met: skill:gcp, pref:gcp. |
| 3 | P030 Staff ML Engineer | 8+ years: met; location: hyderabad or remote: met; ml_platform: met; python: met; kubernetes: met; leadership: met | low | Meets 6/6 must-haves. Strongest evidence: "Designed real-time Kubernetes on Python serving 15k predictions per second." (jobs[1].description). Preferences met: skill:kafka. |
| 4 | P200 MLOps Engineer | 8+ years: met; location: hyderabad or remote: met; ml_platform: met; python: met; kubernetes: met; leadership: met | low | Meets 6/6 must-haves. Strongest evidence: "Designed real-time Python on PyTorch serving 18k predictions per second." (jobs[0].description). |

**Provisional (a must-have is unknown):** P232 - Meets 5/6 must-haves. Strongest evidence: "Led a team of 6 building model serving on Kubernetes with Kubeflow and a Python SDK; designed the model registry." (jobs[0].description). Needs checking: location: hyderabad or remote.; P144 - Meets 0/6 must-haves. Needs checking: 8+ years, location: hyderabad or remote, ml_platform, python, kubernetes, leadership.

**Near misses (fail exactly one must-have):** P180 fails leadership

**Feedback:** [{'type': 'prefer', 'term': 'GCP'}] -> removed [], added [] (session preferences only; no model weights changed).

_Usage: 11 agent steps, LLM calls 9, tokens 7366, est. cost $0.001264._

## B4_hard

> Principal engineer for a low-latency trading platform, on-site in Pune. Must have 10+ years, C++ or Rust, and hands-on low-latency trading systems experience (market data, order books, matching engines). Kernel bypass or FPGA exposure is a bonus.

**Clarifying questions:** Should candidates outside Pune who are willing to relocate be considered?
**Scripted answers:** {'q_relocation': 'No - on-site in Pune is non-negotiable for now.'}
**Strategy changes:** literal/none -> synonyms/none (2 qualified so far; expand with ontology synonyms (k8s, golang, Apache Kafka...)); synonyms/none -> adjacent/none (the last search returned nothing; broaden with adjacent); adjacent/none -> synonyms/target:low_latency (8 of 8 rejected people fail 'low_latency'; search only people who have it); synonyms/target:low_latency -> synonyms/rarest_first (2 qualified; rank only people with the rarest must-have); synonyms/rarest_first -> adjacent/rarest_first (only 2 qualified; adjacent skills can surface transferable people and near misses); adjacent/rarest_first -> literal/none (first pass: search exactly what the brief says); literal/none -> synonyms/target:low_latency (11 of 11 rejected people fail 'low_latency'; search only people who have it); synonyms/target:low_latency -> synonyms/none (the last search returned nothing; broaden with synonyms); synonyms/none -> adjacent/none (the last search returned nothing; broaden with adjacent)
**Stopped because:** 83% of the budget used; stopping with what is verified

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P226 Principal Engineer | 8+ years: met; location: pune: met; low_latency: met; trading: met; cpp or rust: met | low | Meets 5/5 must-haves. Strongest evidence: "Architected the C++20 matching engine and order book with sub-5 microsecond latency; introduced kernel bypass (DPDK)." (jobs[0].description). |
| 2 | P113 Lead Engineer | 8+ years: met; location: pune: met; low_latency: met; trading: met; cpp or rust: met | low | Meets 5/5 must-haves. Strongest evidence: "Leads the Rust order management and exchange connectivity layer; market data normalisation at microsecond latency." (jobs[0].description). |

**Provisional (a must-have is unknown):** P144 - Meets 0/5 must-haves. Needs checking: 8+ years, location: pune, low_latency, trading, cpp or rust.

**Scenario comparison:** strict 2 qualified vs relaxed 3; relaxed-only: [{'id': 'P205', 'trade_off': 'in mumbai, needs relocation'}]. Strict finds 2 fully qualified people with no compromises; relaxed finds 3. Relaxed widens the pool at the cost of relocation risk and/or less seniority; each extra person is listed with what was traded. Cost: strict 10 LLM calls vs relaxed 10. Adopting the relaxed must-haves is a must-have change and requires recruiter approval.

_Usage: 16 agent steps, LLM calls 14, tokens 9927, est. cost $0.001767._

## B5_transferable

> Backend engineer for our payments platform, written in Go. 4+ years. Payments domain experience is required. Go is preferred, but strong Java or Kotlin backend engineers who can switch to Go are welcome. Bengaluru or remote.

**Clarifying questions:** Should engineers with java/kotlin but no go rank below those who already have it, or equally?
**Scripted answers:** {'q_transfer': 'Rank them equally if the payments experience is strong.'}
**Strategy changes:** literal/none -> synonyms/target:payments (23 of 24 rejected people fail 'payments'; search only people who have it)
**Stopped because:** 5 qualified people with confident evidence; more searching would only cost more

| # | Candidate | Must-haves | Uncertainty | Rationale |
|---|---|---|---|---|
| 1 | P215 Backend Engineer | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin backend (transferable): met | medium | Meets 4/4 must-haves. Strongest evidence: "Built settlement and reconciliation services in Go for card acquiring." (jobs[0].description). Preferences met: skill:go, pref:go. |
| 2 | P082  | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin backend (transferable): met | low | Meets 4/4 must-haves. Strongest evidence: "Built Go services for the payments platform using Redis." (jobs[0].description). Preferences met: skill:go, pref:go. |
| 3 | P187 Senior Software Engineer | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin backend (transferable): met | low | Meets 4/4 must-haves. Strongest evidence: "Designed the double-entry ledger and card processing services in Java; led PCI compliance work." (jobs[0].description). |
| 4 | P216 Senior Backend Engineer | 4+ years: met; location: bengaluru or remote: met; payments: met; go or java or kotlin backend (transferable): met | medium | Meets 4/4 must-haves. Strongest evidence: "Built Java Spring Boot payment services and Kafka consumers for settlement." (jobs[1].description). |

**Provisional (a must-have is unknown):** P208 - Meets 3/4 must-haves. Strongest evidence: "Built Go matchmaking services and leaderboards with Redis." (jobs[0].description). Needs checking: payments. Preferences met: skill:go, pref:go.; P071 - Meets 0/4 must-haves. Needs checking: 4+ years, location: bengaluru or remote, payments, go or java or kotlin backend (transferable).

**Near misses (fail exactly one must-have):** P011 fails payments; P105 fails payments; P189 fails payments; P056 fails payments; P241 fails payments

**Feedback:** [{'type': 'prefer', 'term': 'Go'}, {'type': 'reject_candidate', 'candidate_id': 'P244', 'reason': 'already interviewed last quarter'}] -> removed ['P244'], added [] (session preferences only; no model weights changed).

_Usage: 10 agent steps, LLM calls 6, tokens 3758, est. cost $0.000667._

## Failure recovery (injected faults)

Malformed LLM output x3, a search disconnect and periodic read timeouts, step cap 6. Events: {'llm_malformed': 5, 'llm_fallback': 2, 'tool_error': 8, 'llm_ok': 2, 'stop': 1}. Final status AWAITING_APPROVAL, stop reason: 6 qualified people with confident evidence; more searching would only cost more, shortlist ['P216', 'P185', 'P174', 'P001', 'P197']. Every failed tool call was retried once; malformed JSON got one repair prompt, then the deterministic policy took over. Trace: traces/failure_recovery.jsonl
