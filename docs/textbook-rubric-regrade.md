# Data Engineering Guide post-remediation regrade

**85.8/100 (B), up from 69/100 (D). Adopt with supplements.** The previous raw score was 70.2. The original cap-triggering examples now pass their targeted regressions, and no cap was triggered in this review.

The review covered all eleven numbered sections of the 83-page v1.0 release. The deep sample emphasized Section 1, Sections 5–6, Section 4 for implementation difficulty, and Section 9 as the final instructional chapter. Sections 8 and 10–11 informed architecture and reference utility. Selecting from Sections 2–8 with Python `random.Random('Data Engineering Guide remedied v1.0 rubric').choice(list(range(2, 9)))` drew Section 6. Section 7 was checked again for comparison with the original sample. Front matter and marketing copy were excluded. References are printed page numbers. Add three for PDF viewer numbering. The same grade bands apply, with A from 90, B from 80, C from 70, D from 60, and F below 60. [Remediation specification](textbook-rubric-remediation-spec.md)

## Scores

Points equal the score divided by five, multiplied by the dimension weight.

| Dimension | Weight | Prior / 5 | Revised / 5 | Points | Evidence |
|---|---:|---:|---:|---:|---|
| Correctness | 18 | 2.5 | 4.5 | 16.2 | Delivery, storage, window, and replay examples reproduce their claims (pp. 17–18, 25–29, 40–41, 75–76). |
| Mental models | 14 | 4.0 | 4.5 | 12.6 | The grain exercise builds into replay and the final project. The worked time and reconciliation decisions carry into independent practice (pp. 9, 40–41, 56–58, 77). |
| Operational realism | 14 | 4.0 | 4.0 | 11.2 | Synthetic delivery faults, bounded retries, and a blocked run teach failure handling. The orchestration listing remains illustrative (pp. 18, 47, 50–51, 76). |
| Application | 12 | 3.5 | 4.5 | 10.8 | Readers reproduce a repair, prove rollback, and create an evidence bundle with a consumer response (pp. 75–77). |
| Prose | 10 | 4.0 | 4.0 | 8.0 | Plain-language explanations of grain, windows, and serving boundaries. Several listings still span pages (pp. 9, 39–40, 50–51, 70–71). |
| Visuals | 10 | 4.0 | 4.0 | 8.0 | Figures distinguish retry, input time, physical file selection, and publish decisions. Dense capability layout leaves less space for the exercise (Figs. 2, 5, 7, 13, 20, 22). |
| Retention | 8 | 3.0 | 4.0 | 6.4 | Opening prediction, later replay, and cumulative retrieval revisit the same inputs and decisions (pp. 9, 41, 74–77). |
| Exercises | 8 | 3.0 | 4.5 | 7.2 | Predict-first prompts and the worked key test reasoning across distinct failure branches (pp. 18, 29, 41, 51, 58, 64, 70–71). Most use the same domain. |
| Reference utility | 6 | 4.0 | 4.5 | 5.4 | Design checklists, annotated sources, and 21 resolved internal glossary links (pp. 51, 73, 79–80). |
| **Weighted and capped total** | **100** | | | **85.8** | **B** |

## Evidence ledger

| Claim | Location | Impact |
|---|---|---|
| A three-bar count is distinguished from a 48-trade count, with an independent fact check. | §1, p. 9 | Mental models and retention |
| The same envelope is retried. The simulated outcomes distinguish one raw attempt after a pre-append failure from two after a lost acknowledgement. Restart traces preserve one file and commit the offset after its manifest. | §2, pp. 11–18, Fig. 2 and delivery checkpoint | Correctness, realism, and exercises |
| Timestamp-only filters show no Hive file filter on the pinned fixture. The explicit directory key case scans one of three files and returns the same two event-time matches. | §3, pp. 25–29, Fig. 7 and query plan exercise | Prior pruning error resolved |
| The 10:00 bar remains provisional at 10:30 and 11:14:59.999999, becomes eligible at 11:15, and excludes 11:00 trades. The same-key correction changes measures while leaving counts alone. | §4, pp. 40–41, SQL and checkpoint | Prior finalization error resolved |
| The scheduled interval, first retry, exhausted budget, and deterministic quality gate are distinguishable. | §5, pp. 47, 50–51, Fig. 13 and retry checkpoint | Realism and application |
| The randomly selected exercise supplies 100,240 attempts, 100,000 observed facts, and a 99,940 trade-count candidate for the same declared scope. It asks learners to hold publication, distinguish rival causes, and compare revisions even when counts agree. | §6, pp. 56–58, Fig. 16 and reconciliation checkpoint | Stronger independent exercise and mental model |
| The compatibility exercise distinguishes a missing field, an unconverted integer in satoshis, and the correct BTC measure. | §7, p. 64, compatibility checkpoint | Correctness and exercise validity |
| Both incidents show stale bars. Comparing underlying publication with BI refresh evidence identifies different first investigations. | §8, pp. 70–71, freshness checkpoint | Operational realism and application |
| Unchanged replays preserve 48 facts and three bars. A narrow run raises the 04:00 volume from 0.033 to 0.043 BTC and defers the older correction. The explicit repair changes the 02:00 high to 62,010.25 USDT per BTC. A blocked candidate preserves prior publication. | §9, pp. 75–77, Milestones 3, 4, and 6 | Prior replay error resolved and stronger application |
| The glossary links worked definitions and exercises, and the references describe what sources support. | §§10–11, pp. 79–80 | Reference utility and retention |

No core semantic cap applied on the new sample. Failure modes are demonstrated on pp. 18, 51, 58, and 76. The diagrams include explanatory flows and boundaries. Application includes diagnosing, predicting, designing, and collecting independent evidence.

## Theory vocabulary

| Term | Operational definition | Decision changed | Tested where |
|---|---|---|---|
| Grain | One row's meaning, pp. 8–9, 34–35 | Count facts or sum bar trade counts | p. 9 and p. 77, item 1 |
| At-least-once delivery | Ambiguous acknowledgement can lead to duplicate appends, p. 11 | Resend the same envelope and keep the logical key | p. 18, items 1–3 |
| Backpressure | Service below ingress builds a queue, p. 12 | Size catch-up capacity above ongoing ingress | p. 18, item 4 |
| Event and receipt time | Source occurrence and producer receipt answer different questions, p. 14 | Use the event hour for physical placement | p. 29, item 3 |
| Partition pruning | Directory-key predicates can eliminate whole files, p. 25 | Add explicit Hive keys and verify the plan | p. 29, items 1–2 |
| Replay idempotency | The same input and scope preserve the result, pp. 34, 39–40 | Freeze the scope and replace it atomically | p. 75, unchanged default and narrow replay |
| Watermark and allowed lateness | Progress must reach the end of the hour plus the separate grace, p. 40 | Keep a bar provisional until eligible | p. 41, item 3 |
| Transient failure | A temporary condition may clear across attempts, pp. 46–47 | Choose a bounded retry or fail fast and alert | p. 51, retry checkpoint |
| Reconciliation | Compare counts, keys, and revisions at the same scope, p. 56 | Block publication on an unexplained discrepancy | p. 58 and p. 76 |
| Compatibility | Contracts include meaning and units along with schema, pp. 62–63 | Version, notify, and provide migration for a breaking change | p. 64, items 1–3 |
| Availability time | A revision must be usable by the historical decision time, pp. 36–38 | Exclude a later correction from D1 | pp. 77–78, optional finance checkpoint |
| Scoped sequence completeness | Independent feed/channel/session progress, pp. 14–15 | Hold the affected scope incomplete until repair | pp. 77–78, optional finance checkpoint |

CAP and PACELC remain reference concepts in this review. The sample contains an operational explanation and no scored partition-failure decision exercise for them.

## Page review

| Rank | Strongest | Weakest |
|---|---|---|
| 1 | **p. 40.** The complete window-end SQL follows the numerical cutoff example on the same page. | **p. 39.** The staging projection begins near the foot of the page and carries into p. 40. |
| 2 | **p. 56, Fig. 16.** The reconciliation flow distinguishes delivery accounting, revision selection, and bar totals. | **p. 50.** The Airflow listing splits across pp. 50–51 and leaves its deployment functions illustrative. |
| 3 | **p. 77, Fig. 22.** The visible pass and fail branches lead into a cumulative evidence exercise with a consumer-facing decision. | **p. 70, Fig. 20.** The capability matrix is useful for lookup but pushes most of the diagnostic evidence and practice to the next page. |

## Adoption and next improvements

**Adopt with supplements.** Use the revised local companion as the core hands-on path. Pair it with an end-to-end orchestrator exercise from the official Airflow tutorials, a broker exercise with real acknowledgement and offset behavior, and a non-market dataset to test transfer of data contracts and grain. [Airflow tutorials](https://airflow.apache.org/docs/apache-airflow/stable/tutorial/index.html) · [Kafka delivery semantics](https://kafka.apache.org/documentation/#semantics)

1. Add a second dataset with different grain and consumer requirements to test transfer of replay, reconciliation, and contracts.
2. Add a runnable orchestration supplement with an explicit historical interval, a bounded retry, and a failed publication gate.
3. Extend delivery practice to a real local broker with a persisted pending send and a restart between manifest publication and offset commit.
4. Add a short cumulative assessment with independently graded cases for event-time policy, serving freshness, and recovery cost.
5. Tighten the remaining listing page breaks and place each diagnostic evidence table next to its prompt where feasible.

## Verification

The DuckDB 1.1.3 companion suite passed 28 core and finance tests, and the direct manuscript SQL runner passed three tests. Both standalone labs passed. The clean release-profile build used ReportKit v1.12.0 at `614ca502847f1875fbd87522e78a34acda6cefb5`. The strict build gate and PDF inspection passed, all 83 pages rendered, and the linked glossary resolved 21 internal links. Changed diagrams and selected pages were reviewed in grayscale. The Cloud toolchain reports a mismatch against the ReportKit reference fingerprint. The build report records the actual toolchain used. [Companion commands](../companion/README.md) · [Lab commands](../companion/labs/README.md)
