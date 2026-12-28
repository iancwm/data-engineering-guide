# Section 9 - A Learning Path and Project Roadmap

Build the same BTCUSDT pipeline in six milestones. Each milestone asks you
to explain a decision and produce evidence someone else can check. The
seventh milestone offers one optional specialization after the core path.

[[REPORTKIT-VISUAL:fig:sec09-learning-roadmap]]

## Milestone 1: Foundation {#sec09-foundation}

**Do.** Revisit the [opening grain checkpoint](#sec01-checkpoint-grain)
and the [worked grain example](#sec04-grain). Write the grain and key for
`accepted_trade_attempts`, `curated_trades`, `fct_trades`, and
`fct_hourly_ohlcv`. Describe how a file in raw landing, the job that reads
it, and the published hourly data product differ. Distinguish the source's
event time from receipt time and durable landing time.

**Check.** Predict why `COUNT(*)` over hourly bars and `SUM(trade_count)`
answer different questions. Record both counts after Milestone 2. In
Milestone 3, explain how a late correction can change volume or price
without changing either count.

## Milestone 2: Local Pipeline {#sec09-local-pipeline}

**Runnable with adaptation.** From the content repository root, set up the companion environment
using the pinned DuckDB version. Reuse the environment if you have already
run the quick start. On success, the default run replaces the modeled
DuckDB database under `companion/output/`. Raw snapshots and run reports
remain available there.

::: {#lst:sec09-clean-run}
Listing: Install and run the clean local example.

```bash
python3 -m venv companion/.venv
companion/.venv/bin/python -m pip install duckdb==1.1.3
companion/.venv/bin/python companion/scripts/run_all.py
```
:::

**Check.** Record 49 received attempts, 49 accepted attempts, zero
quarantined attempts, one redelivery, 48 current curated trades, 48
modeled facts, and three UTC hourly bars whose trade counts sum to 48.
Use the [lost-acknowledgement checkpoint](#sec02-checkpoint-delivery) to
explain why the redelivery survives in the attempt layers and appears just
once among current trades. The companion's model step materializes
`fct_trades` from the canonical trade rows in place of a separate local
`stg_trades` table.

```reportkit decisionpoint
title: Check yourself — Explain the clean run from its transcript
content: |
  Question: The clean run reports 49 accepted attempts, 48 trade facts, and three hourly bars.

  Predict: Which count should equal the sum of the three bar trade counts?

  Answer: 48. Each bar groups trade facts. Save the transcript and explain how the row meaning changes at each stage.
```

## Milestone 3: Reliable Models {#sec09-replay}

**Predict.** Read the [lookback checkpoint](#sec04-checkpoint-lookback).
A same-input run should preserve keys, revisions, measures, and counts.
The UTC run interval is `[04:00, 05:00)` on 7 September 2026. The default
lookback is three days. With 30 minutes, the affected window begins at
03:30. Event-time progress is 05:15. With a 15-minute grace, the
04:00 hour becomes eligible for finalization at that boundary. Publication
still depends on quality checks.

**Runnable with adaptation.** Keep these commands in the same shell, from the content repository
root. The first replay invocation initializes a disposable persistent
output directory. The next two invocations reuse its DuckDB state.

::: {#lst:sec09-replay}
Listing: Reuse the same input and state under two lookbacks.

```bash
mkdir -p companion/output
run_dir=$(mktemp -d companion/output/replay.XXXXXX)
run_replay() {
    companion/.venv/bin/python companion/scripts/run_all.py \
        --replay --output-dir "$run_dir" "$@"
}
run_replay
run_replay
run_replay --lookback-minutes 30
```
:::

**Runnable with adaptation.** After each run, compare the 48 facts and three bars, including the
trade and bar measures. Use the same read-only inspection function after
the correction and after the blocked run.

::: {#lst:sec09-inspect-publication}
Listing: Check modeled revisions and measures in the persistent database.

```bash
inspect_run() {
    companion/.venv/bin/python - "$run_dir/curated.duckdb" <<'PY'
import sys
import duckdb

with duckdb.connect(sys.argv[1], read_only=True) as con:
    con.execute("SET TimeZone = 'UTC'")
    con.sql("""
        SELECT source_trade_id, revision, price, quantity
        FROM fct_trades WHERE source_trade_id IN (100005, 100047)
        ORDER BY source_trade_id
    """).show()
    con.sql("""
        SELECT hour_start_utc, trade_count, total_quantity,
               high_price, is_final
        FROM fct_hourly_ohlcv ORDER BY hour_start_utc
    """).show()
    con.sql("SELECT count(*) AS facts FROM fct_trades").show()
PY
}
inspect_run
```
:::

Predict which corrections the narrow replay can apply. The fixture gives
trade 100047 in the 04:00 hour a quantity of
0.0129 BTC instead of 0.0029 BTC. Trade 100005 in the 02:00 hour has a
corrected price of 62010.25 USDT per BTC followed by a resend of the older
revision.

**Runnable with adaptation.** Reuse the replay and inspection functions to
capture the narrow result before explicitly backfilling the older hour.

::: {#lst:sec09-backfill}
Listing: Apply the narrow correction and backfill the deferred hour.

```bash
run_replay --corrections --lookback-minutes 30
inspect_run
run_replay --corrections \
    --start 2026-09-07T02:00:00Z --end 2026-09-07T03:00:00Z \
    --lookback-minutes 0
inspect_run
```
:::

**Artifact.** Save the two UTC windows, selected revisions, the change in
04:00 total quantity, and the 02:00 high after the backfill. Give one reason
the portfolio should keep the list of deferred corrections. The structured
run reports are in `runs.jsonl` in your replay directory. Include a
prediction and an observation for the corrected measures. The trade count
should stay 48. The [window finalization example](#sec04-window-finalization)
explains why a finalized bar can still receive an explicitly published
correction.

## Milestone 4: Operational Control {#sec09-failed-publication}

**Runnable with adaptation.** With the same shell and output directory,
force the model's candidate input to be empty while the accepted input
snapshot still contains trades. Predict the validation decision using the
[reconciliation checkpoint](#sec06-checkpoint-reconciliation).

::: {#lst:sec09-failed-publication}
Listing: Force a publication gate to block an invalid candidate.

```bash
run_replay --corrections --inject-failure empty-candidate
```
:::

**Check.** Expect a nonzero exit and a report that publication was blocked.
Run `inspect_run` again. It should still show the last
successful 48 facts, three bars, and corrected measures. This injection
tests the boundary the model actually reads and the continued visibility of
the previous publication.

**Artifact.** Keep the run interval, snapshot identifier, validation outcome,
and before/after evidence. Write one runbook step for the owner. Use the
[retry checkpoint](#sec05-checkpoint-retries) to explain why replaying the
same broken candidate unchanged would spend the retry budget without
resolving the issue.

## Milestone 5: Consumer Contract {#sec09-consumer-contract}

**Do.** Starting from `companion/contracts/curated_trades.yml` and the
[curated-trades contract example](#sec07-data-contracts), write
`contracts/fct_hourly_ohlcv.yml` in your project. Include an owner, grain
(exchange, asset, and UTC hour start), units, finalization rule, freshness
target, and a compatibility policy. State what a dashboard should
continue to display if the next publication is blocked.

**Check.** Apply your policy to renaming `trade_count` to `n_trades`.
Name the consumers that need notice, propose a migration window, and write
the test that proves both field names represent the same quantity. Use
the [schema compatibility checkpoint](#sec07-schema-compatibility) to check
that your plan covers both naming and meaning.

## Milestone 6: Portfolio Evidence {#sec09-capstone-evidence}

The architecture diagram follows the capstone from deliveries through the
publication gate. Its failure path keeps the last published data visible
to consumers.

[[REPORTKIT-VISUAL:fig:sec09-capstone-architecture]]

::: practice
**Cumulative checkpoint.** Submit a short README and one evidence bundle
for the same BTCUSDT fixture. Include four items.

1. **Grain.** Show the query that returns three bars and 48 trades from
   the hourly table. Explain why counting bar rows is the wrong trade
   measure.
2. **Correction.** Show which measure changed in each affected hour, which
   revision was selected, and what stayed unchanged. Record the UTC scope
   and the snapshot from the run report.
3. **Failure.** Show the blocked run and that the published facts and bars
   remain at the last successful revision. Record the owner and the next
   diagnostic step.
4. **Consumer response.** Draft one dashboard status message. Include the
   last finalized hour displayed, whether the current update was blocked,
   and where to find the next update. Explain how you would distinguish
   this situation from a stale BI extract.

For each item, include the decision and the observed result that verifies
it. Use the [stale-dashboard checkpoint](#sec08-stale-dashboard) to check
your consumer response. Have a reader reproduce one query or compare one
before/after result using your evidence alone.
:::

## Transfer Exercise: Repair a Retail Orders Dashboard {#sec09-retail-transfer}

At 09:30 UTC on 8 September, the dashboard consumer asks whether yesterday's
order total has changed. The retail producer sends a full replacement record
for each revision. Every revision keeps the original `ordered_at`. The
dashboard promises one row per UTC order day, with the count of distinct
confirmed orders and the sum of their latest amounts in USD. The on-call
engineer can replay a day from its retained deliveries. This four-delivery
sample contains only confirmed orders. All times are UTC.

::: {#tbl:sec09-retail-deliveries}
Table: Sample order deliveries for 7 September.

| Order / revision | Ordered on 7 Sep | Received | Amount (USD) |
| --- | --- | --- | ---: |
| A104 / 1 | 14:10 | 7 Sep 14:11 | 40 |
| A104 / 1 | 14:10 | 7 Sep 14:13 | 40 |
| B105 / 1 | 14:50 | 7 Sep 14:51 | 60 |
| A104 / 2 | 14:10 | 8 Sep 09:00 | 35 |
:::

The routine job looks only at orders from 8 September. At production scale,
one UTC order day holds one million deliveries at an average of 1 kB each.

```reportkit assumption
title: Practitioner's note — Price the scan before choosing a repair
content: |
  Field rule: Estimate bytes from eligible partitions, then multiply by the scan rate. Use decimal units, $0.80 per GB, and a $5 repair budget.

  Trade-off: Pruning can confine a replay to one order day. A full refresh reads 30 days. Compare scan charges under the same replay rules.

  Revisit when: Recalculate if pruning fails or the correction reaches more than one order day.
```

::: practice
Use the [five diagnostic questions](#sec01-five-questions) to describe
the raw, current-order, and served grains. Identify the clock and key
that determine where the replacement belongs, what the dashboard was
promised, and who acts on a late correction.

Predict the 7 September order count and amount before and after the
correction. Account for the duplicate and the superseded revision. Estimate
the scan volume and cost for the targeted replay and the full refresh.
Choose a repair that meets the budget. Explain what the on-call engineer
should verify before telling the dashboard consumer that the day is repaired.
Then compare your answer with the [worked solution](#sec09-retail-transfer-solution).
:::

## Worked Solution: Repair the Order Day {#sec09-retail-transfer-solution}

**Grain and key.** Raw has four delivery attempts. The current table has
one row per `order_id`, choosing the highest revision. The second delivery
of A104 revision 1 repeats the `(order_id, revision)` and payload. Treat it
as one revision while retaining both attempts. Revision 2 supersedes
revision 1. The current table then has A104 at $35 and B105 at $60.

**Clock and contract.** Receipt time explains why the repair is needed on
8 September. Order time places the replacement on 7 September. The served
row stays at two confirmed orders and changes from $100 to $95. From this
sample, four delivery attempts account for one repeated delivery, one
superseded revision, and two current orders. The count alone would miss
the changed amount.

**Owner and cost.** The on-call engineer replays the 7 September partition.
One million times 1 kB gives 1 GB, or $0.80. Thirty days give 30 GB, or $24.
Verify that the new daily row matches the sum for two distinct orders at
their latest revisions. A repeat against the same input should still
produce two and $95. After publication, the consumer can refresh the
dashboard and confirm that the revised figure appears on 7 September.
Escalate to the producer if revision ordering or payload identity violates
the source contract.

## Milestone 7: Optional Specialization {#sec09-specialization}

Choose one project extension after completing the generalist path.

- **Batch analytics.** Add a rolling measure to `fct_hourly_ohlcv` and
  check its boundary with a dashboard or saved query.
- **Streaming.** Replace the fixture read with a local broker and trace a
  redelivery through the [delivery checkpoint](#sec02-checkpoint-delivery).
- **Platform.** Run the workflow in an orchestrator with real schedules
  and retries. Show the UTC data interval in its run history.
- **Reliability and quality.** Add an alert for a failed reconciliation
  and attach the replay decision to the runbook.
- **ML data.** Build a point-in-time feature table and show that labels
  from the next open period cannot enter its decision-time feature rows.
  Use versioned input when a calculation needs correction history.
- **Finance or quant data.** Run the offline labs in
  `companion/finance/README.md`. Record each historical decision's input
  revisions and the evidence of a feed gap and recovery.

**Finance checkpoint.** Run the two lab commands below from the content
repository root. In the point-in-time case compare the correct D1 result
with the wrong latest-value result shipped in the lab. Name the availability
boundary that disqualifies the later revision. For the sequence case,
predict which scope stays incomplete without the repair. Read
`test_missing_repair_leaves_affected_scope_incomplete` in the feed tests
to compare your prediction with a trace generated from the fixture with
the repair removed. The [point-in-time selection example](#sec04-point-in-time)
explains the historical decision rule.

**Runnable with adaptation.** Use the companion environment from the local
pipeline milestone.

::: {#lst:sec09-finance}
Listing: Compare the point-in-time and feed-recovery traces.

```bash
py=companion/.venv/bin/python
"$py" companion/finance/scripts/run_pit_case.py
"$py" companion/finance/scripts/check_feed_sequence.py
"$py" -m unittest discover -s companion/finance/tests -v
```
:::

## Further Learning {#sec09-further-learning}

- GitHub Docs. [“About READMEs.”](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes) *GitHub Docs*. Accessed 18 September 2026. A guide to documenting scope and how to run the project.
- Martin, Donne. [“The System Design Primer.”](https://github.com/donnemartin/system-design-primer) *GitHub repository*. Accessed 18 September 2026. A study guide to the scalability and trade-off discussions behind the optional projects.
- Google. [“Postmortem Culture: Learning from Failure.”](https://sre.google/sre-book/postmortem-culture/) *Site Reliability Engineering*. Accessed 18 September 2026. A model for the incident write-up behind a runbook update.
- Awesome Data. [“Awesome Public Datasets.”](https://github.com/awesomedata/awesome-public-datasets) *GitHub repository*. Accessed 18 September 2026. A source of datasets for a follow-up project.
