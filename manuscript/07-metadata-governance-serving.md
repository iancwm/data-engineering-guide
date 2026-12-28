# Section 7 - Metadata, Governance, and Serving Data

Metadata is data about data. It describes schemas, owners, definitions, freshness, quality, sensitivity, lineage, and usage. Governance is the set of policies, roles, processes, and tools used to manage data responsibly.

Governance is broader than data quality. Data quality asks whether data is fit for use. Governance asks who owns it, who can access it, what it means, how long it should be retained, how changes are approved, and whether its use is compliant with policy and law.

Good governance is practical. It should make the right thing easy. If governance is only a committee, a spreadsheet, or a gatekeeping process, teams will route around it. If governance is embedded into catalogs, contracts, access controls, tests, lineage, and documentation, it becomes part of normal engineering work.

## Data Catalogs

A data catalog helps users discover and understand data assets. A useful catalog answers:

- What datasets exist?
- Who owns them?
- What do fields mean?
- How fresh is the data?
- Can I trust it?
- Who uses it?
- Is it approved for my use case?

Catalogs fail when they become stale documentation. They work best when integrated with pipelines, access controls, tests, and lineage systems.

A useful catalog contains both technical metadata and business metadata. The metadata table shows the kinds of context a reader should expect to find together.

::: {#tbl:metadata-types}
Table: Metadata types and examples.

| Metadata type | Examples |
| --- | --- |
| Technical metadata | schema, column types, table location, partitions, refresh time |
| Operational metadata | owners, job status, test results, freshness, incident history |
| Business metadata | descriptions, glossary terms, metric definitions, certified datasets |
| Governance metadata | sensitivity classification, access policy, retention rule, approved use |
:::

## Lineage

Lineage shows where data came from and how it was transformed. It can be column-level, table-level, job-level, or report-level.

Lineage is valuable for:

- impact analysis before changing a source field;
- root cause analysis after a data incident;
- regulatory auditability;
- understanding metric definitions;
- identifying unused or duplicated assets.

Lineage is most valuable when tied to action. If a source column changes, lineage should help identify affected ingestion jobs, staging models, fact tables, dashboards, machine learning features, and consumers. If a quality alert fires, lineage should help trace the issue upstream and communicate impact downstream.

The lineage figure makes that impact path concrete by connecting upstream data assets, transformations, and downstream consumers.

[[REPORTKIT-VISUAL:fig:sec07-lineage]]

## Governance

Governance includes ownership, access control, quality expectations, retention, privacy, definitions, and compliance.

Good governance is practical. It should make the right thing easy, not merely add approval steps. For example, a governed platform might automatically classify sensitive columns, apply access policies, and show approved datasets in a catalog.

Core governance questions include:

- Who owns this dataset?
- What does each critical field mean?
- Which dataset is the source of truth?
- Who is allowed to access it?
- Does it contain sensitive or regulated data?
- How long should it be retained?
- What downstream assets depend on it?
- What changes require review?
- What quality level is promised to consumers?

## Data Contracts {#sec07-data-contracts}

A data contract is an agreement between data producers and data consumers. It defines expectations about schema, data types, semantics, freshness, ownership, compatibility, and quality.

Data contracts are useful because many data failures originate upstream. A software team may rename a field, change a status code, alter an event payload, or stop populating a timestamp. If those changes are not communicated, pipelines break downstream.

A practical contract may include:

- dataset or event name;
- owner and contact path;
- schema and data types;
- field descriptions and semantic definitions;
- primary keys or event identifiers;
- freshness or delivery expectations;
- allowed schema evolution rules;
- quality expectations;
- deprecation process;
- examples of valid records.

Contracts should be version-controlled and tested where possible. The goal is not bureaucracy. The goal is to make producer-consumer expectations explicit before production data breaks.

The table below summarizes that boundary. Each example refers to a field in the curated-trades contract.

::: {#tbl:sec07-data-contract-boundary}
Table: The data contract as a shared boundary between producer commitments and consumer expectations.

| Side | What it states | Example field |
| --- | --- | --- |
| Producer commits | Schema, grain, and ownership | `owner`, `grain`, `fields` |
| Checks enforce | Freshness, quality, and compatibility rules | `freshness`, `quality`, `compatibility` |
| Consumer can depend on | A stable, testable shape and a defined change process | `change_policy` |
:::

```reportkit principle
title: Key concept — The contract starts at trade grain
content: |
  Definition: A curated trade row represents one current valid revision of a logical trade key.

  Decision: Check keys and chosen revisions at that boundary, after accounting for duplicate attempts.

  Takeaway: The fixture has 49 accepted deliveries and 48 unique trades. Both counts can be right.
```

Apply that difference in the [interval reconciliation checkpoint](#sec06-checkpoint-reconciliation).

**Illustrative.** The listing below is an editable policy example, available
as `companion/contracts/curated_trades.yml` in this repository. The local
companion tests the trade key and modeled values. The five-minute service
target and change policy are examples for a deployed pipeline.

::: {#lst:sec07-data-contract}
Listing: Versioned curated-trades data contract.

```yaml
name: curated_trades
version: 1.0.0
owner: market-data-platform
grain: one current valid trade per unique key
freshness:
  target: 5 minutes
  from: durable landing time
  to: time the curated revision becomes queryable
classification: internal
compatibility: backward-compatible additions only
quality:
  unique_key: [exchange_name, asset_symbol, source_trade_id]
  rules:
    - key fields and event_timestamp are required
    - price and quantity are required and positive
fields:
  event_timestamp: {type: timestamp, timezone: UTC}
  price: {type: decimal, unit: USDT per BTC}
  quantity: {type: decimal, unit: BTC}
change_policy:
  breaking_change: require a new major version
  migration_window: keep the previous contract usable
  owner_notice: notify affected owners before deployment
```
:::

The contract gives the producer, consumer, and quality checks a shared
definition. Identical redeliveries collapse to one trade. The synthetic
fixture selects the latest valid source revision by explicit revision
order. Conflicting payloads that cannot be ordered safely require review.

An optional research input has a different contract from `curated_trades`.
The following compact example makes its clocks and correction rule explicit;
it does not change the BTCUSDT table's meaning or promise that today's table
can reproduce an earlier view.

::: {#tbl:sec07-pit-contract}
Table: Point-in-time research input contract fields.

| Contract field | Meaning in this example |
| --- | --- |
| `owner` | Research-data engineering owns schema, clock definitions, and correction handling. |
| `grain` | One immutable input row per `record_id`; a `kind`-specific logical key identifies the observation or reference-data object. |
| Event time | `event_at` comes from the source price or feed record. |
| Receipt | `received_at` is the UTC ingestion gateway's durable receipt time. |
| Availability | `available_at` is the UTC commit time when the validated revision becomes queryable. The query uses `available_at <= decision_at`. |
| Effective interval | For a mapping or membership row, include `effective_from` and exclude `effective_to`. Apply the interval as visible in the selected revision. |
| Period | `period_end` describes the fundamental observation period. Publication and availability have their own timestamps. |
| Availability target | Validate and expose a received record within 10 minutes of `received_at`; report misses against this target. |
| Correction policy | Append a new `revision_id`; retain prior versions and their availability times for replay. |
:::

The [point-in-time selection example](#sec04-point-in-time) applies these
clock rules, and the [optional specialization](#sec09-specialization)
tests what breaks when the latest revision is used for an earlier decision.
For production, also document the origin and precision of the clocks,
retention, access, and recovery ownership.

## Access, Classification, and Retention

Governance also includes protecting sensitive data. Data may include personal information, payment details, health records, credentials, confidential business information, or regulated investment data.

Practical controls include:

- classifying sensitive columns;
- granting access by role and purpose;
- masking or tokenizing sensitive values;
- applying row-level or column-level security;
- encrypting data at rest and in transit;
- auditing access;
- defining retention and deletion rules;
- creating safe development datasets.

Security and compliance are discussed further in Section 8, but they are not separate from governance. A catalog that knows sensitivity, ownership, and lineage is much more useful than one that lists table names only.

## Governance Tooling Landscape

The governance-tooling table maps common policy and discovery responsibilities to representative choices.

::: {#tbl:governance-tooling}
Table: Governance and metadata tooling categories.

| Tool category | Purpose | Examples |
| --- | --- | --- |
| Catalogs | Search, describe, and certify data assets | DataHub, OpenMetadata, Amundsen, Alation, Collibra |
| Lineage tools | Trace upstream and downstream dependencies | dbt docs, OpenLineage, Marquez, DataHub |
| Policy and access control | Govern permissions and sensitive fields | Unity Catalog, Lake Formation, Apache Ranger, cloud IAM |
| Contract and schema tools | Manage producer-consumer expectations | schema registries, event schemas, contract tests |
| Glossary and metric layers | Standardize business meaning | semantic layers, BI metric stores, catalog glossaries |
:::

## Serving Data for Analytics, Machine Learning, and Applications {#sec07-serving-contract}

Serving is the final stage where data becomes available to consumers. Different consumers need different serving patterns.

## Business Intelligence

Business intelligence tools need curated, well-modeled, queryable data. BI serving often uses warehouses, semantic layers, cubes, extracts, or dashboards connected to marts.

Important BI concerns include:

- consistent metric definitions;
- reasonable dashboard performance;
- understandable dimensions and filters;
- row-level security;
- documentation;
- freshness indicators.

## Machine Learning

Machine learning workflows need training data, features, labels, model outputs, and monitoring data. The same feature logic may need to run in batch for training and at low latency for prediction.

Feature stores help manage reusable features, but they do not remove the need for careful data engineering. Feature quality, point-in-time correctness, leakage prevention, and training-serving consistency are central concerns.

## Operational Applications

Some data products serve applications directly. Examples include recommendation APIs, fraud scoring systems, customer 360 views, inventory availability services, and personalization engines.

Application serving usually requires lower latency and stronger availability than analytical serving. Data may need to be pushed into caches, search indexes, key-value stores, or APIs designed for operational reads.

The capstone serves `fct_hourly_ohlcv` at one bar per exchange, asset, and
UTC event hour `[hour_start, hour_end)`. A dashboard can use published
finalized bars and show the latest final hour and its refresh time. A model
may need historical revisions and a point-in-time slice, and an application
API may need a separate low-latency projection. The
[stale-dashboard checkpoint](#sec08-stale-dashboard) compares the delivered
view with the latest publishable data.

**Common beginner mistakes.** Cataloguing tables without an accountable owner,
treating a schema as if it defines business meaning, granting raw-layer access
by default, and changing a contract without a compatibility window all shift
risk to downstream consumers without making it visible.

## Checkpoint: Is This Change Backward-Compatible? {#sec07-schema-compatibility}

::: practice
**Design exercise.** An hourly volume model sums `curated_trades.quantity`
and serves the result as BTC. For one hour, its trades total 2 BTC. The
producer proposes replacing `quantity` with `base_quantity` expressed in
satoshis. One BTC is 100,000,000 satoshis.

1. Under the [curated-trades contract](#sec07-data-contracts), can the new
   schema replace the current one? Explain which promises change.
2. Predict the result for three consumers: the unchanged
   `SUM(quantity)`, a rename-only `SUM(base_quantity)` still labeled BTC,
   and a unit-aware sum that converts satoshis back to BTC. Include the error
   or value shown for each branch.
3. Write the version decision, the migration-window plan, and who must be
   notified before deployment. State the before/after check that proves the
   migrated hourly volume still means BTC.

Submit the three branch results and the rollout decision. Compare them with
the Section 7 answer in `companion/exercises/README.md`.
:::

```reportkit decisionpoint
title: Check yourself — Predict a unit change at serving
content: |
  Question: A publisher renames a BTC quantity field and stores the replacement values in satoshis.

  Predict: What happens to a consumer that switches the field name but keeps its BTC label?

  Answer: It displays a value 100 million times too large. Convert the units and verify the contract before the change ships.
```

## Further Learning {#sec07-further-learning}

These sources go deeper on specific claims made in this section and are
separate from the Section 11 bibliography, which covers the guide's core
texts.

- DataHub Project. [DataHub's catalog and metadata documentation](https://datahubproject.io/docs/) describes how a catalog stays integrated with pipelines and lineage instead of becoming the stale documentation this section warns against. Accessed 18 September 2026.
- OpenLineage. [OpenLineage's lineage event and facet specification](https://openlineage.io/docs/) documents how the column-, table-, and job-level lineage described in this section is captured and shared across tools in practice. Accessed 18 September 2026.
- OpenMetadata. [OpenMetadata's discovery, lineage, and governance documentation](https://docs.open-metadata.org/) shows an open-source implementation of the catalog, lineage, and classification concerns this section describes together. Accessed 18 September 2026.
- Databricks. [Unity Catalog's access-control documentation](https://docs.databricks.com/en/data-governance/unity-catalog/index.html) details the row-level and column-level security controls named under Access, Classification, and Retention. Accessed 18 September 2026.
- DAMA International. [*DAMA-DMBOK: Data Management Body of Knowledge*](https://www.dama.org/cpages/body-of-knowledge). 2nd ed. Technics Publications, 2017.
