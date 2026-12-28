# Offline companion

Run the guide's trade pipeline with synthetic data, Python 3.11+ and DuckDB
1.1.3. It needs no credentials, live feeds, Kafka, Airflow, or cloud storage.

## Quick start

From the content repository root:

```bash
python3 -m venv companion/.venv
companion/.venv/bin/python -m pip install duckdb==1.1.3
companion/.venv/bin/python companion/scripts/run_all.py
```

The clean command builds a fresh database and replaces
`companion/output/curated.duckdb` when the build succeeds. It retains the
raw snapshots and run reports. Use `--output-dir` to keep the demonstration
in a separate directory.

| Stage | One row represents | Baseline |
| --- | --- | ---: |
| Raw landing and delivery manifest | An observed delivery attempt with a stable attempt ID | 49 |
| `accepted_trade_attempts` | A validated and normalized attempt, including redelivery | 49 |
| `curated_trades` | The current valid revision of one exchange, asset, and trade ID | 48 |
| `fct_trades` | A modeled trade at the same grain as the logical `stg_trades` | 48 |
| `fct_hourly_ohlcv` | A UTC event-hour bar for one exchange and asset | 3 |

The bars' `trade_count` values sum to 48. One repeated delivery counts twice
at the raw and accepted stages and once at trade grain. The baseline
fixture has zero quarantined attempts.

## Replay and backfill

Keep these commands in the same shell. The first persistent run opens or
initializes the database. The next two reuse it.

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

The default UTC run is `[04:00, 05:00)` on 7 September 2026 with a
three-day lookback. The narrower run refreshes `[03:30, 05:00)`. Both
preserve the 48 facts, three bars, and their measures on identical input.
The narrow run selects 24 trades and recomputes bars from all 32 facts in
the two affected hours, including the retained facts before 03:30.

Add the synthetic correction batch and repair any deferred interval:

```bash
run_replay --corrections --lookback-minutes 30
run_replay --corrections \
    --start 2026-09-07T02:00:00Z --end 2026-09-07T03:00:00Z \
    --lookback-minutes 0
```

The first command applies revision 2 of trade `100047`, raising its quantity
from `0.0029` to `0.0129` BTC and the 04:00 bar's total quantity from
`0.0330` to `0.0430` BTC. The 02:00 correction for trade `100005` appears in
`deferred_revisions` until the backfill applies it and raises the bar's high
to `62010.25` USDT per BTC. The later retransmission of revision 1 cannot
displace revision 2. Row counts remain 48 facts and three bars. Keep using
`--corrections` with this persistent database so each snapshot includes the
attempts already accepted. On a separate baseline database the default
three-day lookback applies both corrections in one run.

### Time policy and publication

`event_timestamp` comes from the source event. `ingested_at` is the
simulated producer receipt time, and `landed_at` is the fixture's simulated
durable landing time. The original fixture has no receipt timestamps, so
the runner assigns them in observed arrival order. The correction batch
provides explicit UTC receipts. These simulated clocks are independent
of the time the local command runs.

The runner takes an explicit event-time progress mark `P` using
`--progress` and a grace period `L` using `--grace-minutes`. Defaults are
05:15 UTC and 15 minutes. An hour is eligible at `P >= hour_end + L`. At
10:30 or 11:14:59.999999 an hour that ends at 11:00 is provisional. At
11:15 it is eligible. An event at exactly 11:00 belongs to the next hour.
An engine whose watermark already incorporates the same grace compares
that watermark directly to the window end. The maximum observed event
timestamp does not prove completeness.

The database transaction covers scoped fact replacement, complete affected
bar replacement, eligibility updates for all bars, the intake tables, and the
committed snapshot pointer. Eligibility can advance for an untouched bar
without changing its measures. The quality gate must still pass before the
new database state becomes visible. After a failure, readers can reopen the
last successful output. A local SQLite writer lock allows one companion
process and one DuckDB writer per output directory. Closing the process
releases the lock. Use separate output directories for separate writers.
Cross-process queries should open the database between companion runs.

### Audit a successful or failed run

`raw/<snapshot_id>/attempts.parquet` captures the original payload and
recorded UTC clocks of every attempt. `manifest.jsonl` in that snapshot points
to each attempted delivery by source fixture, line, and attempt ID. The
attempt ID is a source-content digest plus line number. An envelope ID
identifies normalized trade payload and revision, so retries of the same
envelope share an ID but have separate attempt IDs. A logical trade uses
`(exchange_name, asset_symbol, source_trade_id)`. The baseline fixtures
imply revision 1. A synthetic correction supplies a higher explicit revision.
For identical copies of a revision, the earliest receipt and then attempt
ID pick the retained audit reference. Conflicting values at the same rank
require review. This fixture's contract rejects changes to event time for a
known trade. If a production feed allows them, repair both hours instead.

`runs.jsonl` records every recognized run, its input snapshot, interval,
lookback, progress, comparison counts, and publication decision. Received,
accepted, quarantined, identical-redelivery, and superseded-revision totals
describe the complete input snapshot. Scoped canonical and fact counts
describe the event-time refresh. Affected-hour counts compare the bars'
`sum(trade_count)` with the complete modeled membership of those hours.
A candidate can have the correct key count and stale values. The gate
compares keys, revision, event time, price, and quantity as well. A source
scope with zero expected trades can legitimately produce zero facts.
Quarantined rows stay accessible by attempt ID and their validation reason
in the report, with the payload in the raw snapshot. Conflicts and invalid
records block publication.

After the correction and backfill, inject a candidate failure in the same
persistent directory:

```bash
run_replay --corrections --inject-failure empty-candidate
```

Expect exit status 1 and disposition `blocked`: the snapshot has scoped
canonical rows and the candidate has none. `--inject-failure before-commit`
exercises rollback after candidate tables have been written inside the
transaction. Inspect the previous successful publication between runs:

```bash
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
        SELECT hour_start_utc, trade_count, high_price, total_quantity, is_final
        FROM fct_hourly_ohlcv ORDER BY hour_start_utc
    """).show()
PY
```

## Labs, checkpoints, and verification

- [Checkpoint answer key](exercises/README.md)
- [Delivery and recovery lab](labs/delivery_recovery.py). Run
  `companion/.venv/bin/python companion/labs/delivery_recovery.py`.
- [Hive partition pruning lab](labs/partition_pruning.py). Run
  `companion/.venv/bin/python companion/labs/partition_pruning.py --plans`.
  This lab generates its own three file partitions for the query-planning
  exercise.

Run the core regression suite, including the actual SQL extracted from the
transformation listings, from the content repository root:

```bash
companion/.venv/bin/python -m unittest discover -s companion/scripts -p 'test_*.py' -v
```

The [optional finance labs](finance/README.md) cover historical availability
and scoped feed-sequence repair. The BTCUSDT companion represents a current
analytical view. The finance replay uses the versions that were available
when each historical decision was made.

```bash
companion/.venv/bin/python companion/finance/scripts/run_pit_case.py
companion/.venv/bin/python companion/finance/scripts/check_feed_sequence.py
companion/.venv/bin/python -m unittest discover -s companion/finance/tests -v
```
