# Section 6 - Data Quality and Reliability

Data quality is the degree to which data is fit for its intended use. Data reliability is the engineering practice of making that quality consistent over time. If processing turns raw data into information, quality and reliability are what make that information trustworthy.

Quality is not the same as cleaning. Cleaning happens during transformation: casting types, standardizing values, removing obvious defects, and applying business logic. Data quality in the operational sense is broader. It defines the assertions, checks, monitoring, ownership, and incident response needed to stop bad data from silently reaching consumers.

The goal is not perfect data. The goal is known, measured, communicated trust. A dataset used for exploratory analysis may tolerate rough edges. A dataset used for trading, regulatory reporting, billing, or executive decisions needs much stronger controls.

The quality-control figure places checks at the boundaries where each class of failure becomes observable, from source schema and completeness through publication freshness and ownership.

[[REPORTKIT-VISUAL:fig:sec06-quality-control-points]]

## Dimensions of Data Quality

The quality-dimensions table connects each expectation to a question and an executable check.

::: {#tbl:quality-dimensions}
Table: Data-quality dimensions and example tests.

| Dimension | Question | Example test |
| --- | --- | --- |
| Completeness | Is expected data present? | no missing daily partitions |
| Accuracy | Does data reflect reality? | totals reconcile to source |
| Validity | Does data follow rules? | email format is valid |
| Consistency | Do datasets agree? | customer IDs match across tables |
| Timeliness | Is data available when needed? | table refreshed by 08:00 |
| Uniqueness | Are duplicates controlled? | primary key is unique |
| Integrity | Are relationships valid? | every order has a customer |
:::

Quality is contextual. A dataset can be good enough for exploratory analysis but not acceptable for regulatory reporting.

For market, pricing, or fundamental datasets, these dimensions become concrete. A price table may need tests for missing securities, stale values, negative prices, duplicated vendor records, invalid currency codes, suspicious day-over-day moves, and reconciliation against source delivery counts. The exact tests should follow the use case, not a generic checklist.

## Market-Data Checks in the Optional Finance Lab

The BTCUSDT companion checks a bounded trade-only fixture. It can
check positive prices and quantities, duplicate trade keys, received-versus-
accepted counts, and hourly reconciliation. The optional finance fixtures add
checks for selected revisions being available by each decision, unique
point-in-time joins, positive synthetic raw closes, expected session rows,
revision counts, expected delivered-record counts, and sequence gaps and
duplicates within each declared feed, channel, and session. A production
source-count limit is meaningful only when its source contract defines the
count and interval being compared. These checks validate the teaching data
and its query; they do not establish that a real market source is complete or
authoritative.

```reportkit principle
title: Key concept — A quality check needs the right grain
content: |
  Definition: A trade record describes an execution. A quote supplies a bid or ask and its timing.

  Decision: Choose tests that match the data available. Crossed-quote checks need bid and ask observations.

  Takeaway: A passing trade fixture establishes trade checks. Quote quality needs its own fixture and contract.
```

The quality-loop figure shows this as a branch, not a straight pipeline. A contract sets the expectation and a test checks it; a passing test moves straight to publication. A failing test follows a separate, visually distinct exception path to an alert, and the alert forces an explicit decision to block, warn, or quarantine the affected data rather than a silent pass. That decision is what feeds back into the contract, so the next interval is checked against the same or a revised expectation instead of starting from nothing.

[[REPORTKIT-VISUAL:fig:sec06-quality-loop]]

## Data Quality and Data Observability

Data quality and data observability are related but distinct.

Data quality is prescriptive. It asks whether data satisfies known rules: primary keys should be unique, prices should be positive, required partitions should exist, and foreign keys should match dimensions.

Data observability is descriptive. It monitors the behavior and health of data, pipelines, and metadata over time. It catches unusual patterns even when no specific rule was written in advance.

Common observability signals include:

- freshness: whether data arrived and updated on time;
- volume: whether row counts, file counts, or event counts are within expected ranges;
- schema: whether columns, types, and nested structures changed;
- distribution: whether values shifted unexpectedly;
- lineage: which upstream systems and downstream consumers are affected;
- operational status: whether jobs, retries, runtimes, and resources behaved normally.

The difference matters. A table can pass every static test and still be suspicious if today's row count is 90 percent below normal. Conversely, an anomaly alert may be legitimate business activity rather than a data defect. Quality systems need both assertions and behavioral monitoring.

## Testing Data as Code

Data tests can run at many points:

- source checks before ingestion;
- schema checks during ingestion;
- transformation checks after each model;
- reconciliation checks against source systems;
- anomaly checks on trends and distributions;
- contract checks before publishing to consumers.

Common tests include row counts, null checks, uniqueness checks, accepted value checks, referential integrity checks, freshness checks, and custom business rules.

Treat these checks as code. They should be version-controlled, reviewed, run automatically, and tied to clear failure behavior. Some failures should block publication. Some should warn owners. Some should create incidents only if the affected dataset is business-critical.

Useful test categories include the following. The test-categories table shows how each category protects a different failure mode.

::: {#tbl:quality-test-categories}
Table: Data-quality test categories.

| Test type | Purpose | Example |
| --- | --- | --- |
| Schema test | Protect structure | column exists and has expected type |
| Constraint test | Protect basic validity | `price > 0` |
| Grain test | Protect row meaning | trade ID is unique |
| Relationship test | Protect joins | every fact row has a matching dimension key |
| Reconciliation test | Compare against source | loaded records match vendor delivery count |
| Freshness test | Protect timeliness | table updated within two hours |
| Distribution test | Detect unusual behavior | volume is within historical range |
| Business-rule test | Protect domain logic | cancelled orders should not contribute to recognized revenue |
:::

## Shift-Left Quality

Shift-left quality means moving checks earlier in the lifecycle. Instead of waiting for a production dashboard to reveal bad data, teams test source contracts, schemas, transformation logic, and representative datasets before changes are deployed.

Examples include:

- validating source schemas at the ingestion boundary;
- running dbt tests in continuous integration before merging model changes;
- testing transformation logic against small fixture datasets;
- checking that a pull request does not break downstream contracts;
- reviewing metric definition changes before dashboards update;
- validating API or event schema changes before producers deploy them.

Shift-left testing does not replace production monitoring. Some failures only appear with real volumes, real late data, real source behavior, and real operational timing. The point is to catch preventable failures earlier and reserve production alerts for issues that truly need operational response.

## Monitoring and Alerting

Tests are only useful if failures reach the right people with enough context. Alerts should explain:

- what failed;
- when it failed;
- what data is affected;
- which consumers may be impacted;
- whether the issue is new or recurring;
- where to find logs and ownership information.

Too many low-value alerts create alert fatigue. A mature system prioritizes alerts by business impact.

Good alerting design asks:

- Is this dataset business-critical?
- Is the failure actionable?
- Who owns the fix?
- Should downstream publication stop?
- Does the alert include enough context for triage?
- Is this a new failure or a recurring noisy check?

High-signal checks usually protect grain, freshness, volume, source reconciliation, schema compatibility, and critical business rules. Low-signal checks often encode brittle thresholds without domain context.

## Incident Management

Data incidents should be handled with the same seriousness as software incidents when they affect business-critical outputs. A good incident process includes detection, triage, mitigation, communication, resolution, and post-incident learning.

Post-incident reviews should ask:

- Why did the issue happen?
- Why was it not caught earlier?
- How long was incorrect data available?
- Which consumers were affected?
- What change would prevent recurrence?
- What documentation or ownership was missing?

## Quality Tooling Landscape

The quality-tooling table maps test and operational responsibilities to representative choices.

::: {#tbl:quality-tooling}
Table: Quality and reliability tooling categories.

| Tool category | Purpose | Examples |
| --- | --- | --- |
| Transformation tests | Run checks close to modeled data | dbt tests, custom SQL tests |
| Validation frameworks | Express richer expectations | Great Expectations, Soda, Deequ |
| Observability platforms | Monitor freshness, volume, schema, lineage, anomalies | Monte Carlo, Bigeye, Metaplane, Datadog |
| Orchestrator alerts | Track job failures and lateness | Airflow, Dagster, Prefect, cloud schedulers |
| Warehouse checks | Query data directly for assertions | SQL, stored procedures, scheduled queries |
| Incident tools | Route and manage response | PagerDuty, Slack, Jira, ServiceNow |
:::

Tooling does not create trust by itself. Trust comes from meaningful checks, clear ownership, good runbooks, and a habit of learning from incidents.

## Capstone Continuation: Operationalizing Trust {#sec06-reconciliation}

The quality gate starts with the raw delivery evidence and checks the
accepted and quarantined attempts, `curated_trades`, `fct_trades`, and
`fct_hourly_ohlcv` from a named input snapshot. A successful job status is
evidence the job ran. The gate checks what it produced.

The quality checks use the same project contract throughout:

- The source is Binance Spot `BTCUSDT` trade data, with logical key `(exchange_name, asset_symbol, source_trade_id)`.
- `event_timestamp` records when the trade happened; `ingested_at` records when the producer received the event and assigned its envelope. Both are timezone-aware UTC timestamps; durable file-write time is tracked as `landed_at` in the manifest.
- `event_date` and `event_hour` are event-time partitions. Late events may revise an older partition, so checks run over a documented lookback window and only finalize an hourly interval after the allowed-lateness period.
- `accepted_trade_attempts` can contain identical redeliveries and older revisions. `curated_trades`, logical staging, and `fct_trades` resolve to one current row per unique trade key. `fct_hourly_ohlcv` has one row per exchange, asset, and UTC hour. Compare its summed `trade_count` with fact row counts for matching hours.

One possible implementation:

1. Run dbt tests in continuous integration against a small DuckDB dataset before model changes are merged.
2. Add schema and grain tests to `stg_trades` and `fct_trades`.
3. Add business-rule tests: price and quantity should be positive, timestamps should be sane, and trade identifiers should be non-null.
4. Add OHLCV tests: high price should be greater than or equal to low, open, and close prices.
5. Add freshness checks for the distinct clocks: compare the latest manifest or table `landed_at` with the expected pipeline schedule, measure the gap between `ingested_at` and `event_timestamp` as source delay, and compare `event_timestamp` with a source heartbeat or an active-source expectation. A quiet exchange is not automatically an ingestion failure.
6. Add volume checks: compare current finalized UTC-hour trade counts with a documented historical baseline, allowing for market-activity changes and the initial warm-up period.

The reconciliation flow names the interval, snapshot, and grain at every
boundary. Separate identical redeliveries from superseded revisions. An old
and a corrected copy of one trade can produce the same key count while
carrying different prices or quantities, so compare the selected revision
and values as well.

[[REPORTKIT-VISUAL:fig:sec06-reconciliation-flow]]

7. Verify that accepted attempts plus quarantined attempts explain all received records. Reconcile canonical keys and revision values with the facts, then compare `SUM(trade_count)` with the fact count for the same snapshot, asset, and hours. A physically empty result can pass a null or uniqueness test because it contains no offending rows. It can pass reconciliation only if the input evidence explains the empty scope.
8. Retain the raw payload or its reference, receipt metadata, and a concrete error code for quarantined attempts. Partition by event time where known, or by receipt scope when an invalid record has no usable event timestamp.
9. Document owners, expected refresh times, the allowed-lateness and lookback policies, and failure response steps.
10. Publish or expose the curated models only after blocking checks pass; route warning-level anomalies to owners with enough context for investigation.

Avoid hardcoded thresholds without thought. A rule such as `price < 100000` may be sensible today and wrong later. Prefer thresholds tied to domain logic, source specifications, or historical distributions, with room for legitimate regime changes.

**Illustrative.** These dbt checks show schema, grain, and business-rule
assertions using dbt-utils test names. Implement the separate reconciliation
and freshness gates for the project. The local companion runs its own
DuckDB assertions without dbt.

::: {#lst:sec06-dbt-tests}
Listing: Core dbt tests for trade models.

```yaml
version: 2

models:
  - name: stg_trades
    description: One row per unique exchange trade.
    columns:
      - name: exchange_name
        tests: [not_null]
      - name: asset_symbol
        tests: [not_null]
      - name: source_trade_id
        tests: [not_null]
      - name: event_timestamp
        tests: [not_null]
      - name: price
        tests:
          - not_null
          - dbt_utils.expression_is_true:
              expression: "> 0"
      - name: quantity
        tests:
          - not_null
          - dbt_utils.expression_is_true:
              expression: "> 0"
    tests:
      - dbt_utils.unique_combination_of_columns:
          combination_of_columns:
            - exchange_name
            - asset_symbol
            - source_trade_id

  - name: fct_hourly_ohlcv
    columns:
      - name: hour_start_utc
        tests: [not_null]
      - name: low_price
        tests: [not_null]
      - name: high_price
        tests:
          - not_null
          - dbt_utils.expression_is_true:
              expression: ">= low_price"
      - name: trade_count
        tests:
          - not_null
          - dbt_utils.expression_is_true:
              expression: "> 0"
```
:::

Publish only after all blocking checks pass. Record the failed comparison,
snapshot, affected window, and owner when publication is withheld. For a
local demonstration on previously published output, run the
[Operational Control milestone](#sec09-failed-publication).

## Capstone Milestone Map

The milestone view is a swimlane because each stage has both a data boundary
and a control condition. It makes the handoff visible without repeating a dense
table of long prose cells.

[[REPORTKIT-VISUAL:fig:sec06-capstone-milestones]]

The completed capstone is therefore more than a set of tables. It is a reproducible path from a source event to a documented analytical result, with enough evidence to explain what arrived, what was accepted, what was delayed or quarantined, and which outputs consumers can trust.

**Common beginner mistakes.** Running tests only after publication, comparing
counts at incompatible grains, alerting without an owner, and silently
discarding quarantined records all turn quality checks into theatre.

## Checkpoint: Does the Interval Reconcile? {#sec06-checkpoint-reconciliation}

::: practice
Inspect the same finalized BTCUSDT hour `[10:00, 11:00)` UTC and captured
input scope `S17`. The delivery report shows 100,240 attempts, of which 15
were quarantined and 100,225 were accepted. Of the accepted attempts,
225 were identical redeliveries and none were superseded revisions. There
are 100,000 canonical keys and 100,000 fact rows for `S17`. The bar candidate
for that scope reports `trade_count = 99,940`.

1. **Predict.** Calculate two balances, one from delivery attempts to accepted and
   quarantined attempts, and one from accepted attempts to canonical keys.
2. **Inspect.** Decide whether to publish the candidate. Give the numerical discrepancy,
   two plausible causes, and a query or observation that would distinguish
   them. Name the scope and snapshot evidence you need.
3. **Explain.** Suppose both counts later agree, but one fact still has an older price
   for the same key. Name the comparison that detects it and one bar measure
   that could be wrong.

**Hint.** Compare the sum of bar trade counts with the fact row count. Keep
the asset, UTC interval, and snapshot fixed. Record your diagnosis before
reading the [worked answer](#sec06-reconciliation-solution).
:::

## Worked Solution: Hold the Short Bar {#sec06-reconciliation-solution}

Received attempts balance because `100,225 + 15 = 100,240`. Subtract
225 identical redeliveries from the accepted count to get 100,000 canonical
keys. There are no superseded revisions in this case.

```reportkit researchproblem
title: Illustrative example — A shortfall holds the hourly bar
content: |
  Given: Scope S17 has 100,000 fact rows. The candidate contains trade_count of 99,940.

  Trace: For the same asset, UTC interval, and snapshot, subtract the candidate count from the fact count.

  Result: The candidate is short by 60 trades. Hold publication and inspect the snapshot and filters.
```

For BTCUSDT over `[10:00, 11:00)` UTC, check the candidate's input version
and filter parameters against the `S17` run record. An older input can
explain a stale bar. If the version and scope agree, compare the fact keys
with the keys that survived aggregation. A cluster of missing events at the
hour boundary, for example, directs you to inspect the time predicate.

**Common wrong answer.** “Matching totals prove the published prices are
correct.” Join the fact with the canonical input on the composite trade key
in `S17` and compare the selected revision and price, using null-safe
equality if needed. A stale price can change the high, low, open, or close
without changing the trade count.

```reportkit redflag
title: Failure mode — A passing uniqueness test can hide an empty result
content: |
  Symptom: The candidate is empty and no duplicate keys are reported.

  Cause: A uniqueness test has no rows to compare after an incorrect filter or a failed load.

  Detection: Compare expected canonical and candidate counts for the same asset, interval, and snapshot.
```

## Quality and Reliability Checklist

Before publishing a production dataset, define:

- the intended consumers and use cases;
- the quality dimensions that matter most;
- the expected grain and primary keys;
- freshness expectations;
- source reconciliation requirements;
- schema compatibility rules;
- valid ranges and accepted values;
- anomaly detection signals;
- blocking versus warning failures;
- ownership and escalation paths;
- downstream impact when data is delayed or wrong;
- incident review and prevention process.

## Further Learning {#sec06-further-learning}

- dbt Labs documentation, ["About dbt tests"](https://docs.getdbt.com/docs/build/data-tests), *dbt Developer Hub*. Accessed 18 September 2026. Documents the generic and singular test types behind the `stg_trades` and `fct_hourly_ohlcv` YAML tests in the capstone listing above.
- dbt Labs documentation, ["About continuous integration jobs"](https://docs.getdbt.com/docs/deploy/continuous-integration), *dbt Developer Hub*. Accessed 18 September 2026. Describes the CI-triggered test run behind the Shift-Left Quality section's claim about running dbt tests before merging model changes.
- Great Expectations documentation, ["Core concepts"](https://docs.greatexpectations.io/docs/core/introduction/), *Great Expectations documentation*. Accessed 18 September 2026. Explains the expectation-suite model referenced in the Quality Tooling Landscape table's validation-framework row.
- ISO/IEC 25012:2008, ["Software engineering — Software product Quality Requirements and Evaluation (SQuaRE) — Data quality model"](https://www.iso.org/standard/35736.html), *International Organization for Standardization*. Accessed 18 September 2026. The formal standard behind the completeness, accuracy, consistency, and timeliness dimensions defined in the Dimensions of Data Quality table.
