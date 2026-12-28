# Checkpoint Answer Key

Try each checkpoint in the guide before opening its answer. For runnable
exercises, save your prediction and compare it with the trace, query plan,
or replay result. For diagnosis exercises, state the evidence you would
need to distinguish the plausible causes.

## Section 1 — Count Trades from Hourly Bars

`COUNT(*)` over the three hourly bars answers how many hours have a bar.
`SUM(trade_count)` over the same exchange, asset, and time range answers how
many trades contribute to those bars and returns 48. A trade fact represents
one canonical trade. A bar represents one exchange, asset, and UTC event
hour. Verify both measures against the facts. When the facts and bars agree,
correct the dashboard query or its semantic measure in serving. If the
stored counts disagree with the facts, the modeling owner repairs the bars
and the quality gate holds publication.

## Section 2 — Trace Delivery and Queue Recovery

| Simulated outcome | Sends of the same envelope | Durable raw attempts | Canonical keys |
|---|---:|---:|---:|
| First send fails before append, then retry succeeds | 2 | 1 | 1 |
| First send appends but its acknowledgement is lost, then retry succeeds | 2 | 2 | 1 |
| All attempts fail before append | 3 | 0 | 0 |

The producer resends `sim:BTCUSDT:42` unchanged. It waits one second and
then two seconds in the persistent failure scenario before the final attempt.
After exhaustion it reports the handoff as unresolved. Only the fake broker
knows that all three failures in this specific scenario occurred before append.
The curated key is `(exchange_name, asset_symbol, source_trade_id)`. The two
raw attempts in the acknowledgement-loss case remain available for accounting.

If the consumer crashes after writing the file, resume from the uncommitted
offset, reuse the file, record its manifest entry, and commit the offset.
If it crashes after recording the manifest, verify the file and manifest,
then commit. Both recoveries leave one published file for the batch and advance
the next offset from 0 to 1. A committed offset must always have durable
file and manifest evidence. The consumer and its manifest own prevention of
a duplicate file for the same offsets. Curated key resolution owns prevention
of a second logical trade. [Delivery trace](../labs/delivery_recovery.py)

**Backpressure.** The first ten seconds add `(10,000 − 1,000) × 10 = 90,000`
messages to the queue. At 16,000 messages per second of service and 10,000
of continued ingress, it drains at 6,000 per second and clears 15 seconds
later, at `t = 25 s`. Matching a continuing input rate of 10,000 per second
keeps the queue level steady.

## Section 3 — Predict the Rows and File Reads

| Predicate over `[02:00, 03:00)` UTC on 7 September 2026 | Matching trade IDs | Hive file pruning on the fixture |
|---|---|---|
| `event_timestamp` alone | 201 and 202 | No Hive `File Filters` entry |
| Same `event_timestamp` bounds plus date and hour keys | 201 and 202 | `event_hour = '02'`, `Scanning Files: 1/3` |
| `ingested_at` alone | 202 | No Hive `File Filters` entry |

Trade 201 happened at 02:14 UTC and arrived at 03:03 UTC. Its file is in
the 02 event-hour directory. The event-time query includes it and the
receipt-time query excludes it. DuckDB may also push timestamp predicates
into Parquet row-group statistics. That optimization is separate from
eliminating whole Hive partitions using directory values. [Query plan lab](../labs/partition_pruning.py)

## Section 4 — Diagnose a Shortened Lookback

1. The three-day scope begins at 13:00 UTC on 5 September and contains
   the trade's 10:50 event time on 7 September. The shorter scope begins
   at 12:30 UTC on 8 September and excludes it, even though the curated
   revision was present by 12:00. Run an explicit repair of 7 September
   `[10:00, 11:00)` against the intended input snapshot.
2. Before the correction, `(open, high, low, close, quantity, count)` is
   `(100, 110, 100, 110, 3, 2)`. After the correction it is
   `(100, 100, 90, 90, 3, 2)`. Compare the fact's selected revision and price
   with the canonical row for the same key in the same input snapshot.
   Uniqueness and equal counts cannot distinguish the prices.
3. At 10:30 and 11:14:59.999999 the hour is provisional. At 11:15 and 11:16
   it is eligible to finalize. The 11:00 trade belongs to `[11:00, 12:00)`.
   Publication still depends on the quality gate.

## Section 5 — Should This Failure Retry?

1. The interval is `[04:00, 05:00)` UTC on 7 September. The first retry is
   eligible at 05:05 and may start later given scheduler capacity. A
   successful capture supplies the snapshot for staging and validation.
2. Duplicate logical keys in the staged facts are a deterministic failure
   for this input. Fail the gate on its first attempt and withhold the new
   hourly bar from consumers. Notify the owning data-model or platform team.
   Include the run interval and snapshot identifier plus the offending keys
   or the uniqueness-test result. Use the previous committed version or a
   visible unavailable/stale state according to the serving contract.
3. Capture has one initial attempt plus two retries. Once the attempts are
   exhausted, the current interval remains blocked. A later scheduled run
   owns a different UTC interval. Repair and rerun the original interval
   with the same code and an explicit input scope.

## Section 6 — Does the Interval Reconcile?

1. `100,225 + 15 = 100,240` accounts for deliveries.
   `100,225 − 225 = 100,000` accounts for canonical keys because there
   are no additional superseded revisions in this prompt.
2. Hold publication. For snapshot `S17`, count facts and sum bar trade counts
   for BTCUSDT in the same `[10:00, 11:00)` UTC interval. The candidate falls
   short by 60. A stale input snapshot or a faulty transformation filter
   could cause the shortfall. Compare the candidate's actual input version
   and parameter values with the run record. If the version and scope agree,
   compare the exact keys selected by the aggregation query with the facts
   and inspect the missing rows for a common predicate or hour boundary.
3. Join the fact and canonical input on the composite key in `S17` and
   compare the selected revision and price (with null-safe equality if the
   model permits nulls). An older price can affect the high, low, open, or
   close depending on its position and value. Total event count stays equal.

## Section 7 — Is This Change Backward-Compatible?

It breaks both the field name and the meaning of its values. An unchanged
`SUM(quantity)` fails once the old field is removed. A consumer that changes
only the field name reports 200,000,000 BTC for 2 BTC of source quantity if
it keeps the old label. A unit-aware consumer divides satoshis by
100,000,000 and reports 2 BTC. This is a breaking version. Notify the owner
before deployment, provide a migration window with a v1 or dual-field
projection, test the migrated consumer and units, and retire the old field
only after consumers have switched.

## Section 8 — Where Did Freshness Stop?

Compare the latest committed final bar against the latest extract bar for
the same exchange, asset, and filters. In case A the 14:00 bar is in the
published table but the extract last refreshed at 11:20, so start with the
BI refresh owner. In case B both the table and the extract show 10:00, the
15:17 run was blocked waiting for input, and the last raw landing was 10:58.
Start with the ingestion owner. Compare the upstream event or heartbeat and
the last consumer offset or landing manifest to distinguish a source outage
from a stopped consumer. Keep the stale-data status visible and hold
publication until the inputs and gate recover.

### Choose a Stack Under Constraints

A costs `$7.20 / 6 = $1.20` per successful interval. B costs
`$8.00 / 10 = $0.80`. Choose B under the stated `$1.00` ceiling and
60-minute target. It also published ten of ten observed intervals versus six
of ten for A. The total includes retries and failed attempts. A ten-interval
sample supports a design trial. Measure latency, misses, and total cost again
on a representative workload before offering a service guarantee.

## Section 9 — Check Your Capstone Evidence

A clean run accounts for 49 accepted attempts, 48 unique curated trades
and facts, and three hourly bars. Their summed `trade_count` is 48. A
same-input replay preserves those counts and the same selected revisions
and bar measures. A short correction replay updates the in-scope trade and
reports the older correction for a bounded repair. Repeating that repair
keeps one fact per key. An injected empty candidate or interruption before
commit leaves the prior successful model visible and reports the failed run.
A convincing evidence bundle identifies the input interval, snapshot,
selected key or revision, before/after measures, and publish decision. The
point-in-time and scoped sequence labs have their own expected results.
[Companion commands](../README.md) · [Optional finance labs](../finance/README.md)
