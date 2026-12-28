# Section 1 - Introduction to Data Engineering

A dashboard reports three BTCUSDT trades over a period that contained 48.
The dashboard consumer flags the number. The on-call engineer sees a green
run and on-time data. What evidence should they check next? The
[trade-count checkpoint](#sec01-checkpoint-grain) returns to this incident.

Data engineering is the discipline of making data usable at scale. It sits between raw data-producing systems and the people, models, and decisions that depend on that data: a data engineer designs the pipelines, platforms, and controls that turn messy, fast-changing data into reliable information.

A simple way to understand the field is a supply chain: raw materials arrive from many suppliers, are checked, cleaned, stored, and delivered to customers. Data engineering does the same for data -- collecting it, validating it, storing it, transforming it, and serving it to downstream consumers.

The main ideas from the Databricks article ["What Is Data Engineering?"](https://www.databricks.com/blog/what-is-data-engineering) can be summarized as follows:

- Data engineering builds pipelines -- spanning ingestion, storage, transformation, processing, automation, governance, and quality -- that deliver structured, semi-structured, and unstructured data for BI, ML, AI, and operational decisions.
- Modern architectures often combine data-lake flexibility with warehouse-like management, sometimes called a lakehouse architecture.
- Data engineering is related to, but distinct from, data analysis and data science: analysts and scientists use data, while engineers make it dependable and accessible.

The lifecycle figure traces data from sources through ingestion, storage, and transformation to serving. Orchestration controls when work runs and when it retries or replays. Quality, governance, observability, security, and cost apply throughout. A mismatch found in serving can send an engineer back upstream to repair data or a definition.

[[REPORTKIT-VISUAL:fig:sec01-lifecycle]]

## Five Questions for Any Pipeline {#sec01-five-questions}

```reportkit principle
title: Key concept — Five questions guide a repair
content: |
  Definition: Grain, clock, key, contract, and owner describe the data and who can fix it.

  Decision: Use them to pick the first comparison when a result looks wrong.

  Takeaway: Write the affected interval and expected grain before rerunning a job.
```

1. **Grain.** What does one row represent?
2. **Clock.** Which timestamp assigns the row to a window or makes it usable?
3. **Key.** Which fields identify the same event, entity, or revision?
4. **Contract.** What shape, units, and freshness can a consumer rely on?
5. **Owner.** Who can confirm the evidence and repair the affected boundary?

The producer records the event and its key. The on-call engineer identifies
the affected window and traces the records. The dashboard consumer explains
what the number should mean. For the opening incident, start with grain.
Counting hourly bars answers how many rows the dashboard read. Summing each
bar's trade count answers how many trades the bars represent. Match the asset
and UTC interval before comparing either number with the trade facts.

## How to Use This Guide

This guide is written for beginners and intermediate practitioners comfortable with a little SQL and Python. It assumes basic programming and SQL (`SELECT`, `JOIN`, `GROUP BY`, filtering), but not prior knowledge of distributed systems, cloud platforms, or production operations -- those ideas are introduced as they become useful.

You do not need to memorize every product named here -- learn the responsibility a tool fulfils first, then one representative implementation. The aim is not an enterprise platform in one project, but understanding trade-offs well enough to scale a design as volume, freshness, or compliance needs change.

An optional finance route threads through Sections 2-9 for readers interested
in historical market data and quantitative research inputs. It uses small,
invented equity, fundamentals, and feed examples to teach availability,
correction history, and replay; it is an exercise in data engineering, not a
trading simulator or a claim about investment results.

By the end of this introduction, you should be able to:

- explain how data moves from source to consumer, and where failures or ambiguity enter;
- distinguish ingestion, storage, processing, transformation, orchestration, quality, governance, and serving;
- recognize each stage's main terms and representative tools; and
- choose a deliberately small learning-project architecture instead of a tool for every concern.

## The Data Engineering Lifecycle

The data engineering lifecycle is the path data follows from creation to use. Organizations use different terms, but the same core stages recur:

1. Source systems create or expose data.
2. Ingestion moves data from sources into a controlled platform.
3. Storage keeps raw and processed data in durable systems.
4. Processing and transformation convert raw data into usable structures.
5. Serving layers make data available to analytics, machine learning, applications, and operations.

Orchestration runs jobs in the right order and at the right time. Quality and reliability checks make data defects visible. Metadata, lineage, and governance explain and document data and control how it is used. Observability and operations keep the system running. For example, a dashboard reconciliation can reveal a source change that requires an ingestion repair and bounded replay.

## Lifecycle Overview: Terms, Decisions, and Tools

The table below is a high-level map, with one or two representative tools per stage; Sections 2-8 each carry a fuller tooling-landscape table.

::: {#tbl:lifecycle-overview}
Table: Lifecycle overview: stages, decisions, and representative tools.

| Stage | Main purpose | Key terms | Representative tools |
| --- | --- | --- | --- |
| Sources | Systems where data originates | source of truth, operational database, event | PostgreSQL, Salesforce, application logs, CSV/JSON |
| Ingestion | Move data into the data platform | batch, streaming, CDC, idempotency | Airbyte, Kafka, Debezium |
| Storage | Persist raw and processed data | lakehouse, table format, partitioning | S3/ADLS/GCS, Snowflake, Apache Iceberg, Parquet |
| Processing | Compute over data at scale | batch, streaming, distributed compute | Spark, Flink, SQL engines |
| Transformation | Clean, join, model, and aggregate data | ETL, ELT, grain, semantic layer | SQL, dbt, Python |
| Orchestration | Coordinate workflows | DAG, dependency, retry, backfill | Airflow, Dagster, Prefect |
| Quality and reliability | Prove that data is fit for use | freshness, completeness, reconciliation | dbt tests, Great Expectations, custom SQL/Python checks |
| Metadata and governance | Make data understandable and controlled | catalog, lineage, data contract | DataHub, Unity Catalog, Apache Atlas |
| Serving | Deliver data to consumers | BI mart, feature store, reverse ETL | Tableau/Looker, Feast, Redis |
| Observability and operations | Run the platform reliably | metrics, SLA/SLO, alert | Prometheus, Grafana, Datadog |
| Security and compliance | Protect data and satisfy obligations | IAM, masking, least privilege | cloud IAM, Vault, row/column-level security |
:::

This table is deliberately broad: a small project may cover several rows with one Python script and a Postgres database; a large organization may split each row across a specialized team.

## Common Confusions

The lifecycle stages are related, but they are not interchangeable. Keep these
distinctions in mind while reading the rest of the guide:

- A broker is optional: a scheduled API pull into Parquet or a warehouse is
  often enough. Add one when low latency, replay, fan-out, or buffering
  between independent producers and consumers justifies its cost.
- A warehouse is an analytical system, a lake is a collection of files, and a
  lakehouse adds table management, transactions, and schema controls to lake
  storage. Workload, governance, cost, and operating capability decide.
- ETL and ELT describe where transformation happens relative to loading: ETL
  transforms before loading, ELT loads first and transforms in the
  destination. Source sensitivity, compute location, and reuse decide which
  fits.
- Processing is the computation that runs over data; transformation is the
  logic that changes its meaning, shape, or values. A warehouse, Spark, or
  Flink job can provide processing while SQL, Python, or dbt expresses it.
- Quality checks the data product -- valid values, complete partitions, unique
  keys -- while observability checks system behavior such as runtime,
  throughput, and failures.
- Transformation defines how data is cleaned or modeled; orchestration decides
  when it runs, what it depends on, and how it retries and backfills.
- "One row" means the table's grain: the business object or event one record
  represents. State the grain and key before joining or aggregating.
- Compare tools by responsibility, deployment model, scale, latency, team, and
  budget -- not popularity alone. A useful learning stack starts locally with
  Python, DuckDB, Parquet, and a simple scheduler; add dbt, a broker, or a
  cloud warehouse only when the exercise requires that capability.

## Sources: Where Data Begins

Source systems -- internal applications, vendor feeds, transactional databases, public APIs, partner files, logs, devices, or message streams -- are the origin of data. The most important early question is whether a source is authoritative: a source of truth is the system that should be trusted when others disagree.

Useful source-level terms include:

- operational database: backs a live application or business process;
- API: a programmatic interface for retrieving or sending data;
- event: a record that something happened -- a click, trade, or payment;
- log: a record emitted by software or infrastructure;
- file feed: a recurring file delivery (CSV, JSON, XML, Parquet);
- schema: the structure of the data -- fields, types, and relationships.

Downstream systems inherit source weaknesses: if a source changes a field, emits duplicates, backdates corrections, or omits deletes, the platform must handle it or make the limitation visible.

## Ingestion: Moving Data Reliably

Ingestion moves data into the platform; the main design choices are extraction method, latency, reliability, and source impact.

Common ingestion patterns include:

- batch ingestion: data copied on a schedule;
- streaming ingestion: events processed continuously;
- change data capture (CDC): transaction logs converted into change events;
- API ingestion: data pulled from REST, GraphQL, or vendor APIs;
- file ingestion: files landed in storage or moved via SFTP;
- event ingestion: producers publish directly into a broker or stream.

Important ingestion terms -- idempotency, backpressure, delivery semantics, checkpoint, watermark, schema drift -- describe how the system behaves when jobs fail, networks drop, events duplicate, or data arrives late. Section 2 defines each in depth.

Popular tools: Airbyte, Kafka, Debezium; Section 2 compares the full field.

## Storage: Where Data Lives

Storage systems determine how data is retained, queried, and governed, across operational databases and the warehouse/lake/lakehouse categories distinguished above.

Important storage terms include:

- object storage: cloud storage for files (S3, ADLS, GCS);
- Parquet: a columnar file format widely used for analytics;
- partitioning: organizing data by date or region to speed access;
- table format: a metadata layer (Delta Lake, Iceberg, Hudi) that manages files as tables;
- schema evolution: controlled change to a table's structure;
- retention: rules for how long data is kept.

Popular tools: Snowflake, S3, Apache Iceberg; Section 3 compares the full field.

## Processing and Transformation: Turning Raw Data into Usable Data

Processing and transformation are distinguished under Common Confusions above; in practice they're linked -- Spark, SQL engines, warehouses, and stream processors provide the compute, while SQL, Python, dbt, or notebooks define the transformation logic.

Transformation includes cleaning, joining, deduplicating, standardizing, and aggregating. The central modeling question is grain -- what does one row represent? -- since many wrong metrics come from the wrong grain.

Important transformation terms include:

- ETL / ELT: extract-transform-load versus extract-load-transform;
- fact table: business events or measurements;
- dimension table: entities such as customers or products;
- data mart: a curated dataset for a business area;
- semantic layer: a controlled layer of business metrics;
- slowly changing dimension: tracking entity attributes over time.

Popular tools: SQL, dbt, Spark; Section 4 compares the full field.

## Orchestration: Making Workflows Run

Orchestration controls when and how data jobs run: dependencies, schedules, retries, backfills, parameters, and alerts.

The key concept is the DAG (directed acyclic graph): tasks and dependencies, such as a revenue mart waiting on orders, payments, and refunds to arrive and pass checks.

Important orchestration terms include:

- task: one unit of work;
- dependency: a condition that must be met before another task runs;
- schedule: the time or event that starts a workflow;
- sensor: a check that waits for a file, partition, or event;
- backfill: rerunning past periods;
- SLA/SLO: an expected service level, such as freshness by a set time.

Popular tools: Airflow, Dagster, Prefect; Section 5 compares the full field.

## Quality, Reliability, and Observability

Data quality asks whether data is fit for use; data reliability asks whether quality holds up in production; and observability asks whether the team can see what the system is doing and diagnose failures quickly.

Common quality dimensions include completeness, validity, uniqueness, consistency, timeliness, accuracy, and integrity.

Important terms include:

- freshness: how up to date the data is;
- completeness: whether expected records or partitions are present;
- reconciliation: comparing outputs against an authoritative source;
- anomaly detection: detecting unusual changes in volume, values, or distributions;
- data incident: a production issue that affects trust or downstream use;
- runbook: a documented response procedure.

Popular tools: dbt tests, Great Expectations, custom checks; Section 6 compares the full field.

## Metadata, Lineage, Governance, and Security

Metadata is data about data -- schemas, owners, freshness, sensitivity, usage, lineage -- and without it, platforms become hard to trust even when pipelines run. Lineage shows where data came from and how it changed; governance defines ownership, access, and approved use; security protects data from unauthorized access or misuse.

Important terms include:

- data catalog: a searchable inventory of datasets;
- owner: the person or team accountable for a data asset;
- data contract: an agreement between producers and consumers about schema, meaning, freshness, and quality;
- classification: labeling data by sensitivity or policy;
- masking: hiding sensitive values while preserving usability;
- least privilege: giving users only the access they need.

Popular tools: DataHub, Unity Catalog, Apache Atlas; Section 7 compares the full field.

## Serving: Making Data Useful

Serving is the stage where data reaches consumers; the right pattern depends on who consumes it.

Business intelligence needs curated tables and fast queries; machine learning needs training data and features; applications need low-latency APIs or caches; and reverse ETL pushes modeled data back into tools such as CRMs.

Important serving terms include:

- BI mart: a curated dataset for reporting;
- feature store: a system for managing reusable machine learning features;
- reverse ETL: sending warehouse data back to operational SaaS tools;
- cache: a fast storage layer for repeated low-latency reads.

Popular tools: Tableau, Feast, Redis, spanning BI, features, and low-latency serving; Section 7 compares the full field.

## What Data Engineers Build

In practice, data engineers build and operate every system named above. In small organizations, one person may own all of it; in larger ones, the work splits across platform, analytics, and machine learning engineers, plus reliability and governance specialists.

## Data Engineering Compared with Related Roles

The table below distinguishes the questions and outputs owned by adjacent disciplines.

::: {#tbl:related-roles}
Table: Data engineering compared with related roles.

| Role | Main question | Typical output |
| --- | --- | --- |
| Data engineer | How do we make data reliable, available, and usable? | Pipelines, platforms, data models, quality checks |
| Analytics engineer | How do we model data for business reporting? | Curated tables, semantic models, metrics definitions |
| Data analyst | What happened, and what does it mean? | Reports, dashboards, analysis, recommendations |
| Data scientist | What can we predict, optimize, or infer? | Models, experiments, statistical analysis |
| Machine learning engineer | How do we deploy and operate models? | Model services, feature pipelines, monitoring |
| Database administrator | How do we keep databases performant and available? | Database tuning, backups, access management |
:::

These boundaries are not rigid -- the same team may own several. What matters is the flow of work: raw data must become trusted data before it can support high-quality analysis or automation.

## How to Read the Rest of This Guide

Sections 2 through 7 slow down and examine ingestion, storage, transformation, orchestration, quality, and governance/serving in turn; Section 8 collects cross-cutting practitioner topics such as security, observability, and cost; Sections 9-11 provide the learning path, glossary, and references.

## The Pipeline View

Most data engineering systems share a recurring flow -- create, ingest, store, transform, validate, serve -- surrounded by orchestration, observability, governance, cost, and security. A pipeline is the repeatable process that moves data through that flow; a basic one might:

1. extract yesterday's orders from a production database;
2. load them into a raw storage area;
3. remove duplicates and invalid rows;
4. join orders with customers and products;
5. calculate daily revenue;
6. publish a table used by a dashboard.

The pipeline is successful only if it produces the right result at the right time, can be rerun when necessary, and fails in a way that can be diagnosed.

## The Layered View

Many teams organize data by layers; names vary, but the ownership boundary
is useful: raw or bronze data preserves source evidence with minimal changes;
cleaned or silver data standardizes formats and removes obvious defects;
curated or gold data applies business meaning for analytics and applications;
and a serving layer optimizes a contract for a dashboard, feature store, or API.

This separates concerns: raw data supports auditability and reprocessing, cleaned data supports reuse, and curated data supports business meaning.

## The Contract View

A data pipeline is also a set of contracts:

- source systems promise certain fields and meanings;
- pipelines promise transformation logic and quality rules;
- output tables promise schemas, freshness, and semantic definitions;
- consumers promise expected usage patterns.

Many data failures happen when these contracts are implicit -- a source team renames a column, changes a timestamp timezone, or alters a status code's meaning. Good data engineering makes contracts explicit and testable.

## Common Data Sources

Different source types bring different constraints: application databases
bring schema changes; SaaS APIs add rate limits; event streams require
ordering and late-arrival handling; and logs, files, devices, and
third-party datasets each add their own retention, drift, or provenance
concerns. Ingestion is designed around those source-specific failure modes.

## Structured, Semi-Structured, and Unstructured Data

Structured data has a predictable schema, such as relational tables or stable
CSV. Semi-structured data has organization but a flexible shape (JSON, XML,
Avro, nested events) and usually needs schema inference. Unstructured data
(PDFs, images, audio, video) needs extraction, indexing, or embeddings before
joining with tabular data. Modern platforms increasingly need all three, such
as a support system joining account data, ticket events, and call
transcripts.

## Data Shape and Granularity {#sec01-grain}

Granularity describes what one record represents. In an orders table, one row might represent an order, an order line item, a shipment, a payment event, or a daily summary. Misunderstanding granularity is one of the most common causes of incorrect metrics.

Before building transformations, ask:

- What does one row represent?
- Is the table append-only, mutable, or a snapshot?
- What is the primary key?
- Can records arrive late or change after arrival?
- What timezone defines dates and reporting periods?
- Which fields are source facts and which are derived?

In the capstone, a trade fact represents one current trade identified by its
exchange, symbol, and source trade ID. An hourly bar represents the trades
for one exchange and symbol during one UTC hour. Its `trade_count` records
how many trades the bar summarizes.

```reportkit researchproblem
title: Illustrative example — Three bars can contain 48 trades
content: |
  Given: The opening dashboard shows three bars over the same asset and UTC interval as 48 trade facts.

  Trace: The fact table counts trade rows. The bar table groups those rows by UTC event hour.

  Result: The bar row count is three. Sum the bar trade counts to answer how many trades occurred.
```

## Checkpoint: Count Trades from Hourly Bars {#sec01-checkpoint-grain}

::: practice
**Practice.** A trusted fact table contains 48 BTCUSDT trades in a UTC interval.
Its hourly table contains three BTCUSDT bars for the same interval. A
dashboard runs `COUNT(*)` on the bars and labels the result “Trades.”

1. State what one row represents in each table. Explain the dashboard's result.
2. Write the measure the dashboard should use on the hourly table. Give the
   result you expect and the independent fact-table check you would run.
3. Name the boundary where you would correct the metric if the bar counts
   agree with the trade facts.

Hand in the grain statements, the measure, and the owner of the fix. This
reasoning exercise can be checked with the clean companion run and revisited
in the [lookback checkpoint](#sec04-checkpoint-lookback).
:::
