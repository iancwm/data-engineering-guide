# Section 2 - Data Ingestion

Data ingestion is the on-ramp of the data lifecycle. It is the process of extracting data from source systems and moving it into a staging area, data lake, warehouse, lakehouse, or message broker. Its primary goals are fidelity, reliability, and controlled impact: move data from source to destination without losing it, corrupting it, duplicating it unexpectedly, or overwhelming either side.

Ingestion is often treated as a simple plumbing problem, but it is really a distributed systems problem. Source systems fail, networks partition, APIs throttle requests, schemas change, files arrive late, and destinations become unavailable. A good ingestion design makes these realities explicit and defines what the system should do when they happen.

For someone with coding proficiency and AI assistance, the most important skill is not memorizing connector syntax. It is knowing what constraints to specify: latency, volume, ordering, replayability, idempotency, delivery semantics, schema handling, security, and operational ownership.

## Extraction Methods

The extraction-methods table compares the main ways a pipeline obtains source data.

Common ingestion methods include:

- full extracts, where the entire dataset is copied each time;
- incremental extracts, where only new or changed records are copied;
- change data capture, where database changes are captured from logs;
- event ingestion, where systems publish events into a stream;
- file ingestion, where data arrives in object storage or file transfer locations;
- API ingestion, where data is pulled from service endpoints.

::: {#tbl:extraction-methods}
Table: Extraction methods, strengths, and weaknesses.

| Method | Strengths | Weaknesses |
| --- | --- | --- |
| Full extract | Simple and easy to reason about | Expensive for large data; can overwrite history |
| Incremental extract | Efficient for growing datasets | Needs reliable change tracking |
| Change data capture | Captures inserts, updates, deletes | Operationally complex; source-specific |
| Event ingestion | Near real-time and scalable | Requires event design and duplicate handling |
| File ingestion | Simple interface between systems | Files may be late, malformed, or duplicated |
| API ingestion | Works with SaaS and external services | Rate limits, pagination, auth, schema drift |
:::

## Batch and Streaming Ingestion

The first design choice is usually whether the data should move in batches or continuously.

Batch ingestion reads data in bounded chunks at scheduled intervals, such as every hour or every day. It optimizes for throughput, cost, simplicity, and reproducibility. Batch jobs can group network calls, compress outputs, write efficient files, and rerun historical periods. The trade-off is latency: the data is stale between runs.

Streaming ingestion moves data continuously, either record by record or in micro-batches. It optimizes for freshness and event-driven use cases, such as fraud monitoring, market data, telemetry, personalization, and operational alerts. The trade-off is higher complexity. Streaming systems must handle long-running processes, network interruptions, duplicate events, out-of-order arrival, state management, and continuous compute cost. The batch-versus-streaming table maps common requirements to a proportionate fit.

::: {#tbl:batch-streaming-ingestion}
Table: Ingestion requirements and proportionate processing models.

| Requirement | Better fit | Reason |
| --- | --- | --- |
| Daily reporting | Batch | Cheaper, simpler, easier to reconcile |
| Intraday dashboard refresh | Frequent batch or micro-batch | Fresh enough without full streaming complexity |
| Fraud detection or alerting | Streaming | Decisions depend on low latency |
| Large historical reprocessing | Batch | Bounded data is easier to replay and audit |
| IoT telemetry or market ticks | Streaming | High-frequency events arrive continuously |
:::

## Delivery Semantics {#sec02-delivery-semantics}

When data moves across systems, failures are normal. Delivery semantics describe what happens when a message, record, or file is sent but the sender does not know whether the receiver processed it successfully. The delivery-semantics table makes the main loss, duplication, and complexity trade-offs explicit.

::: {#tbl:delivery-semantics}
Table: Delivery semantics, risks, and typical uses.

| Semantic | Meaning | Main risk | Typical use |
| --- | --- | --- | --- |
| At-most-once | The receiver can observe zero or one delivery | Data loss | Low-value telemetry where loss is acceptable |
| At-least-once | Under the stated recovery assumptions, each accepted message is delivered one or more times | Duplicates | Systems that retain or recover unresolved sends |
| Exactly-once effect | Retries leave one committed logical result | Coordination across state and side effects | A defined transaction or deduplication boundary |
:::

"Exactly once" needs careful interpretation. True exactly-once delivery across heterogeneous systems is rarely something to assume. In practice, reliable systems usually combine at-least-once delivery with idempotent writes, transactional commits, deterministic keys, and offset tracking. The goal is not magic; it is making retries safe.

The broker assigns a distinct offset
to each append in the local lab. Both deliveries remain visible in the raw
landing. The curated write uses the trade key to produce one logical
result. The [delivery and queue checkpoint](#sec02-checkpoint-delivery)
compares this case with a failure before append.

[[REPORTKIT-VISUAL:fig:sec02-delivery-retry-dedup]]

```reportkit redflag
title: Failure mode — A retry can append twice
content: |
  Symptom: One producer envelope appears at two broker offsets.

  Cause: The broker appended the first attempt but its acknowledgement failed to reach the producer.

  Detection: Compare envelope identities across attempts, then verify that the curated trade key resolves to one row.
```

## Idempotency {#sec02-idempotency}

An ingestion process is idempotent if running it multiple times with the same input produces the same final result. Idempotency matters because pipelines fail, retries happen, and backfills are common.

For example, if a job loads the same file twice and doubles the number of rows, it is not idempotent. Better approaches include unique file identifiers, load manifests, primary keys, merge logic, deterministic output paths, and partition replacement.

Common patterns include:

- In batch ingestion, overwrite a complete partition only after the replacement data is ready.
- In database ingestion, upsert by a stable primary key or business key.
- In file ingestion, record processed file names, sizes, checksums, and arrival timestamps in a manifest.
- In event ingestion, store source event identifiers and deduplicate within an appropriate time window.
- In lakehouse ingestion, use table formats that support transactions and merge operations.

Idempotency should be designed deliberately. It is difficult to bolt on after a pipeline already produces duplicates.

```reportkit assumption
title: Practitioner's note — Let freshness set the cadence
content: |
  Field rule: Start with the simplest schedule that meets the consumer's deadline.

  Trade-off: A five-minute batch may meet the target with less operational overhead than streaming.

  Revisit when: Choose a shorter cadence when a real downstream decision needs it.
```

## Backpressure and Flow Control {#sec02-backpressure}

Backpressure is feedback that limits upstream work when downstream capacity is insufficient. A durable broker can absorb a temporary mismatch while its retention and capacity last. Suppose a market feed emits 10,000 messages per second. The consumer processes 1,000 per second for the first 10 seconds, then scales to 16,000 per second while ingress continues at 10,000 per second.

A robust design can respond in several ways:

- slow down reads from the source, if the protocol supports it;
- buffer data durably in a message broker;
- scale consumers horizontally;
- write larger micro-batches instead of single records;
- shed non-critical data according to explicit rules;
- alert operators before lag becomes unrecoverable.

Message brokers such as Kafka, Redpanda, Kinesis, and Pulsar are often used as durable buffers. They decouple producers from consumers, retain events for replay, and allow downstream systems to consume at their own pace. They do not remove the need for capacity planning; they make overload visible and survivable.

Monitor queue depth or consumer lag. During the first phase, the queue grows
by the difference between arrivals and completions each second. After scaling,
the queue drains at the service rate minus the continuing arrival rate. Use
that net drain rate to check whether the consumer can catch up before the
replay window or freshness target expires.

[[REPORTKIT-VISUAL:fig:sec02-backpressure]]

## Change Data Capture and Query-Based Extraction

Many ingestion pipelines copy data from operational databases. There are two common approaches: query-based extraction and change data capture.

Query-based extraction runs SQL queries such as:

```sql
SELECT *
FROM users
WHERE updated_at > :last_successful_run;
```

This approach is simple and often good enough. Its weaknesses are important: it may miss hard deletes, it depends on reliable update timestamps, it can struggle with high-volume tables, and it adds read load to the source system.

Change data capture, or CDC, reads database change logs such as a write-ahead log, binary log, or transaction log. CDC can capture inserts, updates, and deletes with lower query load than repeated table scans. It is especially useful for near real-time replication from transactional systems into analytical platforms.

CDC is not free. It is source-specific, operationally sensitive, and still consumes source resources. It requires careful handling of schema changes, initial snapshots, transaction ordering, tombstone records, and downstream replay.

The CDC comparison figure makes the delete-handling difference concrete: query-based extraction depends on a reliable query boundary, while CDC can carry the source change event itself.

[[REPORTKIT-VISUAL:fig:sec02-cdc-vs-polling]]

## Schema Drift

Schema drift occurs when a source changes its structure. Examples include added columns, renamed fields, changed types, nested JSON changes, or altered enum values. A robust ingestion system should detect these changes, classify their severity, and route them appropriately.

Some schema changes are safe, such as adding a nullable column. Others are dangerous, such as changing a customer identifier from integer to string or altering the meaning of a status value.

Useful responses to schema drift include:

- accepting additive nullable fields automatically;
- quarantining records that violate required schemas;
- alerting owners when breaking changes occur;
- versioning schemas for event streams;
- maintaining compatibility rules between producers and consumers;
- documenting semantic changes, not just structural changes.

Schema drift is both a technical and organizational problem. A pipeline can detect that a field changed type, but a data contract or ownership process is needed to explain whether the meaning changed.

## Late and Out-of-Order Data {#sec02-late-data}

Data does not always arrive when expected. Mobile devices may send events after reconnecting. Payment processors may revise settlements. Operational systems may backdate corrections. Streaming events may arrive out of order.

Data engineers handle late data with:

- event time rather than processing time;
- watermarking and allowed lateness windows;
- partition repair or merge strategies;
- periodic reconciliation jobs;
- clear freshness expectations for consumers.

Late data policy should be explicit. A dashboard may show preliminary numbers quickly and finalize them later. A financial reporting process may wait for reconciliation before publishing. A machine learning feature pipeline may need point-in-time correctness to avoid leakage.

The timeline separates the trade's event time, the time the producer received
it, and the time its landing file and manifest became durable. The trade
belongs to the half-open UTC hour `[10:00, 11:00)` because it happened at
10:14. Its 11:03 receipt and 11:04 durable landing measure delay. A trade
at exactly 11:00 belongs to the next hour.

The capstone receives an explicit watermark `P` that represents event-time
progress before the allowed-lateness policy. It uses a separate grace
period `L` of 15 minutes. The 10:00 bar stays provisional until
`P >= hour_end + L`, so it is eligible at 11:15. The 10:14 trade lands in
time to revise the provisional bar while progress is 11:04. A correction
after finalization goes through explicit repair and backfill. Publication
still requires the quality checks to pass. The latest event seen by the
pipeline does not establish that an interval is complete. An engine that
already includes the grace in its watermark uses the equivalent adjusted
boundary without adding the delay again. See the
[worked finalization example](#sec04-window-finalization).

```reportkit principle
title: Key concept — A watermark guides finalization
content: |
  Definition: Here a watermark marks event-time progress before a separate lateness grace period.

  Decision: The 10:00 UTC bar is eligible at 11:15, once progress reaches the hour end plus 15 minutes.

  Takeaway: Use the progress boundary for eligibility and the quality gate for publication. Keep job completion time separate.
```

[[REPORTKIT-VISUAL:fig:sec02-event-time-watermark]]

The two 11:04 labels in the figure have different jobs. Durable landing
records when the files and manifest became safe to read. The progress mark
independently tells the hourly model which grace boundaries it has reached.

Market-data research needs more than the event and receipt clocks. A source
may publish or correct a value before a particular pipeline receives it, so
the earliest time that pipeline could use the value is a separate fact. Keep
these clocks alongside the business date or interval the value describes:
`event_at` records when the exchange event or source announcement occurred;
`received_at` records when this pipeline received the row; `available_at`
records when the chosen source and this pipeline could first use that version;
and `period_end` or `effective_from`/`effective_to` describes the reporting
period or business-valid interval.

The synthetic finance fixture writes each clock explicitly. It treats
`available_at` as a conservative pipeline-usable time; it does not infer
public release or local knowledge from file order, the current time, or
`received_at`. At decision time `t`, the example allows a version when
`available_at <= t`, including an exact timestamp match. A period end such as
`2025-12-31` describes the observation; it does not say when the observation
became knowable.

Sequence numbers have a similar scope requirement. Record the sequence
domain before comparing numbers; this exercise tracks each
`(feed, channel, session)` independently and counts logical messages, not
network packets or transmissions. A later number exposes a gap and leaves
that affected output incomplete while it is buffered. An exact duplicate is
not another missing message, and state must not leak into a different channel
or session.

Recovery depends on the feed protocol and its sequence semantics. For
example, [Nasdaq MoldUDP64](https://nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/moldudp64.pdf)
specifies retransmission requests, while the [NYSE XDP Options Client
Specification](https://www.nyse.com/publicdocs/nyse/data/XDP_Options_Client_Specification_v1.4a.pdf)
describes refresh functionality. The local `SIM` exercise instead supplies a
synthetic repair record with a stable logical message identity, then releases
contiguous buffered messages. That deterministic choice explains this
fixture only; it is not a universal recovery algorithm.

::: {#tbl:finance-sequence-recovery}
Table: Sequence gap and local repair in the synthetic `SIM` feed.

| Input | Expected before input | Result |
| --- | ---: | --- |
| Sequence 10, data | 10 | Applied; complete through 10. |
| Sequence 11, data | 11 | Applied; complete through 11. |
| Sequence 13, data | 12 | Buffered behind the gap; incomplete. |
| Sequence 13, duplicate | 12 | Duplicate ignored; still incomplete. |
| Sequence 12, repair | 12 | Repair fills the gap; release 12 and 13; complete, next expected 14. |
:::

In the fixture, `repair_of` names the logical message
`SIM/A/2026-01-07/12`; the repair has its own unique `message_id`. The checker
walks explicit `arrival_index` receive order, while `received_at` records the
UTC receipt clock. Channel B and the next session keep independent sequence
state and remain complete. This small trace shows gap detection and one
declared recovery policy, not an exchange-protocol implementation.

## Ingestion Tooling Landscape

The ingestion-tooling table groups choices by responsibility rather than vendor name.

Tool choice depends on source type, volume, latency, reliability requirements, team capability, and cost. AI can help write implementation code, but architecture choices still need human judgment.

::: {#tbl:ingestion-tooling}
Table: Ingestion tooling categories and operating trade-offs.

| Tool category | What it does | When to use | Main catch |
| --- | --- | --- | --- |
| Custom code | Pulls or pushes data with APIs, database drivers, SDKs, or WebSockets | Custom APIs, internal systems, unusual logic | You own maintenance, retries, pagination, and drift handling |
| Managed connectors | Provide prebuilt pipelines between common sources and destinations | SaaS tools, common databases, standard replication | Cost, connector limits, vendor lock-in, infrastructure management |
| Message brokers | Buffer and distribute event streams | Streaming, backpressure, multiple consumers, replay | Operational complexity and capacity planning |
| CDC engines | Read database logs and emit changes | Near real-time database replication | Source-specific setup, schema evolution, delete handling |
| File transfer and object storage | Land files for downstream processing | Partner feeds, batch exports, lake ingestion | Late files, malformed files, duplicate arrivals |
:::

Examples include Airbyte and Fivetran for connectors, Kafka and Redpanda for event streaming, Kinesis and Pub/Sub for cloud-native streams, Debezium for CDC, and Python or Go for custom ingestion services.

## Free Data Sources for Practice

Good portfolio projects need sources that reveal real ingestion problems, not just clean CSV loading. The practice-source table gives examples by ingestion style and the failure modes they expose.

::: {#tbl:practice-data-sources}
Table: Practice data sources grouped by ingestion style.

| Ingestion style | Example sources | What they teach |
| --- | --- | --- |
| Streaming WebSockets | Binance, Coinbase, Kraken public market streams | high-frequency events, ordering, buffering, replay |
| Chat or social streams | Twitch IRC or PubSub-style feeds | bursty traffic, text payloads, rate limits |
| REST APIs | CoinGecko, Alpha Vantage, OpenWeatherMap, NASA APIs | pagination, rate limits, authentication, incremental pulls |
| Public files | NYC Open Data, GTFS transit feeds, government datasets | batch ingestion, partitioning, file validation |
| IoT and MQTT | ESP32 or Raspberry Pi sensors with Mosquitto | device telemetry, unreliable networks, small event payloads |
:::

For a finance-leaning portfolio, market data ingestion is useful because it naturally introduces freshness, volume, replay, and deduplication questions. For a public-sector or operations portfolio, transit, weather, or city-service datasets can be equally strong.

## Capstone Project: Crypto Trade Ingestion

A practical ingestion project is to collect real-time Bitcoin trade data, buffer it, and land it in a local data lake. The running example in the later sections is a Binance Spot `BTCUSDT` trade stream. It is intentionally a trade-tick pipeline, not a full order-book reconstruction.

To keep the later stages reproducible, make the project contract explicit:

- Source: a public Binance Spot WebSocket stream for the `BTCUSDT` symbol. Source payloads and field names can change, so an implementation should verify the exchange documentation when it is built.
- Logical key: `(exchange_name, asset_symbol, source_trade_id)`. The exchange trade identifier is stable within a symbol; the composite key keeps the assumption safe if more exchanges or symbols are added later.
- Measures: `price` is quoted in USDT per BTC and `quantity` is measured in BTC. No currency conversion is introduced in this capstone.
- Time: `event_timestamp` is the exchange's trade time and `ingested_at` is the timezone-aware UTC time at which the producer receives the event and assigns its envelope. Store both timestamps, retain the original source timestamp where possible, and record file-write time in the manifest if it is needed for sink diagnostics.
- Partitioning: derive `event_date` and `event_hour` from `event_timestamp` in UTC. A late event can therefore be written to an older event-time partition even when it arrives today.
- Scope: the stream may run continuously, or a bounded UTC interval may be used for local testing. Examples use parameters or placeholders rather than a fixed calendar date.
- Session semantics: a spot crypto market trades continuously, so this capstone has no market calendar, trading session, or holiday to model. A quant edition covering a listed-exchange instrument (equities, futures, options) would need an explicit market-calendar/session-boundary source instead of assuming continuous trading -- flag this as a project-contract input to add, not something to infer from timestamps alone.

The production-shaped design preserves the raw payload and normalizes an
envelope before sending it to a broker. Assign the envelope an `event_id` at
creation and use the same ID, payload, and receipt timestamp on retry.
The logical trade key groups deliveries for curation. The broker
partition and offset, or a stable fixture record ID, identify one raw
delivery attempt. A correction carries its own source revision identifier
and an ordering supplied by the source contract. When payloads conflict
without a usable revision order, send the conflict to review.

One possible architecture:

1. Source: connect to a public WebSocket stream such as `btcusdt@trade`.
2. Producer: write a Python ingestion service that preserves the raw JSON, normalizes the fields in the project contract, attaches `exchange_name`, `asset_symbol`, `source_trade_id`, `event_timestamp`, and `ingested_at`, and publishes the event to a `raw_crypto_trades` topic.
3. Buffer: run Redpanda or Kafka locally through Docker. Retain messages long enough to replay after failures.
4. Consumer: read from the topic in micro-batches and write append-only Parquet files under `s3://crypto-lake/raw/trades/{event_date}/{event_hour}/...`, deriving the partition values from `event_timestamp` in UTC. For local testing, map this logical URI to MinIO or a filesystem-backed equivalent.
5. Manifest: track written batch identifiers, offsets, file paths, row counts, checksums, and a UTC `landed_at` timestamp for each durable file.
6. Quality checks: validate required fields, timestamp sanity, non-negative quantity, and duplicate trade identifiers.
7. Recovery: test what happens when the consumer crashes, the broker restarts, or the sink is temporarily unavailable.

**Runnable with adaptation.** Normalize each WebSocket message once, then
call the send loop with that pending envelope. Its `publish` callable sends
to the broker and returns only after acknowledgement. It may reconnect
to the broker during a retry, but the same finite attempt budget applies.
Source reconnection and gap recovery belong to a separate loop using the
source protocol and last confirmed position. The
[delivery and queue checkpoint](#sec02-checkpoint-delivery) runs the send
loop against a synthetic broker.

::: {#lst:sec02-websocket-producer}
Listing: Retry one pending WebSocket envelope.

```python
class UnresolvedPublish(RuntimeError):
    """The send budget expired without a confirmed ACK."""


def publish_pending(envelope, publish, wait, *, max_attempts=3):
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")

    delay = 1
    for attempt in range(1, max_attempts + 1):
        try:
            return publish(envelope)
        except (TimeoutError, ConnectionError) as exc:
            if attempt == max_attempts:
                raise UnresolvedPublish(
                    f"{envelope.event_id}: no ACK after {max_attempts} attempts"
                ) from exc
            wait(delay)
            delay = min(2 * delay, 8)
```
:::

On exhaustion, stop this path and report the pending envelope ID and source
position. The producer cannot tell whether an unacknowledged append committed.
The lab keeps pending state in memory. Recovery after a process restart
requires a durable pending queue or an authoritative source replay, with
reconciliation to expose gaps.

**Illustrative.** The representative envelope carries the trade's clocks and
its source payload. The manifest records `landed_at` once the consumer
publishes the file durably.

::: {#lst:sec02-raw-event-envelope}
Listing: Raw trade event envelope.

```json
{
  "event_id": "binance:BTCUSDT:481516234:delivery-1",
  "schema_version": 1,
  "exchange_name": "binance",
  "asset_symbol": "BTCUSDT",
  "source_trade_id": 481516234,
  "event_timestamp": "2026-09-07T02:14:05.123Z",
  "source_timestamp": 1788747245123,
  "ingested_at": "2026-09-07T02:14:05.241Z",
  "raw_payload": {"symbol": "BTCUSDT", "price": "62000.10", "qty": "0.001"}
}
```
:::

The consumer derives a stable file key from the broker topic, partition, and
offset range. It publishes the file, records a manifest with its location and
checksum, then commits the consumed offset. If it crashes after file
publication, verify and reuse the existing file, then write the manifest.
If it crashes after the manifest write, verify both records before
committing. Writing two offsets for the same envelope remains valid raw
history. Publishing the same file twice for one offset range is a consumer
error. The lab models these three durable steps as in-memory state and
checks both crash points.

## Ingestion Output and Handoff

At the end of this stage, the project should have four explicit outputs:

- an append-only raw landing containing the original payload, normalized fields, both timestamps, and the source trade key;
- a manifest that relates broker offsets and batch identifiers to durable file paths, counts, checksums, and `landed_at` timestamps;
- a defined quarantine location and error record for malformed events;
- a replay procedure that can rebuild a bounded event-time interval from retained broker data or raw files.

Storage consumes the raw files and manifest. It exposes validated
`accepted_trade_attempts` before creating `curated_trades` at one current
row per logical trade key. The offline fixture supplies 49 raw attempts,
49 accepted attempts, and 48 curated keys. The
[reconciliation checkpoint](#sec06-checkpoint-reconciliation) revisits those
separate counts at a publication boundary.

**Common beginner mistakes.** Committing an offset before the durable file
exists, using arrival time as event time, assuming exactly-once behavior across
uncoordinated systems, and dropping malformed events without an error code or
quarantine path all make later reconciliation impossible.

Be cautious with the phrase "order book" for this project. Trade ticks are simpler than full order book reconstruction. A true order book project requires ingesting snapshots and incremental depth updates, then applying sequence numbers correctly. That is a valuable advanced extension, but it should not be confused with basic trade ingestion.

## Checkpoint: Trace Delivery and Queue Recovery {#sec02-checkpoint-delivery}

::: practice
**Practice.** Trace a single envelope through the synthetic broker.

1. Predict sends, raw delivery attempts, and surviving curated keys for a
   timeout before append followed by success, and for an append whose
   acknowledgement is lost before the same envelope is retried.
2. Predict when three consecutive pre-append failures stop the send. Give
   the backoff waits. Explain what an unresolved acknowledgement tells
   the producer about the broker's actual state.
3. The consumer crashes first after publishing the file, then in a
   separate run after writing the manifest. Say what it verifies or
   writes on each restart and when it can commit the offset. Explain
   which boundary owns a duplicate raw file and which owns a duplicate
   curated trade.
4. With an empty queue, 10,000 messages arrive per second and 1,000 leave
   per second for 10 seconds. At that point service rises to 16,000 per
   second and arrivals continue unchanged. Calculate the backlog at
   10 seconds and when it reaches zero.

Hand in the two send traces, the restart decisions, and your queue arithmetic.
Check the traces offline from the repository root.

```bash
companion/.venv/bin/python companion/labs/delivery_recovery.py
```
:::

```reportkit decisionpoint
title: Check yourself — Predict the effect of a redelivery
content: |
  Question: A retry sends an identical delivery of a trade with a positive quantity.

  Predict: What happens to count and volume if both attempts enter the same aggregate?

  Answer: Both increase. Deduplicate first on exchange, asset symbol, and source trade ID to preserve one logical trade.
```

## Ingestion Design Checklist

Before implementing an ingestion pipeline, define:

- source ownership and source-of-truth status;
- extraction method and expected volume;
- latency and freshness requirements;
- schema and schema evolution policy;
- delivery semantics and retry behavior;
- idempotency strategy;
- deduplication keys;
- handling for deletes and corrections;
- late-data policy;
- destination format and partitioning;
- event-time versus ingestion-time semantics;
- security and credential handling;
- monitoring, alerting, and runbook ownership;
- backfill and replay strategy;
- cost and rate-limit constraints.

An ingestion pipeline is production-ready when it can fail, retry, replay, and explain what happened. The raw movement of bytes is only the beginning.

## Further Learning {#sec02-further-learning}

- Apache Kafka documentation, ["Message Delivery Semantics"](https://kafka.apache.org/documentation/#semantics), *Apache Kafka documentation*. Accessed 18 September 2026. Expands on the at-most-once, at-least-once, and exactly-once distinctions used in the delivery-semantics table above.
- Apache Kafka documentation, ["Producer Configs"](https://kafka.apache.org/documentation/#producerconfigs), *Apache Kafka documentation*. Accessed 18 September 2026. Describes Kafka's idempotent producer option and its requirements. The local lab models a broker that appends each successful send independently.
- Debezium documentation, ["Debezium Architecture"](https://debezium.io/documentation/reference/stable/architecture.html), *Debezium documentation*. Accessed 18 September 2026. Explains how a CDC connector reads a database's transaction log, the mechanism behind the Change Data Capture section above.
- Binance Spot API documentation, ["Trade Streams"](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams), *Binance API documentation*. Accessed 18 September 2026. The authoritative field reference for the `btcusdt@trade` payload the capstone producer normalizes; check it before adapting the producer skeleton, since exchange payloads can change.
- Nasdaq, ["MoldUDP64 Protocol Specification"](https://nasdaqtrader.com/content/technicalsupport/specifications/dataproducts/moldudp64.pdf), *Nasdaq Trader*. Accessed 26 September 2026. Specifies retransmission requests as one feed-specific response to missed packets; it is not the recovery policy implemented by the synthetic `SIM` fixture.
- NYSE, ["XDP Options Client Specification v1.4a"](https://www.nyse.com/publicdocs/nyse/data/XDP_Options_Client_Specification_v1.4a.pdf), *NYSE*. Accessed 26 September 2026. Describes refresh functionality as another feed-specific recovery mechanism; it is not called by the synthetic fixture.
