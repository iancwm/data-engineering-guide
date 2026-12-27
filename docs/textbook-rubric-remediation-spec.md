# Data Engineering Guide rubric remediation specification

This pass makes the core capstone safe to rerun and gives readers reliable ways to predict, observe, and explain what happens when it fails. The work spans the manuscript, the offline companion, the answer key, and the PDF. The eleven numbered sections, the generalist learning path, and the pinned ReportKit v1.12.0 publication workflow are the basis for the revision.

## Baseline and release goals

The audit scored the v1.0, 85-page release built from `6d431b1` at **70.2/100 before caps and 69/100 after the core semantic error cap**, with a verdict of **mine selectively**. Page references in this specification are printed pages in that baseline. The PDF viewer page is three higher. Use section titles, exercise names, and semantic figure or listing IDs to locate the corresponding material after reflow.

| Finding | Baseline evidence | Required work |
|---|---|---|
| An unchanged model rerun destroys data or creates duplicates | Pp. 40–42 and 77. Clean build produces 48 facts and three bars. The same-input default rerun produces zero facts and zero bars with ten passing checks. The prescribed one-hour rerun produces 65 fact rows and fails uniqueness. | Replay and reconciliation |
| The hourly model declares an open interval final | Pp. 41–42, `lst:sec04-hourly-ohlcv`. A 10:30 watermark marks the 10:00–11:00 bar final. | Window finalization |
| The storage exercise teaches the wrong file-read behavior | Pp. 26–30, Figure 7 and `lst:sec03-parquet-partition-query`. On DuckDB 1.1.3, neither timestamp-only predicate produces Hive file pruning in the audited case. Explicit date and hour predicates read one of three files. | Partition-pruning lab |
| The lost-ACK exercise relies on a resend the producer listing does not perform | Pp. 12, 18, and 20. The reconnect loop drops the pending send from its control flow and resets the retry count on each successful connection. | Delivery and recovery lab |
| Diagnostic prompts reward unsupported conclusions | The Section 4 case uses a correction outside both lookbacks. Section 6 omits the observed fact count. Section 8 rules out serving from dashboard symptoms alone. Section 9 removes raw files after its actual input was materialized. | Diagnostic exercises |
| Repeated terminology and diagrams need retrieval and navigational support | Pp. 3–10, 48, 76–81. The opening lifecycle figure lacks feedback, the retry figure omits exhaustion, the roadmap and publication gate have ambiguous arrows, and glossary entries lack worked-example links. | Learning sequence and PDF review |

First remove the reproducible semantic failures and check the other rubric caps. The editorial planning target is **80/100 or higher on a fresh review**, with **adopt with supplements** as a plausible outcome. The new score and verdict require evidence from the finished book. The optional point-in-time and feed-sequence labs remain useful regression controls.

## 1. Safe replay, grain, and reconciliation

**Priority P0.** The clean first-load demo and the repeated execution exercise must share the same tested data contract. The existing quick start remains a one-command clean demonstration and clearly labels its reset behavior. Provide a documented replay command or callable with the same fixture and persistent DuckDB state so the learner can actually run twice. Use a disposable or caller-specified output directory for destructive demonstrations.

### Data contract

| Asset | Meaning of one row | Baseline fixture expectation |
|---|---|---|
| Raw landing and delivery manifest | One observed delivery attempt, including an identical redelivery. Preserve the received payload or make its audit copy explicit. Retain a stable attempt reference. | 49 deliveries, including one duplicate |
| `accepted_trade_attempts` or an explicitly named equivalent | One successfully validated, normalized delivery attempt. A rejected attempt belongs in quarantine with its payload reference and reason. | 49 accepted, zero quarantined |
| `curated_trades` | One current valid trade per `(exchange_name, asset_symbol, source_trade_id)`. Keep the reason and evidence for revision selection visible. | 48 distinct keys |
| `stg_trades` and `fct_trades` | One modeled trade per the same key. State where the local companion combines a logical stage with another materialization. | 48 facts |
| `fct_hourly_ohlcv` | One bar per exchange, asset, and UTC event hour, with deterministic open/close ordering and an explicit finalization state. | Three hours, with total `trade_count` of 48 |

Treat immutable delivery identity, logical trade identity, and revision identity separately. Retrying the same envelope preserves its identity even when the broker records another delivery. Document the deterministic policy for identical duplicates and conflicting payloads. In the synthetic correction exercise, supply explicit revision ordering and show that a retransmitted older revision cannot undo a later correction. If the source provides no way to rank conflicting revisions, surface a conflict for resolution. Keep the general BTCUSDT case a current analytical view. Historical availability still belongs to the existing optional point-in-time lab.

### Update and publication behavior

1. Choose the UTC half-open run interval and lookback once from explicit run inputs. Capture the input snapshot used for the replay. An incremental refresh never recomputes its lower bound from the target after deleting rows.
2. Stage and check the affected trades and hourly bars before exposing them. Apply keyed or same-scope replacement within a single transaction supported by pinned DuckDB 1.1.3. Document the supported writer model and prevent concurrent publication from mixing snapshots. Before commit, a failure must leave the previous successful modeled output readable.
3. Recompute each affected bar from the full canonical set of trades for that hour, including unchanged members of the bar. A supported correction that changes the event hour requires both old and new hours to be rebuilt. A source contract that forbids time changes must route such rows explicitly to quarantine or review. Retain history outside the chosen interval. Corrections outside the routine lookback carry enough evidence for an explicit backfill.
4. Reconcile accepted plus quarantined attempts to received attempts within a stated scope. Report identical redeliveries separately from superseded revisions. Compare canonical keys and relevant revision values against facts, then compare `sum(trade_count)` against facts for the same scope and snapshot. Check for unexpectedly empty outputs. Legitimately empty intervals can pass when the input snapshot supplies evidence of zero expected records.
5. Keep deterministic validation failures observable and block publication. Include the run interval, input snapshot or fixture batch, failure, comparison counts, and disposition in the local result or log. Preserve source versus model grain in the examples, especially when basic row assertions pass on an empty table.

**Acceptance.** The same-input default rerun and a narrow rerun both preserve all 48 facts, three bars, canonical keys, and measures. A two-step fixture demonstrates that an in-window correction updates the same key and affected bar exactly once, while an out-of-window correction is resolved by an explicit backfill. Include an empty target bootstrap, a legitimately empty interval, a nonempty input that produces an empty candidate, and an injected failure before commit on a previously successful run. An invalid row produces a visible quarantine or failure outcome. A stale same-key revision fails the revision comparison even when counts agree. Run the assertions against both first-load and incremental paths. Retain a behavioral comparison between the printed SQL and its DuckDB translation, including the partition or key selected and the publication decision. [Model](../companion/scripts/build_models.py) · [Curated input](../companion/scripts/build_curated.py) · [Runner](../companion/scripts/run_all.py) · [Existing listing check](../companion/scripts/test_manuscript_sql_alignment.py)

**Manuscript touchpoints.** Update the quick start and the handoffs in Sections 2–7 and 9 wherever they name these assets or compare counts. Revise the Section 7 contract and show a repository-relative example learners can find. Rewrite Milestones 2–4 around the clean fixture, persistent replay, and a fault on the dependency the model actually reads. [Companion guide](../companion/README.md) · [Learning path](../manuscript/09-learning-path.md) · [Governance and serving](../manuscript/07-metadata-governance-serving.md)

## 2. Window finalization

**Priority P0.** One worked example defines event time, producer receipt time, durable landing time, event-time progress, and allowed lateness. For the local fixture, pass explicit progress `P` and grace `L` to the aggregation logic. With a watermark input that represents progress before the separate grace policy, the hour `[hour_start, hour_end)` is eligible for finalization when `P >= hour_end + L`. If describing an engine whose supplied watermark already accounts for that grace, show its equivalent boundary without applying the same delay twice. The latest event seen in a fixture is an observation, not evidence that other events are complete. Distinguish an eligible final bar from successful publication after quality checks.

**Acceptance.** Test the pinned SQL and companion with a 15-minute grace. A 10:30 progress mark and 11:14:59.999999 keep the 10:00 bar provisional. At 11:15 it becomes eligible, and it remains eligible after that boundary for the same input snapshot. A trade at 11:00 belongs to the next hour. Cover a late-but-allowed trade and a correction past the routine policy that has to travel through an explicit revision/backfill path. Include a learner prediction before the SQL runs. Abbreviate the listing lead-in and lay out the query as one readable statement or an unmistakably ordered continuation. [Transformation listing](../manuscript/04-transformation-processing.md) · [Event-time figure](../fragments/fig-sec02-event-time-watermark.tex)

## 3. Reproducible delivery and partition labs

**Priority P0.** These labs are local and deterministic. Use synthetic transport and storage, the pinned dependency set, and fixtures with inspectable outputs. An implementation simplification must be visible in the listing or lab description so readers can distinguish the capability being tested from production infrastructure guarantees.

### Delivery and recovery

- Keep a pending normalized envelope across the publish retry. Separate source reconnect and gap recovery from the broker send. Count repeated publish failures against one finite budget even when reconnections succeed, using bounded backoff and a clear terminal action. Stop or report an unresolved handoff if the budget expires. Only claim restart-safe buffering if the buffer is persisted.
- Demonstrate at least three synthetic broker outcomes. Failure before append requires retry and yields one durable copy on success. Lost acknowledgement after durable append can yield two append attempts or deliveries under the modeled at-least-once transport, with one logical curated result. A permanent failure exhausts the budget and visibly stops that path. Scope any broker-side idempotency assumption to the scenario.
- Demonstrate or trace crash ordering at the consumer boundary using a fixture or small state machine. Publish the durable file and record the manifest before committing the consumed offset. A restart after each boundary has a documented recovery decision, with no duplicate logical publish and no committed offset over missing data.
- Update the WebSocket listing, the lost-ACK diagram/checkpoint, and the answer key to use the same retry premise. In the nearby backpressure example, provide a finite burst or a drain rate greater than continuing ingress and let learners calculate when lag clears.

**Acceptance.** The executable fake records the same pending envelope on resend and the expected outcomes for pre-append failure, lost acknowledgement, and exhaustion. The trace includes durable append, ambiguous acknowledgement, eventual canonical trade, and the observed attempts. A deterministic trace covers file-before-manifest and manifest-before-offset crashes and a bounded terminal outcome. The book states which mechanisms the fixture demonstrates. [Ingestion](../manuscript/02-ingestion.md) · [Lost acknowledgement figure](../fragments/fig-sec02-delivery-retry-dedup.tex) · [Backpressure figure](../fragments/fig-sec02-backpressure.tex)

### Query planning

- Provide three Hive event-hour directories with one small Parquet file each. Keep the exercise separate from any storage layout used only by the quick start, or make the shared layout and paths explicit. Let the learner run three cases over the same fixtures and timestamp bounds: event-time predicate alone, event-time predicate plus matching `event_date` and `event_hour` predicates, and receipt-time predicate alone. Include a trade whose event hour differs from its arrival hour.
- Show the actual `EXPLAIN ANALYZE` file filter and the `1/3` file count under DuckDB 1.1.3 for the explicit key case. Explain what file and row-group statistics can skip separately from Hive directory pruning. Verify that the event-time predicates select the intended rows, and that porting the recipe to a different engine requires looking at its plan.

**Acceptance.** The documented local command regenerates the fixture and all three plans. The explicit key case reads one of three files and matches the event-time-only result. The timestamp-only cases show no Hive file filter on the pinned fixture. The receipt-time exercise chooses the correct, potentially different rows without guessing which files are skipped. Figure 7 and the answer key show the actual predicates. [Storage listing and checkpoint](../manuscript/03-storage.md) · [Partition figure](../fragments/fig-sec03-partition-pruning.tex)

## 4. Diagnostic exercises and answer keys

**Priority P1.** Every revised checkpoint identifies an input, a decision, the evidence a learner should hand in, and an answer with reasons. A working prompt cannot depend on an unavailable script or an unstated model assumption. Mark which parts can be checked offline with the companion and which are design exercises. Credit alternative answers that agree with the evidence.

| Location | Replacement task and grading evidence |
|---|---|
| §1, opening synthesis | Start with a plausible but wrong trade count from hourly bars. Ask for the row grain, correct query or measure, and the lifecycle boundary that owns the fix. Include a short answer and revisit the same choice later with a correction. |
| §2, lost acknowledgement and backpressure | Predict raw attempts and surviving trade keys in both failure cases. Set a drain rate and calculate backlog or clearance time. Require a trace or arithmetic, then name the responsibility boundary. |
| §3, partition pruning | Predict file reads and returned rows separately, run the three plans, and explain the late event’s two time values. Ask students to cite `File Filters` or the file count. |
| §4, lookback and window close | Use a fixed correction timestamp inside the three-day lookback and outside the shorter lookback. Keep its key constant and change a named measure. Ask which outputs change, why a key count can stay constant, and when the bar is eligible to finalize. |
| §5, retry and backfill | Show a transient timeout that eventually succeeds and a deterministic validation defect that should stop after the first attempt. Ask the learner to choose a bounded retry or fail-fast branch, name the owner and blocked asset, and map an example schedule to the exact half-open UTC data interval. Include an explicit retry-budget-exhausted path and specify a separately delayed trigger if used. |
| §6, interval reconciliation | Supply stage counts and an observed fact count for the same snapshot. Ask for both balancing calculations and one discriminating query. Show at least two plausible causes of the same shortfall and specify the evidence that distinguishes them. Include equal-count stale-revision detection. |
| §7, schema compatibility | Compare an unchanged consumer, a rename-only consumer adaptation, and a full unit-aware migration. Show the missing-field error and the 100-million-fold unit error under the corresponding branches. Require the versioning, migration-window, and owner notice steps. |
| §8, stale serving and architecture choices | Supply raw arrival, aggregate freshness, run status, and extract refresh timestamps. Include fresh facts with a stale extract and an upstream outage that yields the same user symptom. Require the first discriminating query or observation. Add a compact design comparison on access, cost per successful run, or topology using explicit constraints and a keyed trade-off. Label the existing trade data BTCUSDT. |
| §9, cumulative capstone | Make the first-load and replay instructions runnable verbatim. Inject a fault at the real input boundary. Combine one grain check, one late correction, one failed quality check, and one consumer-facing response. Require a small evidence bundle with the input scope, before/after results, the decision taken, and how it was verified. Keep the optional finance exercise and its alternative specialization routes identifiable. |

**Acceptance.** A reviewer answers the revised checkpoints without consulting the keys, then checks every expected observation and ambiguity against the key and runnable examples. Each exercise cited in the regrade is anchored by a stable heading or name, item number where applicable, and revised PDF page number. Claims about working code are confirmed with the documented commands on the no-credentials path. [Checkpoint answer key](../companion/exercises/README.md) · [Orchestration](../manuscript/05-orchestration.md) · [Quality](../manuscript/06-quality-reliability.md) · [Practitioner topics](../manuscript/08-practitioner-topics.md)

## 5. Retrieval, visuals, prose, and reference utility

**Priority P1.** Use the existing manuscript conventions and keep cross-references stable across pagination. Credit a theory term only when the book or its linked exercise operationally defines it, uses it in a decision, and tests that decision. Terms that only receive background coverage can stay in the glossary as lookup material. [Publication guidelines](../publication-guidelines.md)

- Add worked-example and exercise links for grain, delivery semantics, idempotency, partition pruning, watermark and allowed lateness, transient failure, reconciliation, compatibility, availability time, and scoped feed recovery. Link to reader-facing headings or exercise names that resolve inside the PDF. Keep a concise concept-to-exercise lookup in the glossary and link it to authoritative section references where helpful. Use descriptive link text and verified destinations.
- Teach the concept once at its working definition, retrieve it in the chapter exercise, and revisit it in a later context. Retain distinct mental models for event and receipt time, table and file, retry and replay, and current versus historical views. Rewrite any handoff paragraph that relies on raw listing IDs, repeated setup narration, or an ambiguous stand-in for the owning asset.
- Make Figure 1 show control and feedback around the data path and make the backpressure figure clear about arrival and service rates. Keep the most explanatory figures, especially the lost acknowledgement, the revision timeline, and reconciliation, aligned with the updated examples.
- Show the terminal retry transition in Figure 13 and restore an unambiguous progression in Figure 21. In Figure 22, show quality pass leading to publish, failure leading to quarantine and a blocked release, and serving depending on published output. Match the visible paths, captions, and plain-language descriptions to the tested workflow.
- Inspect the former near-empty carry-over pages in Sections 1, 5, and 10 after reflow. Merge stranded material with the preceding page when possible. Improve listing continuity, line wraps, and reference labels. Retain the A4 layout and choose layouts readable in grayscale. Keep one generated contents list.

**Acceptance.** At print scale, a reviewer can use each changed diagram to explain the corresponding decision, follow every arrow through its branch, and read the labels without zooming. The rendered PDF contains no clipped figure labels or leaked cross-reference IDs. A reader can go from an indexed term to a worked decision and its exercise, and find the appropriate chapter checklist or authoritative reference. The first and final learning chapters both contain a scored retrieval opportunity. [Lifecycle](../fragments/fig-sec01-lifecycle.tex) · [Retry state](../fragments/fig-sec05-retry-state.tex) · [Roadmap](../fragments/fig-sec09-learning-roadmap.tex) · [Capstone architecture](../fragments/fig-sec09-capstone-architecture.tex) · [Glossary](../manuscript/10-glossary.md) · [References](../manuscript/11-references.md)

## 6. Implementation order and release verification

1. Agree on table names, fixture counts, clock vocabulary, and existing CLI compatibility from Sections 1–2 above. Land replay, finalization, and reconciliation behavior with executable regression cases. Update the book’s contract once those outputs are observed.
2. Build the ingestion and pruning labs against the agreed fixture and interface. Confirm the new prompts use the supported commands. Then integrate manuscript and answer-key edits across chapter boundaries.
3. Integrate the diagnostic and retrieval changes, reconcile captions and links with the tested scenarios, and review the layout. Keep the companion’s synthetic first-load path and finance labs in the regression suite.
4. Validate and build the `release` profile from a fresh ignored output directory using the pinned ReportKit release and documented toolchain. Record the publication commit and ReportKit commit, build report, render/inspection results, and any environment mismatch. Review changed pages at normal A4 scale and inspect contents, bookmarks, links, listing continuity, and printed page numbering. Record material exceptions rather than treating a successful compile as visual or technical verification. [Build instructions](../README.md#building)
5. Regrade the final PDF with a reviewer who can run the companion. Review each numbered section and score a deep sample covering the first, middle, hardest, and final instructional chapters. Include one reproducibly random checkpoint set, report the draw, and exclude front matter and marketing copy. Compare the Section 7 baseline sample as an additional before/after control. Capture exact printed pages, figures, exercises, and run evidence. Re-test the original counterexamples and record all four cap decisions before publishing a score.

### Rubric evidence required for regrading

Score every dimension on 0–5 and multiply by its weight divided by five. Any score above 3 requires a page, figure, or exercise anchor. Keep both the raw total and the capped total. The overall caps are 69 for a core semantic error and 79 for absent failure modes. Decorative diagrams cap visuals at 2/5. Code-completion-only practice caps application at 3/5.

| Dimension | Weight | Baseline / 5 | New evidence to collect |
|---|---:|---:|---|
| Correctness | 18 | 2.5 | Before/after replay, finalization boundaries, actual Hive file reads, and manuscript/companion alignment |
| Mental models | 14 | 4.0 | Traceable definition, decision, and test for terms credited in the vocabulary inventory |
| Operational realism | 14 | 4.0 | Failure before and after acknowledgement, replay evidence, blocking reconciliation, and stale-serving diagnosis |
| Application | 12 | 3.5 | Runnable decisions, independently checkable evidence, a corrective change, and a cumulative project artifact |
| Prose | 10 | 4.0 | Plain-language contracts, consistent asset and clock names, and legible listing continuity |
| Visuals | 10 | 4.0 | Rendered figures that explain retry, window close, partition reads, and gated publication |
| Retention | 8 | 3.0 | An opening retrieval problem, a delayed revisit, and a cumulative evidence task |
| Exercises | 8 | 3.0 | Verified prompts and keys, valid alternative diagnoses, and the random set independently solved |
| Reference utility | 6 | 4.0 | Verified links from terms to definitions, decisions, exercises, and authoritative reference material |

Release evidence consists of the tested companion commands and outputs, the rebuilt PDF with its inspection results, and a fresh rubric report with a score table, evidence ledger, vocabulary inventory, three strongest and three weakest pages, adoption verdict with named supplements or mined sections, and five ranked remaining fixes. Close the correctness work only after the prior cap-triggering counterexamples pass their new regression checks.
