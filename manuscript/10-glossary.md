# Section 10 - Glossary

## Task Index {#sec10-task-index}

Find the explanation, try the exercise, and compare your reasoning with the
worked solution.

| Task | Start here | Practice | Worked solution |
| --- | --- | --- | --- |
| Repair an hour | [Bound the replay](#sec04-replay) | [Find the missed correction](#sec04-checkpoint-lookback) | [Compare both bars](#sec04-lookback-solution) |
| Prove a replay is safe | [Inspect a repeat run](#sec09-replay) | [Predict the correction and its scope](#sec04-checkpoint-lookback) | [Check the window and revision](#sec04-lookback-solution) |
| Stop a bad publication | [Reconcile the same scope](#sec06-reconciliation) | [Trace the shortfall](#sec06-checkpoint-reconciliation) | [Find the first mismatch](#sec06-reconciliation-solution) |
| Diagnose stale serving | [Check the serving contract](#sec07-serving-contract) | [Compare two incidents](#sec08-stale-dashboard) | [Identify the failing boundary](#sec08-stale-dashboard-solution) |
| Choose a storage guarantee | [Review partitions and latency](#sec03-distributed-storage) | [Choose during a split](#sec03-storage-guarantees) | [Justify the trade-off](#sec03-storage-guarantees-solution) |
| Apply the five questions to orders | [Recall the five questions](#sec01-five-questions) | [Trace a retail correction](#sec09-retail-transfer) | [Check counts, revenue, and cost](#sec09-retail-transfer-solution) |

## Concepts in Practice {#sec10-concept-exercises}

Use this lookup to find the working definition and revisit the decision
in an exercise.

::: {#tbl:sec10-concept-exercises}
Table: Worked examples and retrieval exercises.

| Concept | Worked example | Exercise |
| --- | --- | --- |
| Grain | [Choose row meaning](#sec04-grain) | [Count trades](#sec01-checkpoint-grain) |
| Delivery and idempotency | [Delivery guarantees](#sec02-delivery-semantics) and [safe redelivery](#sec02-idempotency) | [Trace a lost acknowledgement](#sec02-checkpoint-delivery) |
| Partition pruning | [Use Hive partition keys](#sec03-partition-pruning) | [Compare three DuckDB plans](#sec03-checkpoint-pruning) |
| Lookback and replay | [Rebuild a scoped interval](#sec04-replay) | [Replay and correct a trade](#sec09-replay) |
| Watermark and grace | [Apply the finalization boundary](#sec04-window-finalization) | [Predict when a bar finalizes](#sec04-checkpoint-lookback) |
| Transient failure | [Choose a retry policy](#sec05-retries) | [Choose whether to retry](#sec05-checkpoint-retries) |
| Reconciliation | [Compare one scope across stages](#sec06-reconciliation) | [Find why an interval does not balance](#sec06-checkpoint-reconciliation) |
| Compatibility | [Read the curated-trades contract](#sec07-data-contracts) | [Test a rename and unit change](#sec07-schema-compatibility) |
| Availability time | [Select a decision-time revision](#sec04-point-in-time) | [Find a later revision leaking into D1](#sec09-specialization) |
| Scoped feed recovery | [Trace a sequence gap and repair](#sec02-late-data) | [Predict the scope that stays incomplete](#sec09-specialization) |
:::

## Terms for Quick Lookup

**API** lets systems exchange data or functionality. An **asset** is a
named data product whose updates can trigger work. **Availability time**
is when a validated revision can first be used by a specified consumer.

**Backfill** reruns a historical interval. **Backpressure** slows or
buffers producers when downstream cannot keep up. **Batch processing**
handles bounded groups of records.

**Change data capture** records source inserts, updates, and deletes. A
**checkpoint** records durable progress. A **DAG** is a directed acyclic
graph of tasks and dependencies.

A **data catalog** helps users find and understand assets. A **data
contract** defines producer and consumer expectations. A **data lake**
stores raw and processed data. A **data lakehouse** adds managed tables
and analytical capabilities to a lake.

**Data lineage** records where data came from and how it was transformed
or consumed. A **data mart** serves a specific business area. **Data
observability** collects evidence to explain unexpected data states.

A **data pipeline** repeatably moves and transforms data. **Data quality**
is fitness for a specified use. A **data warehouse** serves analytical
queries. **Delivery semantics** describe loss and duplication guarantees.

**Durable landing time** marks persistence. **ELT** transforms after
loading the target, and **ETL** transforms before loading. **Event time**
is when the source says the event happened.

A **feature store** manages reusable model features. **Freshness** is age
relative to a specified clock and target. **Grain** is what one row
represents. **Idempotency** preserves the result on a same-input, same-scope rerun.

**Orchestration** coordinates work and run state. **Partitioning** organizes
data into subsets. **Partition pruning** skips excluded partitions.
A **point-in-time query** selects versions available by a stated decision,
then applies the business-time rule.

**Producer receipt time** marks acceptance from the source. Name the clock
when using “ingestion time.” **Quarantine** isolates suspect input.
**Reconciliation** compares counts, keys, or revisions across the same scope.

A **revision** identifies a version of a logical observation. **Schema
drift** is changing source structure. An **SLO** is a measured
service-level target. A **source of truth** resolves conflicting values.

**Streaming** processes data as it arrives. A **table format** adds
metadata and transactions over files. A **transient failure** can clear
without changing the input or code. A **watermark** estimates event-time
progress. With a separate **allowed-lateness** grace, an hour can finalize
when progress reaches its end plus that grace.
