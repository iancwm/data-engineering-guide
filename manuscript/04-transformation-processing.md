# Section 4 - Data Transformation and Processing

Transformation and processing are where raw data becomes useful information. Ingestion and storage preserve data; this stage imposes structure, meaning, and business logic. It includes cleaning, standardizing, deduplicating, joining, aggregating, modeling, and computing derived datasets for analytics, machine learning, applications, and reporting.

This is often the most intellectually demanding part of data engineering because the engineer must understand both systems and semantics. A technically efficient pipeline can still be wrong if it joins at the wrong grain, applies the wrong business definition, loses late-arriving corrections, or silently duplicates facts.

## ETL and ELT

ETL stands for extract, transform, load. Data is transformed before it enters the target analytical system. ELT stands for extract, load, transform. Data is loaded first and transformed inside the warehouse, lakehouse, or processing engine. The ETL-versus-ELT table compares where the work happens and why a team might choose each pattern.

::: {#tbl:etl-elt}
Table: ETL and ELT patterns.

| Pattern | Description | Common use |
| --- | --- | --- |
| ETL | Transform before loading into the target platform | Strict preprocessing, legacy systems, sensitive data filtering, non-SQL workloads |
| ELT | Load raw data first, then transform inside the analytical platform | Cloud warehouses, lakehouses, SQL-centric analytics |
:::

ELT is common in modern platforms because storage is relatively cheap, compute is elastic, and analytical engines are powerful. Keeping raw data also supports reprocessing when business logic changes. If a metric definition changes, the team can rerun transformation logic against preserved raw data instead of going back to the source system.

ETL is still useful when data must be transformed before landing, when raw data cannot be stored for privacy or regulatory reasons, when the source emits data in a form that requires specialized parsing, or when the transformation is better handled by a dedicated compute engine such as Spark, Flink, or a machine learning pipeline.

The practical rule is not "always use ELT." It is: preserve raw data when safe and affordable, make transformation logic version-controlled and testable, and run computation where it is most reliable and cost-effective.

The transformation figure follows the movement from raw records to modeled outputs and makes the processing boundary visible before the detailed examples that follow.

[[REPORTKIT-VISUAL:fig:sec04-transformation-flow]]

## Cleaning and Standardization

Cleaning tasks include:

- normalizing date and timestamp formats;
- converting currencies and units;
- trimming invalid strings;
- deduplicating records;
- handling nulls;
- validating identifiers;
- standardizing categorical values;
- parsing nested structures.

Cleaning should not silently erase important facts. For example, replacing every missing value with zero can create misleading analytics. A better approach is to preserve missingness, document assumptions, and create explicit derived fields where needed.

## Distributed Processing Concepts

Processing means executing computation over data. Some transformations fit comfortably inside a single database or a single-machine engine such as DuckDB or Polars. Others require distributed processing across many machines.

A useful mental model is map and reduce:

- map operations apply independently to records or partitions, such as parsing JSON, casting fields, filtering rows, or calculating row-level derived columns;
- reduce operations combine records, such as aggregations, joins, deduplication, ranking, and window functions.

The expensive part of distributed processing is usually data movement. A shuffle occurs when data must be redistributed across machines, often because records with the same key need to meet in the same partition. Joins, group-bys, distinct operations, and some window functions can trigger shuffles.

For Spark, Flink, Beam, and similar engines, good performance often depends on:

- filtering early;
- selecting only needed columns;
- avoiding unnecessary joins;
- joining on well-distributed keys;
- using broadcast joins when one table is small enough;
- choosing appropriate partition counts;
- avoiding operations that pull large data back to a driver process;
- writing outputs in file sizes and partitions suited to downstream queries.

Engines such as Spark use lazy evaluation: they build a logical plan before execution and optimize that plan when an action runs. This allows predicate pushdown, projection pushdown, join reordering, and other optimizations. The engineer should still inspect plans and measure performance. Optimizers are powerful, but they cannot fix unclear business logic, poor keys, bad partitioning, or unnecessary materialization.

## Batch, Streaming, and Real-Time Processing

Data processing can happen on a schedule, continuously, or in response to events.

Batch processing handles data in bounded chunks. A job may run hourly, daily, or weekly. Batch is often simpler, cheaper, and easier to debug than streaming.

Batch is appropriate when:

- data does not need to be available immediately;
- source systems provide periodic extracts;
- transformations require large joins or historical context;
- reproducibility and auditability are more important than low latency.

Streaming processing handles data continuously as it arrives. It is useful for fraud detection, monitoring, personalization, IoT, alerts, and operational analytics.

Streaming introduces challenges:

- events can arrive late or out of order;
- failures can cause duplicates;
- state must be managed over time;
- exactly-once behavior is difficult and system-specific;
- testing and replay require careful design.

"Real-time" is often used loosely. Many business needs are actually near real-time. A fraud decision may need milliseconds. A support dashboard may need one-minute freshness. An executive dashboard may be fine with hourly updates. The latency table gives the terms a practical range rather than treating them as guarantees.

::: {#tbl:processing-latency}
Table: Processing latency terms and typical ranges.

| Requirement | Typical meaning |
| --- | --- |
| Real-time | Milliseconds to seconds |
| Near real-time | Seconds to minutes |
| Frequent batch | Minutes to hours |
| Periodic batch | Daily or longer |
:::

Lower latency usually increases complexity and cost. The right design meets the real business need, not the most impressive technical target.

## Idempotent and Incremental Transformations {#sec04-replay}

Idempotency means that running the same transformation with the same input produces the same output. This matters because recurring jobs fail, retry, backfill, and rerun.

Unsafe pattern:

```sql
INSERT INTO fct_trades
SELECT *
FROM stg_trades
WHERE event_date = :target_event_date;
```

If this job runs twice, it may duplicate rows.

The parameter is a UTC event date, and the model should replace or merge the complete bounded interval rather than append a second copy. The same principle applies to a lookback window used to catch late events.

Safer patterns include:

- create or replace a complete derived table;
- overwrite a complete partition after the replacement data is ready;
- merge by a stable business key;
- delete and insert a bounded date range inside a transaction;
- write to a new table version and atomically swap or commit it.

Incremental processing avoids recomputing all history every run. A high-water mark tracks progress through a source by timestamp, identifier, offset, or table version. To admit some late arrivals without scanning all history, choose an event-time lookback from the run's recorded UTC interval. Freeze the input snapshot and bounds before writing. If the process deletes rows and then calculates the insert cutoff from the altered target, a retry can lose or duplicate data. Stage the full replacement and publish it atomically.

For streaming transformations, the equivalent concepts are checkpoints, offsets, event time, watermarks, and state. A streaming aggregation may keep a time window open for late events before finalizing output.

## Joins and Enrichment

Data becomes more valuable when connected. Orders become more useful when joined to customers, products, promotions, and shipping events. Enrichment may also add external reference data such as geographies, exchange rates, taxonomies, or risk scores.

Joins require careful attention to:

- key uniqueness;
- many-to-many relationships;
- slowly changing dimensions;
- time validity;
- missing matches;
- duplicate amplification.

If a join unexpectedly increases row counts, it may be multiplying records. Row count tests before and after joins are simple but powerful safeguards.

## Grain {#sec04-grain}

Grain is the meaning of one row in a dataset. It is the most important modeling decision in transformation.

Examples:

- one row per trade;
- one row per order line item;
- one row per customer per day;
- one row per asset per exchange per hour.

Every column in a model should match its grain. If a table is one row per trade, then trade price and quantity fit naturally. Daily volume does not, unless it is clearly a repeated contextual attribute and the duplication is intentional. If a table is one row per customer per day, then transaction-level columns do not belong unless they have been aggregated to that level.

Many analytical errors are grain errors. Joining a daily customer table to a transaction table without aggregating first may multiply rows and inflate metrics. Declaring grain before writing SQL prevents a surprising amount of damage.

The join-cardinality figure shows why a query can remain syntactically valid
while its measure becomes wrong: one trade row joined to several reference
rows produces several output rows. Pre-aggregate or deduplicate the reference
side when the intended output is still one row per trade.

[[REPORTKIT-VISUAL:fig:sec04-join-cardinality]]

## Aggregation and Metrics

Aggregation summarizes lower-grain data into higher-grain outputs. For example, order line items may be aggregated into daily revenue by product category.

Good metric definitions specify:

- the entity being measured;
- the grain of the output;
- inclusion and exclusion rules;
- time boundaries and timezone;
- handling of refunds, cancellations, and corrections;
- ownership and approval.

Metrics are organizational contracts, not just SQL expressions. Two teams can both calculate "active users" correctly according to their own definitions and still disagree because the definition was not shared.

## Dimensional Modeling

Data modeling structures data for use. Common modeling styles include normalized relational models, dimensional models, wide analytical tables, data vault models, and entity-centric models.

Dimensional modeling is especially common in analytics. It separates facts, which represent business events or measurements, from dimensions, which describe entities. The dimensional-model table defines the building blocks used in the examples that follow.

::: {#tbl:dimensional-model-elements}
Table: Dimensional-model elements.

| Model element | Description | Example |
| --- | --- | --- |
| Fact table | Measurements or events | order line, payment, page view |
| Dimension table | Descriptive context | customer, product, date, region |
| Grain | Meaning of one row | one row per order line |
| Measure | Numeric value to aggregate | revenue, quantity, duration |
:::

Fact tables are usually long and relatively narrow. They contain event keys, foreign keys, timestamps, and measures such as price, quantity, duration, balance, or revenue.

Common fact table types include:

- transaction facts, with one row per event;
- periodic snapshot facts, with one row per entity per time period;
- accumulating snapshot facts, with one row per process that changes as the process moves through stages.

Dimension tables contain descriptive attributes such as customer segment, product category, country, asset class, or exchange type. They are often wider and more descriptive than fact tables.

Surrogate keys are often used in dimensions to insulate analytical models from source-system keys. They are especially useful when the same business entity appears in multiple source systems, when natural keys can change, or when slowly changing dimensions are required. They are not magic, and they are not always required; the design should follow history, integration, and query needs.

A star schema places a fact table at the center and connects it directly to dimensions. This is usually easier for analysts and BI tools than a highly normalized schema. A snowflake schema further normalizes dimensions into subdimensions, which can reduce duplication but adds joins and complexity.

Good models make common questions easy and uncommon questions possible.

## Slowly Changing Dimensions

Dimension attributes change. A customer moves country, a product changes category, a security changes classification, or an account changes relationship manager. Slowly changing dimension techniques define how much history to preserve. The slowly-changing-dimension table compares the common history policies.

::: {#tbl:slowly-changing-dimensions}
Table: Slowly changing dimension types.

| Type | Behavior | Use case |
| --- | --- | --- |
| Type 1 | Overwrite the old value | Current-state reporting where history is not needed |
| Type 2 | Add a new row with validity dates | Point-in-time analysis and historical reporting |
| Type 3 | Add a previous-value column | Limited history for a small number of attributes |
:::

Type 2 dimensions are powerful because they allow point-in-time joins. A fact can join to the dimension row that was valid when the event occurred. This is critical when historical meaning matters, but it adds complexity to keys, joins, and tests.

Business validity is only one clock. A row may describe an interval that was
already in effect but arrive as a correction later; a historical decision
must first limit candidate versions to those available by its decision time,
then use the interval from the version visible at that time. A current Type 2
table whose old interval was retroactively shortened cannot answer that
question on validity dates alone.

## Optional Finance Example: Point-in-Time Selection {#sec04-point-in-time}

The optional finance route applies that rule to one synthetic fundamental
observation for `EQ1`, with `period_end=2025-12-31`. Revision `F1` has value
100 and `available_at=2026-01-06T14:00:00Z`; later revision `F2` corrects it
to 95 at `2026-01-10T14:00:00Z`. Decision `D1` at
`2026-01-07T21:05:00Z` can select only F1, while `D2` at
`2026-01-13T21:05:00Z` can select F2. The decisions use the inclusive rule
`available_at <= decision_at`; tied eligible revisions use the greatest
`revision_id` in lexical order. Today's latest value alone would incorrectly
replace D1's historical answer with F2.
The lab's explicit session calendar uses `America/New_York`; both decisions
occur five minutes after the corresponding 16:00 local close.

The timeline separates the reporting period from the later availability of
each revision and the two decision times.

[[REPORTKIT-VISUAL:fig:sec04-pit-revision-timeline]]

**Runnable with adaptation.** The finance lab loads the synthetic JSONL
fixture into a typed DuckDB table named `fixture` and sets the session
timezone to UTC. This focused query preserves every decision row, including a
decision with no eligible observation, and selects the latest available
period and revision with the lab's deterministic tie-breaker.

::: {#lst:sec04-pit-selection}
Listing: Fundamental revision visible at each decision.

```sql
WITH decisions AS (
    SELECT decision_id, instrument_id, decision_at,
           CAST(decision_at AS DATE) AS decision_date
    FROM fixture
    WHERE kind = 'decision'
)
SELECT d.decision_id,
       f.record_id,
       f.revision_id,
       f.period_end,
       f.available_at,
       f.value
FROM decisions d
LEFT JOIN LATERAL (
    SELECT f.record_id,
           f.revision_id,
           f.period_end,
           f.available_at,
           f.value
    FROM fixture f
    WHERE f.kind = 'fundamental'
      AND f.instrument_id = d.instrument_id
      AND f.period_end <= d.decision_date
      AND f.available_at <= d.decision_at
    ORDER BY f.period_end DESC,
             f.available_at DESC,
             f.revision_id DESC
    LIMIT 1
) f ON TRUE
ORDER BY d.decision_at, d.decision_id;
```
:::

The selection matches the lab's `RESULT_SQL`: for fundamentals it first
limits rows to the decision's instrument, eligible reporting periods, and
`available_at <= decision_at`, then orders by period, availability, and
revision identifier. The full lab also requires reference versions to be
available at the decision, then applies the appropriate business-valid
interval rule to symbol mappings and membership and records selected
revision IDs. D1's result is F1 = 100, symbol `AAA`, universe `EQ1, EQ2`;
D2's is F2 = 95, symbol `AAB`, universe `EQ1`. The deliberately wrong
current-value comparison assigns F2 = 95 to D1.

For the same case, a feature window ends at or before its decision and may
use only rows available by that time. A label window starts strictly after
the decision and is kept for evaluation, never joined into the decision's
features. It follows the next open synthetic session; the closed 2026-01-11
date is not a label session. Raw closes remain unchanged. The split was
available on 2026-01-08 and effective on 2026-01-09, so D1 cannot use its
factor. For a D2 comparison stated in post-split share units, this example
multiplies a pre-split raw close by 0.5. That is a stated split convention,
not a total-return adjustment; dividends would require separate cash-flow
and reinvestment assumptions. In the lab, D1's feature is raw close 100 on
`S20260107` and its next-open label is 102 on `S20260108`; D2's feature is 55
on `S20260113` and its next-open label is 56 on `S20260114`. D2's split
comparison is the January 8 raw close, 102 × 0.5 = 51 post-split units.

## Transformation Tooling Landscape

Different tools fit different transformation workloads. The transformation-tooling table groups them by execution model and highlights the failure mode to watch.

::: {#tbl:transformation-tooling}
Table: Transformation tooling and operating trade-offs.

| Tool | Best fit | Key ideas | Watch out for |
| --- | --- | --- | --- |
| dbt | SQL transformations in warehouses and lakehouses | models, refs, DAGs, tests, documentation | hardcoded table names, unclear grain, weak tests |
| Spark | distributed batch and large-scale transformations | DataFrames, SQL, partitions, shuffles, Catalyst | unnecessary shuffles, driver collection, poor partitioning |
| Flink | stateful stream processing | event time, state, watermarks, checkpoints | operational complexity and state management |
| Beam | portable batch and streaming pipelines | unified model, runners, windows | runner-specific behavior and debugging |
| DuckDB | local analytical SQL and prototyping | in-process OLAP, Parquet, SQL | not a distributed production warehouse |
| Polars | fast single-machine DataFrame processing | lazy plans, columnar execution, Rust engine | memory limits still matter |
| SQL warehouses | governed ELT and analytics | SQL, optimization, access control | cost, warehouse-specific syntax, lock-in |
:::

dbt deserves special attention because it changed how many teams write transformations. Conceptually, dbt is a framework for managing SQL transformation code. A dbt model is usually a `SELECT` statement. dbt compiles that statement, resolves dependencies through `ref()` calls, runs models in dependency order, and supports tests and documentation.

dbt does not extract or load data. It assumes data already exists in the warehouse or lakehouse. It is mainly a transformation tool in an ELT architecture.

When using AI to generate transformation code, supervise the architecture:

- require the model grain to be stated;
- require explicit column lists rather than `SELECT *`;
- require idempotent materialization or merge logic;
- require tests for uniqueness, nulls, relationships, accepted values, and business rules;
- require `ref()` or equivalent dependency references rather than hardcoded table names;
- inspect joins for fan-out and unintended many-to-many relationships.

## Common Transformation Anti-Patterns

Common mistakes include:

- mixing grains inside one model;
- using `SELECT *` in production models;
- embedding business logic in ingestion instead of version-controlled transformation;
- creating one giant table that tries to serve every use case;
- using append-only inserts for recurring derived tables without deduplication;
- applying filters before preserving raw data;
- joining without checking row counts before and after;
- calculating metrics without documented definitions;
- hiding null handling, timezone assumptions, or currency conversions.

These errors are dangerous because they often produce plausible numbers. A pipeline can run successfully and still be analytically wrong.

## Capstone Continuation: Modeling the Crypto Lakehouse

The crypto lakehouse project can now be transformed into a small dimensional model. This stage consumes the `curated_trades` table produced in Section 3; it does not read directly from the exchange or infer fields from file paths. The goal is to let an analyst answer questions such as: what was the average hourly traded quantity for BTC on Binance over a requested UTC interval?

The modeling contract is:

- Input grain: `curated_trades` contains one row per unique `(exchange_name, asset_symbol, source_trade_id)`.
- Time: `event_timestamp`, `ingested_at`, `event_date`, and `event_hour` retain the UTC conventions established during ingestion and storage. `hour_start_utc` is derived from `event_timestamp`, not from the arrival time.
- Key and measures: `source_trade_id` identifies the exchange trade; `price` is USDT per BTC and `quantity` is BTC. The model does not invent a converted currency measure.
- Late data: incremental runs reprocess a documented event-time lookback window and merge or replace it idempotently. An hourly bar is considered final only after the project's allowed-lateness policy is satisfied.
- Output grain: `fct_trades` remains one row per trade, while `fct_hourly_ohlcv` has one row per `(exchange_name, asset_symbol, hour_start_utc)`.

One possible local architecture:

1. Use DuckDB as a local analytical engine.
2. Use dbt with a DuckDB adapter to manage SQL models, dependencies, tests, and documentation.
3. Read `curated_trades` from the local lakehouse, or its documented Parquet representation when a table format is not being used.
4. Build staging models that project the canonical trade fields and preserve one row per trade.
5. Build dimension models such as `dim_asset`, `dim_exchange`, and a date or time dimension if useful.
6. Build a transaction fact table, `fct_trades`, with one row per trade.
7. Build an hourly aggregate fact, `fct_hourly_ohlcv`, with one row per asset, exchange, and UTC hour.
8. Add tests for unique trade identifiers, positive prices and quantities, non-null timestamps, relationship integrity, and expected row counts.

The raw and accepted layers account for attempts, including redeliveries. `curated_trades` has already resolved those attempts to one current valid row per trade. Staging and facts keep that grain. The local companion uses `fct_trades` for the typed staging projection as well as the trade fact, so it need not materialize a second identical table.

**Runnable with adaptation.** Read the canonical keys in a frozen UTC scope.
Supply `scope_start` and `scope_end` as DuckDB timestamp parameters derived
from the run interval and lookback before any target mutation. The bounds
stay fixed for staging, replacement, and verification.

::: {#lst:sec04-deduplicate-trades}
Listing: Scoped trade staging projection.

```sql
-- Grain: one row per (exchange_name, asset_symbol, source_trade_id).
SELECT
    exchange_name,
    asset_symbol,
    source_trade_id,
    revision,
    event_id,
    event_timestamp,
    ingested_at,
    CAST(price AS DECIMAL(20, 8)) AS price,
    CAST(quantity AS DECIMAL(20, 8)) AS quantity
FROM curated_trades
WHERE event_timestamp >= $scope_start
  AND event_timestamp < $scope_end;
```
:::

Check the staged keys against the input snapshot, then replace the same
scope inside a transaction. Leave the surrounding history available. If a
lookback cuts through an hour, build its bar from the whole hour in the
candidate fact table. That includes new in-scope facts and retained
out-of-scope facts. A correction beyond the routine lookback needs an
explicit backfill. If a source supports revisions to event time, repair
both the old and new hours. The local fixture allows price and quantity
corrections and rejects a changed event timestamp for the same key.

## Finalizing Hourly Bars {#sec04-window-finalization}

An hour covers `[start, end)` in UTC. This fixture supplies an event-time
progress mark separately from the allowed-lateness grace. An hour becomes
eligible to finalize when progress reaches `hour_end + grace`. For a
10:00–11:00 hour and a 15-minute grace, progress at 10:30 or 11:14:59 leaves
it provisional. At 11:15 it becomes eligible. A trade at 11:00 belongs to
the next hour. In a streaming engine whose supplied watermark already
includes this same grace, compare that watermark directly with the window
end. The newest observed trade may be ahead of missing records elsewhere
and is insufficient evidence of completeness. The final flag is eligibility
under the time policy. Publication also requires the quality gate.

**Runnable with adaptation.** Bind `scope_start` and `scope_end` to complete
UTC hour boundaries, `progress_utc` to the explicit progress mark, and
`grace_minutes` to the nonnegative grace. Supply `stg_trades` at canonical
trade grain, or use the local `fct_trades` projection. The trade ID breaks
equal event timestamps consistently within each exchange and asset.

::: {#lst:sec04-hourly-ohlcv}
Listing: Hourly OHLCV with a window-end finalization rule.

```sql
WITH candidate_hours AS (
    SELECT *
    FROM stg_trades
    WHERE event_timestamp >= $scope_start
      AND event_timestamp < $scope_end
), bars AS (
    SELECT
        exchange_name, asset_symbol,
        date_trunc('hour', event_timestamp) AS hour_start_utc,
        arg_min(price, (event_timestamp, source_trade_id)) AS open_price,
        max(price) AS high_price,
        min(price) AS low_price,
        arg_max(price, (event_timestamp, source_trade_id)) AS close_price,
        sum(quantity) AS total_quantity,
        count(*) AS trade_count
    FROM candidate_hours
    GROUP BY 1, 2, 3
)
SELECT *, hour_start_utc + INTERVAL '1 hour'
        + $grace_minutes * INTERVAL '1 minute'
        <= $progress_utc AS is_final
FROM bars;
```
:::

`fct_hourly_ohlcv` remains a current analytical view rebuilt from the
currently canonical trades. A repair can revise an already finalized bar.
A historical replay requires versioned inputs, the earlier availability
boundary, and the bar definition in force at the decision time.

This project teaches:

- how to preserve raw data while building curated models;
- how to declare grain across staging, dimensions, and facts;
- how a transformation DAG runs models in dependency order;
- how idempotent materializations make reruns safe;
- how quality tests catch transformation bugs before they reach dashboards;
- how aggregation changes the meaning of one row.

## Transformation Output and Handoff

At the end of this stage, the project should expose:

- `stg_trades`, a typed and deduplicated one-row-per-trade model with the composite trade key and both UTC timestamps;
- `fct_trades`, the transaction-level fact used for detailed analysis;
- `fct_hourly_ohlcv`, an idempotently rebuilt or merged hourly aggregate with documented open, high, low, close, quantity, and count semantics;
- version-controlled model definitions and a declared event-time lookback policy for late data.

Section 6 consumes these models as data products. Its checks should compare raw, accepted, quarantined, and deduplicated counts using the declared grains; it should not expect the hourly aggregate's row count to equal the trade fact's row count.

The capstone handoff is `curated_trades → stg_trades → fct_trades →
fct_hourly_ohlcv`. The first three remain one row per unique trade; the final
model is one row per exchange, asset, and UTC hour. Section 5 schedules this
lookback-aware work, and Section 6 validates its counts and finalization rule.

**Common beginner mistakes.** Leaving grain implicit, joining two fact tables
directly, full-refreshing a growing history by default, and rewriting every
partition when one late event arrives can all produce plausible but expensive
or inflated results.

## Checkpoint: Diagnose a Shortened Lookback {#sec04-checkpoint-lookback}

::: practice
Two trades on 7 September form the 10:00 UTC bar. The 10:10 trade costs 100
USDT and has quantity 2 BTC. The 10:50 trade costs 110 USDT and has quantity
1 BTC. A new revision of the 10:50 trade corrects its price to 90 USDT and
keeps the same key, timestamp, and quantity. Its validated revision enters
`curated_trades` at 12:00 UTC on 8 September. The next run covers 13:00–14:00
UTC that day. Compare a three-day routine lookback with a 30-minute lookback.

1. Predict which run selects the correction. Give the event-time bound
   that excludes it from the shorter run and name the repair path.
2. Write both bars' open, high, low, close, total quantity, and trade count.
   Name the check you would use to catch the stale revision when counts balance.
3. Independently test window eligibility for `[10:00, 11:00)` at 10:30,
   11:14:59.999999, 11:15, and 11:16 UTC with a 15-minute grace. State
   which interval owns a trade timestamped exactly 11:00.

Record your expected bars before checking the answer. To reproduce the
lookback decision on the companion's different fixture, use the persistent
replay and explicit repair in the [Reliable Models milestone](#sec09-replay).
:::

## Transformation and Processing Checklist

Before implementing a transformation pipeline, define:

- the grain of each input and output model;
- the source-of-truth fields and business definitions;
- whether the model is full-refresh, incremental, or streaming;
- the idempotency strategy;
- the deduplication keys;
- the late-arriving data policy;
- the event-time timezone, interval boundaries, and lookback window;
- the join keys and expected cardinality;
- the aggregation level and metric definitions;
- the test suite and failure behavior;
- the compute engine and cost expectations;
- the partitioning and output layout;
- the documentation and ownership.

Transformation is successful when the output is not only technically valid, but semantically correct, reproducible, tested, and understandable.

## Further Learning {#sec04-further-learning}

- **[About incremental models](https://docs.getdbt.com/docs/build/incremental-models)**, dbt Labs official documentation (accessed 2026-09-18). Shows how a framework applies lookback and write strategies around the scoped staging query.
- **[The `ref()` function](https://docs.getdbt.com/reference/dbt-jinja-functions/ref)**, dbt Labs official documentation (accessed 2026-09-18). Explains how `ref()` builds the model dependency DAG referenced throughout this section's dbt discussion.
- **[Aggregate Functions](https://duckdb.org/docs/sql/functions/aggregates)**, DuckDB official documentation (accessed 2026-09-18). Documents `arg_min`/`arg_max` and the other ordered aggregates used to compute open and close prices in the hourly OHLCV listing.
- **[FROM and JOIN clauses](https://duckdb.org/docs/stable/sql/query_syntax/from)**, DuckDB official documentation (accessed 2026-09-26). Documents `LATERAL` joins, the correlated selection form used in `lst:sec04-pit-selection`, and the separate predicate rules for `ASOF` joins.
- Ralph Kimball and Margy Ross, *The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling*, 3rd edition (Wiley, 2013). The standard reference for star schemas, surrogate keys, and the slowly changing dimension types introduced in this section.
