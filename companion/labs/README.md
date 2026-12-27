# Delivery and partition-pruning labs

Run these commands from the repository root after setting up the
[companion environment](../README.md#running-it). The labs use synthetic
data and require no credentials or services.

## Delivery and queue recovery

```bash
companion/.venv/bin/python companion/labs/delivery_recovery.py
```

Predict the send count, durable broker deliveries, and curated trade keys
before reading the trace. The first case fails before append and then
succeeds. The second loses the acknowledgement after append and then sends
the same pending envelope. The third stops after three failed sends.

| Synthetic outcome | Sends | Raw delivery attempts | Curated keys |
| --- | ---: | ---: | ---: |
| Timeout before append, then acknowledged | 2 | 1 | 1 |
| Acknowledgement lost after append, then acknowledged | 2 | 2 | 1 |
| Every send fails before append | 3 | 0 | 0 |

Each retry uses the identical pending envelope. The fake broker appends
independently for each send that reaches it. A real producer observes
only whether the send is acknowledged and must report an unresolved
handoff when its retry budget expires. The lab models durable file,
manifest, and offset state separately in memory. A consumer restart sees
the same durable state, verifies the existing file, completes the
manifest step if necessary, and commits the offset last. Production
recovery also needs durable storage, transport-specific handling, and
source replay or persisted pending sends.

## Hive partition pruning

```bash
companion/.venv/bin/python companion/labs/partition_pruning.py --plans
```

DuckDB 1.1.3 writes a temporary Parquet file in each of three Hive hour
directories. The 02:00 hour contains trade 201, which arrives at 03:03 UTC,
and trade 202, which arrives in its event hour. The lab selects
`[02:00, 03:00)` with event time alone, event time and matching Hive keys,
and receipt time alone.

| Predicate | Trade IDs | Hive file pruning |
| --- | --- | --- |
| Event timestamp | 201, 202 | No `File Filters` |
| Event timestamp with `event_date` and `event_hour` | 201, 202 | `Scanning Files: 1/3` |
| Receipt timestamp | 202 | No `File Filters` |

A plan without `File Filters` can still use Parquet statistics to skip
files or row groups. The lab prints all three plans with `--plans` and
removes its temporary files after the run. It leaves the main companion
fixture and outputs in place.
