# Section 3 - Data Storage

Storage is not just where data sits. It is where data becomes durable, queryable, governable, and economically manageable. A storage layer must preserve raw facts, support downstream access patterns, and provide enough structure for performance, security, and operational control.

In modern data engineering, storage design is no longer simply "put data in a database." The engineer must choose physical formats, logical models, table layouts, access patterns, and reliability guarantees. The central trade-off is usually between cost, performance, flexibility, and consistency.

## Storage Requirements

Before choosing a warehouse, lake, database, or table format, define what the storage layer must do.

Important requirements include:

- durability: data should survive hardware failure, process failure, and routine operational mistakes;
- scalability: the system should handle expected growth in volume, users, files, tables, and workloads;
- query performance: common access patterns should be fast enough for consumers;
- cost efficiency: storage and compute costs should be proportional to business value;
- consistency: readers should have clear guarantees about what version of the data they are seeing;
- governance: sensitive data should be controlled, classified, retained, and audited;
- interoperability: data should be usable by the tools that need it;
- recoverability: teams should be able to restore, replay, or rebuild data when something goes wrong.

These requirements often conflict. A system optimized for millisecond application reads may be a poor fit for scanning billions of rows. A cheap raw data lake may be flexible but difficult to govern without metadata and table management. A highly managed warehouse may be productive but expensive or less portable.

## OLTP and OLAP Workloads

Storage architecture follows workload. The most important distinction is between OLTP and OLAP.

OLTP means online transaction processing. These systems support live applications: creating orders, updating balances, recording payments, changing user settings, or serving a shopping cart. They are optimized for many small reads and writes, concurrency, low latency, and transactional correctness.

OLAP means online analytical processing. These systems support analysis: scanning large histories, joining datasets, calculating aggregates, building dashboards, and training models. They are optimized for large read-heavy queries, compression, columnar execution, and parallel processing. The workload table contrasts the access patterns that drive the storage choice.

::: {#tbl:oltp-olap}
Table: OLTP and OLAP workloads.

| Workload | Optimized for | Common systems | Example query |
| --- | --- | --- | --- |
| OLTP | Small reads and writes, transactions, application latency | PostgreSQL, MySQL, SQL Server, Oracle, DynamoDB, MongoDB | Update one customer order |
| OLAP | Large scans, joins, aggregates, analytical latency | Snowflake, BigQuery, Redshift, Databricks SQL, ClickHouse, DuckDB | Calculate revenue by region for three years |
:::

Data engineers often extract from OLTP systems and load into OLAP systems. This protects application databases from heavy analytical queries and allows analytical storage to preserve history, denormalize data, and optimize for reporting or machine learning.

## Row-Oriented and Columnar Storage

The physical layout of data has a large effect on performance.

Row-oriented systems store values for the same record together. This is efficient when an application needs to read or update a whole record, such as one account, one user, or one order. Traditional OLTP databases are usually row-oriented.

Columnar systems store values from the same column together. This is efficient when a query reads only a few columns across many rows, such as calculating average price, total volume, or monthly revenue. Analytical engines can skip unused columns, compress similar values efficiently, and perform vectorized operations. The layout table compares row-oriented and columnar storage on the dimensions that matter for this choice.

::: {#tbl:storage-layouts}
Table: Row-oriented and columnar storage layouts.

| Layout | Strengths | Weaknesses | Best fit |
| --- | --- | --- | --- |
| Row-oriented | Fast point reads and writes; good for transactions | Inefficient for large analytical scans over few columns | OLTP applications |
| Columnar | Efficient scans, compression, and aggregation | Less natural for high-frequency single-row updates | Warehouses, data lakes, analytics |
:::

For example, a query such as:

```sql
SELECT AVG(price)
FROM curated_trades
WHERE event_date = :target_event_date;
```

does not need every field in the trade record. A columnar engine can read only the `price` and `event_date` columns, skipping fields such as exchange, symbol, trade identifier, ingestion timestamp, and raw payload. The parameter represents a date in UTC; using a parameter keeps the example reproducible without tying it to the day on which the guide was written.

## Distributed Storage, CAP, and PACELC {#sec03-distributed-storage}

Distributed storage systems run across multiple machines. This gives scale and resilience, but it introduces unavoidable trade-offs.

Under a network partition, the CAP theorem rules out guaranteeing both
linearizable operations and availability for every request to a non-failed
replica:

- consistency here means linearizability, so operations behave as though each takes effect at one point between its invocation and its response, in an order consistent with real time;
- availability requires each request at a non-failed replica to complete successfully;
- a partition can prevent replicas from communicating long enough that they cannot coordinate a response.

During a partition, an isolated replica can refuse a current-version read
if it cannot establish that its view is current. Another endpoint can return
a local snapshot and expose its age. Each endpoint makes a different promise
about what a successful response means.

PACELC asks about both operating conditions. Under a **P**artition, the
trade-off is **A**vailability versus **C**onsistency. **E**lse, a system
may trade **L**atency for **C**onsistency because coordinating for a current
read can take an extra network round trip even when the network is healthy.
Evaluate the individual read or write operation and its failure policy.
A single product may expose several such policies. Apply both halves of
the model in the [storage-guarantees checkpoint](#sec03-storage-guarantees).

## Storage Architecture: Warehouse, Lake, and Lakehouse

The modern storage landscape is often described through three architectural patterns: warehouse, lake, and lakehouse.

## Data Warehouses

A data warehouse is designed for analytical queries over structured and semi-structured data. Warehouses typically support SQL, columnar execution, workload management, access control, and performance optimization.

Warehouses are strong choices for:

- business intelligence;
- governed reporting;
- dimensional models;
- interactive SQL analysis;
- curated datasets with stable schemas;
- teams that want managed infrastructure and strong SQL ergonomics.

Modern cloud warehouses often separate compute and storage. This means stored data can remain durable while query compute scales up, scales down, or runs in separate clusters for different workloads. Snowflake virtual warehouses, BigQuery slots, Redshift RA3, and Databricks SQL warehouses all reflect this broader shift, though their architectures differ.

Common examples include Snowflake, BigQuery, Redshift, Synapse, and Databricks SQL.

## Data Lakes

A data lake stores data in files, usually on object storage. It can hold raw, structured, semi-structured, and unstructured data at large scale. Data lakes are flexible and cost-effective, but without governance, metadata, and quality controls they can become difficult to trust.

Common file formats include:

- CSV and JSON for simple interchange and raw landing;
- Avro for row-oriented serialization and schema evolution;
- Parquet and ORC for efficient analytical reads;
- text, image, audio, and document formats for unstructured data.

Object storage systems such as S3, Azure Data Lake Storage, and Google Cloud Storage are not databases. They store objects addressed by keys. Folder-like paths are usually prefixes, not true hierarchical directories. Query engines impose table structure on top of these objects.

## Lakehouse Architecture

A lakehouse attempts to combine the flexibility and scale of a data lake with the reliability and management features of a warehouse. It typically uses object storage, columnar files, a table format, a catalog, and one or more query engines.

Lakehouses are useful when teams need the same data foundation to support several workloads, including SQL analytics, data science, machine learning, streaming, and large-scale batch processing.

The table format records which files form each snapshot. A catalog exposes
the table's current snapshot to the query engine, which uses the snapshot
to choose the files it reads. The consumer chooses a freshness policy for
the result.

## Open Table Formats

An open table format is a metadata layer that manages files in object storage as database-like tables. The best-known examples are Delta Lake, Apache Iceberg, and Apache Hudi.

An object store can contain a complete Parquet file that no table snapshot
references. Suppose committed snapshot S1 names file A. A writer stages file B
and its process stops before publishing the new metadata. A query of the
table resolves S1 and reads A. A query that globs the storage prefix can pick
up B as well, bypassing the table's commit boundary.

[[REPORTKIT-VISUAL:fig:sec03-lakehouse-layers]]

Use **ACID** to ask what the transaction boundary promises for this table:

- **Atomicity** publishes the metadata change as a unit. When the commit aborts, S1 remains current.
- **Consistency** preserves enforced rules across a commit. Verify which rules the engine enforces. The pipeline still owns its business-key and reconciliation checks.
- **Isolation** defines what concurrent work can observe. With snapshot isolation, a reader already pinned to S1 keeps that view after a successful commit. A fresh reader resolving current metadata gets S2.
- **Durability** keeps the committed snapshot and its referenced data recoverable under the storage system's stated failure model.

ACID consistency concerns transaction invariants. CAP consistency concerns
the order of operations as seen by clients across replicas. Snapshot
isolation gives a reader a stable version. Use a current-version read
contract when freshness relative to completed writes is also required.

Open table formats commonly support:

- atomic commits, so readers do not see partial writes;
- snapshot isolation, so queries see a consistent table version;
- schema evolution, so columns can be added or changed in controlled ways;
- partition evolution, so table layout can change over time;
- time travel, so earlier table versions can be queried;
- deletes, updates, and merges, depending on the format and engine;
- metadata pruning, so engines can skip irrelevant files.

Open table formats improve interoperability, but they do not remove all vendor dependence. Engine support varies. A feature written by one engine may not be readable by another if the integration is incomplete or uses format-specific extensions. The safe design principle is to test the actual engines that will read and write the table.

**Illustrative.** The following table-definition pseudocode separates the
Parquet files from the transactional table metadata around them. Exact syntax
varies by engine and table format; the durable design decisions are the schema,
UTC partition, logical key, and table location.

::: {#lst:sec03-table-definition}
Listing: Curated table definition over trade files.

```sql
CREATE TABLE curated_trades (
    exchange_name VARCHAR,
    asset_symbol VARCHAR,
    source_trade_id BIGINT,
    event_timestamp TIMESTAMP,
    ingested_at TIMESTAMP,
    price DECIMAL(20, 8),
    quantity DECIMAL(20, 8),
    raw_payload JSON
)
USING ICEBERG                 -- or the equivalent Delta table command
PARTITIONED BY (days(event_timestamp), hours(event_timestamp))
LOCATION 's3://crypto-lake/curated/trades';
```
:::

The table format can make commits and snapshots atomic, but it does not infer
that two rows with the same composite trade key are duplicates. The model still
needs deterministic deduplication and quality checks.

```reportkit principle
title: Key concept — A snapshot names a committed file set
content: |
  Definition: A table snapshot records which files belong to a committed version.

  Decision: Read the table through its metadata when the query needs a consistent view of that version.

  Takeaway: A staged file can exist on storage while remaining invisible to table readers.
```

## Checkpoint: Publish or Read a Snapshot? {#sec03-storage-guarantees}

::: practice
**Predict.** A writer stages B while a query reads snapshot S1, which names
only A. The writer stops before the metadata commit. It retries successfully
and publishes S2. Write the file set for a fresh query after the failure, a
fresh query after the retry, and the query already pinned to S1. What evidence
would establish whether a write with an ambiguous response actually committed?

**Choose.** Two regions serve inventory. Checkout must see the current stock
version. A planning dashboard can show an earlier snapshot with its version
and age. A partition isolates a region from the authority that serves
current reads after a remote update commits. Both endpoints receive requests
in that isolated region. Choose what they should return. On a healthy network, coordinating
a current read takes 45 ms, while a local snapshot read takes 8 ms. Which path
would you use for each endpoint? State what each timing tells you about the
guarantee.

Compare your decisions with the [worked solution](#sec03-storage-guarantees-solution).
:::

## Worked Solution: Storage Guarantees {#sec03-storage-guarantees-solution}

```reportkit researchproblem
title: Illustrative example — A failed commit leaves S1 visible
content: |
  Given: The current snapshot S1 references file A. A writer stages file B and fails before committing.

  Trace: A fresh table read after the failure resolves S1. After a successful retry, a fresh read resolves S2.

  Result: The S2 reader sees A and B. The reader pinned to S1 still sees A. Use catalog history to settle an ambiguous commit response.
```

During the partition, refuse the isolated region's checkout read when it
cannot establish the current version. Planning can use the earlier snapshot
with its age exposed while it meets the dashboard's freshness policy. This
is the CAP choice for the two read contracts. With the network healthy,
budget the coordinated 45 ms path for checkout and choose the 8 ms local
path for planning if its snapshot still meets policy. This is the added
PACELC question. Inspect the read policy and version evidence to verify
the guarantee. A fast response by itself establishes only latency.

## Revisions and Historical Reference Data {#sec03-revision-history}

A table snapshot can show which rows a storage system had committed, but it
does not by itself say when an upstream source published each value or when a
particular pipeline could use it. For historical research, preserve source
revisions as append-only records instead of overwriting the earlier value.
Each record needs a logical observation key, a stable revision identifier,
its business period or effective interval, and explicit source-event,
receipt, and pipeline-availability clocks. This lets a decision-time query
filter to versions available then before it chooses among revisions.

The synthetic fixture declares a grain for every row: for example, one
fundamental row is one revision of one instrument and reporting-period
observation; one symbol-mapping row is one instrument-symbol interval; and
one membership row is one version of an instrument's membership interval.
For a fundamental, `period_end` says which reporting period the observation
describes. It is not its publication or availability timestamp.

Reference data needs the same history. A stable `instrument_id` identifies
the instrument while its displayed `symbol` changes; join through that ID and
select the symbol mapping whose half-open `[effective_from, effective_to)`
interval and availability fit the decision. Ticker text is never the join
key. Universe membership is also historical data: preserve the earlier
membership record when a later event ends membership or corrects its interval.
The effective date answers when the business state applies; `available_at`
answers when that version was usable. A later correction can change today's
view without changing what an earlier decision could have selected. Type 2
validity dates describe business time, but do not alone establish when a
revision became available to a historical decision.

The invented EQ1 mapping keeps one stable instrument while its displayed
symbol changes from `AAA` to `AAB`, effective 2026-01-09. The EQ2 membership
history retains its earlier interval when a version available later ends
membership effective 2026-01-12. These rows teach the join contract; they are
not a vendor-quality historical universe.

## File Formats

File format affects performance, schema handling, and interoperability. The file-format table summarizes the practical trade-offs among common interchange and analytical formats.

::: {#tbl:file-formats}
Table: File formats and their engineering trade-offs.

| Format | Strengths | Weaknesses | Common use |
| --- | --- | --- | --- |
| CSV | Human-readable, widely supported | No strong types, poor compression, ambiguous parsing | Simple exports and interchange |
| JSON | Flexible, handles nested data | Verbose, expensive to scan | API responses and raw events |
| Avro | Compact, schema-aware, good for row events | Less convenient for ad hoc analytics | Kafka and event serialization |
| Parquet | Columnar, compressed, efficient for analytics | Less suitable for frequent tiny writes | Data lakes, warehouses, lakehouses |
| ORC | Columnar, compressed, efficient scans | Less common outside some ecosystems | Hadoop/Hive-style analytics |
:::

For analytical storage, Parquet is often the default choice because it is columnar, compressed, widely supported, and works well with Spark, DuckDB, Trino, Snowflake external tables, BigQuery external tables, and lakehouse formats.

## Partitioning, Clustering, and File Layout {#sec03-partition-pruning}

A data lake or lakehouse can be slow and expensive if files are poorly organized. Physical layout matters.

Partitioning divides a table into groups based on one or more columns, often represented as path prefixes such as:

```text
s3://example-lake/trades/event_date=2026-09-07/event_hour=02/...
```

When a query filters by a partition column, the engine can use partition pruning to skip irrelevant partitions. Partitioning works best on low- to medium-cardinality columns that are frequently used in filters, such as date, region, environment, or source.

With DuckDB's Hive layout, the physical directory keys in this example are
`event_date` and `event_hour`. A predicate on the stored `event_timestamp`
alone does not give DuckDB 1.1.3 a Hive file filter on those derived path
keys. Use the matching path predicates to prune directories and retain
the timestamp predicate to select the exact UTC interval.

[[REPORTKIT-VISUAL:fig:sec03-partition-pruning]]

**Runnable with adaptation.** The [partition-pruning checkpoint](#sec03-checkpoint-pruning)
supplies a local three-file fixture and binds its Parquet glob to
`$parquet_glob`. The fixture stores UTC as `TIMESTAMP` and uses half-open
time bounds.

::: {#lst:sec03-parquet-partition-query}
Listing: Partition-pruned Parquet query.

```sql
SELECT source_trade_id, event_timestamp, ingested_at
FROM read_parquet($parquet_glob, hive_partitioning = true)
WHERE event_date = DATE '2026-09-07' AND event_hour = '02'
  AND event_timestamp >= TIMESTAMP '2026-09-07 02:00:00'
  AND event_timestamp < TIMESTAMP '2026-09-07 03:00:00'
ORDER BY source_trade_id;
```
:::

On this fixture, `EXPLAIN ANALYZE` reports
`File Filters: (event_hour = '02')` and `Scanning Files: 1/3`.
The plan needs only the hour filter to prune files because all three
directories share the specified date. Hive pruning uses directory values
to decide which files to scan. The engine can also inspect Parquet
statistics for a file or row group and skip ranges whose recorded values
cannot match a filter. When porting this query to another layout or engine,
check the new plan to see which mechanism applies.

Bad partitioning can hurt performance. Partitioning by a high-cardinality field such as user ID may create too many tiny partitions. Partitioning by a column that queries rarely filter on may add complexity without benefit.

Clustering or sorting organizes records within files or partitions. This helps engines skip file ranges using metadata such as minimum and maximum values. Techniques include sorting, bucketing, Z-ordering, and engine-specific clustering.

The small file problem occurs when a table has many tiny files. Object storage and query engines have overhead per file, so reading 10,000 tiny files is usually much slower than reading a smaller number of well-sized files. Streaming and micro-batch pipelines often create small files unless compaction jobs merge them later.

Typical mitigations include:

- writing larger batches;
- compacting small files into larger files;
- avoiding excessive partition granularity;
- using table-format maintenance commands;
- separating raw landing frequency from curated table optimization.

Compaction changes the physical file layout, not the logical grain of
`curated_trades`. The before/after view makes the trade-off concrete: many
small micro-batch files can represent the correct rows and still impose query
overhead until a maintenance job rewrites them into fewer right-sized files.

[[REPORTKIT-VISUAL:fig:sec03-small-files-compaction]]

The right file size depends on engine, workload, compression, and cloud environment. Rules of thumb such as 128 MB to 1 GB per file can be useful starting points, but production systems should measure.

## Catalogs and Table Metadata

Storage systems need a way to find tables, schemas, partitions, permissions, and versions. This is the role of catalogs and metastores.

Examples include Hive Metastore, AWS Glue Data Catalog, Unity Catalog, Iceberg catalogs, Nessie, BigQuery datasets, Snowflake databases and schemas, and other platform-native catalogs.

A catalog may manage:

- table names and locations;
- schemas and column types;
- partitions and table properties;
- owners and descriptions;
- permissions and policies;
- table versions and metadata pointers;
- lineage and usage metadata.

The catalog is often the difference between a pile of files and a usable data platform.

## Storage Tooling Landscape

The storage-tooling table maps each physical or logical layer to representative choices.

::: {#tbl:storage-tooling}
Table: Storage layers and representative tools.

| Layer | Purpose | Examples |
| --- | --- | --- |
| Object storage | Durable file and object storage | S3, ADLS, GCS, MinIO |
| File formats | Physical representation of records | Parquet, ORC, Avro, JSON, CSV |
| Open table formats | Transactional table metadata over files | Delta Lake, Apache Iceberg, Apache Hudi |
| Cloud warehouses | Managed analytical SQL | Snowflake, BigQuery, Redshift, Synapse |
| Lakehouse platforms | Managed data lakehouse and processing | Databricks, EMR, Fabric, Starburst |
| Query engines | SQL over files, tables, or warehouses | Spark, Trino, Presto, DuckDB, ClickHouse |
| Catalogs | Table metadata and discovery | Hive Metastore, Glue, Unity Catalog, DataHub, OpenMetadata |
| Local development | Laptop-scale prototyping | DuckDB, MinIO, local Parquet, Docker |
:::

DuckDB is particularly useful for local data engineering because it can query local Parquet files and, with extensions and configuration, object storage. MinIO is useful because it provides an S3-compatible object store for local testing. Together, they let a developer prototype lake-style workflows without immediately relying on cloud infrastructure.

## Choosing Storage

The storage-choice table maps common needs to a likely starting point; it is a decision aid, not a product prescription.

::: {#tbl:storage-choices}
Table: Storage needs and likely choices.

| Need | Likely storage choice |
| --- | --- |
| Application transactions | Operational database |
| Governed reporting and dashboards | Data warehouse or lakehouse |
| Raw large-scale files | Data lake or lakehouse raw layer |
| Open-format analytical tables | Lakehouse with Iceberg, Delta, or Hudi |
| Machine learning feature reuse | Feature store or curated lakehouse tables |
| Search over documents or logs | Search index |
| Low-latency application reads | Serving database, cache, or key-value store |
| Local analytical prototyping | DuckDB with local Parquet |
:::

There is rarely one perfect storage system. Most mature architectures use several, with each serving a clear purpose. The key is to avoid accidental architecture: do not use an operational database as a warehouse, a raw object store as a governed semantic layer, or a cache as a system of record.

## Capstone Continuation: Building a Local Lakehouse

The storage project consumes the append-only raw landing and manifest from
ingestion. It preserves the trade key and both clocks while organizing the
events for SQL queries and safe incremental writes.

The capstone uses these storage conventions:

- Raw files remain under `s3://crypto-lake/raw/trades/{event_date}/{event_hour}/...`, with partition values derived from the UTC `event_timestamp`.
- Each event retains `event_timestamp` (when the trade happened) and `ingested_at` (when the producer received it). Neither is silently replaced by the other; file-write time belongs in the manifest rather than being substituted into the event record.
- `accepted_trade_attempts` contains one validated row per accepted delivery attempt. A rejected attempt goes to quarantine with its payload reference and rejection reason.
- `curated_trades` contains one current valid trade per `(exchange_name, asset_symbol, source_trade_id)`. Identical redeliveries collapse to one current row. Select the latest compatible source revision when explicit order is available and retain the selection evidence. Send conflicting payloads with no usable revision order to review.
- A late event may update an older event-time partition. Curated writes must therefore support a bounded merge or partition replacement and must be safe to retry.
- `price` is USDT per BTC and `quantity` is BTC for this single-symbol example. Currency conversion is outside the storage milestone.

One possible architecture:

1. Object storage: run MinIO locally and create a bucket such as `crypto-lake`.
2. Input: register or read the Section 2 raw files and manifest without overwriting the raw history.
3. File format: keep the raw micro-batches as Parquet and write normalized records to `s3://crypto-lake/curated/trades/...`.
4. Curated table: validate the normalized files into `accepted_trade_attempts`, then use the logical key and source revision rule to write `curated_trades`. Use an engine or table format that can publish the refresh atomically.
5. Catalog: use the table format's local catalog option, or a lightweight catalog suitable for local development, and record the table location and schema.
6. Query engine: use DuckDB, Spark, or another engine that is known to read the chosen format and catalog. For the smallest local path, DuckDB can query the Parquet dataset directly before a table format is added.
7. Maintenance: run compaction and cleanup jobs so micro-batch writes do not create an unmanageable number of small files.
8. Validation: check row counts, unique composite trade keys, timestamp ranges, late-event handling, and partition completeness.

Example analytical query:

```sql
SELECT
    exchange_name,
    asset_symbol,
    date_trunc('hour', event_timestamp) AS hour_start_utc,
    AVG(price) AS average_price,
    SUM(quantity) AS traded_quantity
FROM curated_trades
WHERE event_timestamp >= :start_timestamp_utc
  AND event_timestamp < :end_timestamp_utc
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
```

This project teaches the important storage questions:

- Are raw events preserved before transformation?
- Are tables partitioned by event time while ingestion time remains available for freshness analysis?
- Can a late event be merged into the correct older partition?
- Can the table be queried while new data is being written?
- Can a failed write be retried without corrupting the table or duplicating a trade key?
- Can old snapshots be inspected or restored?
- Are small files compacted?
- Which engines can read the table successfully?
- Does the table layout match the actual query patterns?

For an advanced storage extension, register both the raw event files and `curated_trades` as tables with documented locations and schemas. Leave the hourly aggregate to Section 4, where its business grain and late-data policy can be defined alongside the transformation logic. This separation keeps storage responsible for durable, queryable inputs and transformation responsible for derived analytical meaning.

## Storage Output and Handoff

At the end of this stage, the project should expose:

- an immutable raw event history under the agreed event-time path;
- a manifest that links raw files to ingestion batches and broker offsets, including UTC `landed_at` timestamps;
- queryable `accepted_trade_attempts` and quarantine results that reconcile to the received attempts;
- a queryable `curated_trades` table with one current valid row per `(exchange_name, asset_symbol, source_trade_id)` and evidence for any revision selection;
- documented UTC timestamp fields, partition columns, schema, table location, and retry or merge behavior.

The local companion yields 49 accepted attempts and 48 current rows in
`curated_trades`. Transformation consumes the current rows and preserves
the one-row-per-trade grain in the trade fact. The hourly model then changes
the grain to one row per exchange, asset, and UTC event hour. This is the
distinction used in the [trade-count checkpoint](#sec01-checkpoint-grain).

**Common beginner mistakes.** Partitioning by a high-cardinality identifier,
confusing Parquet with table transactions, and treating raw files as a governed
curated model all create costs that later transformations cannot hide.

## Checkpoint: Predict the Rows and File Reads {#sec03-checkpoint-pruning}

::: practice
**Practice.** The lab writes one Parquet file per event hour for 02:00,
03:00, and 04:00 UTC on 7 September 2026. Trade 201 happens at 02:14 and
arrives at 03:03. Trade 202 happens and arrives at 02:45. Trade 301
happens at 03:02 and arrives at 03:08. Trade 401 happens and arrives
in the 04:00 hour. Use the same UTC bounds `[02:00, 03:00)` throughout.

1. Predict which trade IDs each predicate returns: event time alone,
   event time with the Hive date and hour keys, and receipt time alone.
2. Predict which case can prune Hive files. Run the lab from the
   repository root and cite the plan's `File Filters` and file count, or
   their absence, for each case.
3. Explain why trade 201 stays in the 02:00 directory and why its two
   timestamps lead to different query results. Explain what file or
   row-group statistics might skip even without a Hive file filter.

```bash
companion/.venv/bin/python companion/labs/partition_pruning.py --plans
```

Hand in the three row sets and file-pruning observations with your
explanation. These temporary lab files use a separate layout from the
main companion.
:::

```reportkit decisionpoint
title: Check yourself — Predict Hive file pruning
content: |
  Question: The fixture uses date and hour directory keys. A query filters only on receipt time.

  Predict: Will the query plan use those directory keys to remove files?

  Answer: The fixture shows no Hive file filter for receipt time alone. Look for explicit file filters in the plan.
```

## Storage Design Checklist

Before implementing a storage layer, define:

- the workload: OLTP, OLAP, search, feature serving, or mixed;
- the data model and grain;
- expected data volume and growth rate;
- read and write latency requirements;
- consistency requirements for reads and writes;
- raw, cleaned, and curated retention rules;
- file format and compression choices;
- partitioning and clustering strategy;
- table format and catalog choice;
- event-time and ingestion-time semantics, including late-event handling;
- schema evolution policy;
- access control and sensitive data handling;
- backup, restore, replay, and time-travel requirements;
- compaction and maintenance strategy;
- cost monitoring and ownership.

Good storage design makes later work easier. Poor storage design turns every transformation, query, quality check, and dashboard into an argument with the physical layout of the data.

## Further Learning {#sec03-further-learning}

- Apache Parquet documentation, ["Overview"](https://parquet.apache.org/docs/overview/), *Apache Parquet documentation*. Accessed 18 September 2026. The columnar-format reference behind the File Formats and row-versus-column discussion above.
- Apache Iceberg documentation, ["Introduction"](https://iceberg.apache.org/docs/latest/), *Apache Iceberg documentation*. Accessed 18 September 2026. Covers the atomic commits, snapshot isolation, schema and partition evolution, and time travel listed under Open Table Formats.
- Delta Lake documentation, ["Welcome to the Delta Lake Documentation"](https://docs.delta.io/latest/delta-intro.html), *Delta Lake documentation*. Accessed 18 September 2026. Describes the transaction log and ACID guarantees behind the alternative table-format choice named in the capstone architecture.
- DuckDB documentation, ["Hive Partitioning"](https://duckdb.org/docs/current/data/partitioning/hive_partitioning.html), *DuckDB documentation*. Accessed 18 September 2026. Documents the `hive_partitioning` option and filters on directory keys used in the [partition-pruning exercise](#sec03-checkpoint-pruning).
