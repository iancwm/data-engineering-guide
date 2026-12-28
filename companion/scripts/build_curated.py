"""Validate raw attempts, account for duplicates, and select current trade revisions."""

from __future__ import annotations

from pathlib import Path

import duckdb

KEY_COLUMNS = "exchange_name, asset_symbol, source_trade_id"


def stage_attempts(con: duckdb.DuckDBPyConnection, parquet: Path) -> None:
    con.execute("CREATE TEMP TABLE raw_snapshot AS SELECT * FROM read_parquet(?)", [str(parquet)])
    con.execute(
        """
        CREATE TEMP TABLE validated_attempts AS
        WITH parsed AS (
            SELECT *, TRY_CAST(payload AS JSON) AS envelope FROM raw_snapshot
        ), fields AS (
            SELECT *,
                json_extract_string(envelope, '$.exchange_name') AS exchange_name,
                json_extract_string(envelope, '$.asset_symbol') AS asset_symbol,
                json_extract_string(envelope, '$.source_trade_id') AS trade_id_text,
                json_extract_string(envelope, '$.revision') AS revision_text,
                json_extract_string(envelope, '$.event_timestamp') AS event_time_text,
                TRY_CAST(json_extract_string(envelope, '$.price') AS DECIMAL(20, 8)) AS price,
                TRY_CAST(json_extract_string(envelope, '$.quantity') AS DECIMAL(20, 8)) AS quantity
            FROM parsed
        ), typed AS (
            SELECT *,
                CASE WHEN regexp_full_match(trade_id_text, '[0-9]+')
                    THEN TRY_CAST(trade_id_text AS BIGINT) END AS source_trade_id,
                CASE WHEN revision_text IS NULL AND NOT coalesce(json_exists(envelope, '$.revision'), false)
                    THEN 1
                    WHEN regexp_full_match(revision_text, '[0-9]+')
                    THEN TRY_CAST(revision_text AS BIGINT) END AS revision,
                CASE WHEN regexp_full_match(event_time_text, '.*(Z|[+]00:00)')
                    THEN TRY_CAST(event_time_text AS TIMESTAMPTZ) END AS event_timestamp
            FROM fields
        )
        SELECT attempt_id, fixture, line_number, ingested_at, landed_at, payload,
            exchange_name, asset_symbol, source_trade_id, revision, event_timestamp, price, quantity,
            CASE WHEN json_type(envelope) IS DISTINCT FROM 'OBJECT' THEN 'invalid JSON object'
                WHEN nullif(trim(exchange_name), '') IS NULL THEN 'missing exchange'
                WHEN nullif(trim(asset_symbol), '') IS NULL THEN 'missing asset'
                WHEN source_trade_id IS NULL THEN 'invalid trade identifier'
                WHEN revision IS NULL OR revision < 1 THEN 'invalid revision'
                WHEN event_timestamp IS NULL THEN 'invalid UTC event timestamp'
                WHEN price IS NULL OR price <= 0 THEN 'invalid price'
                WHEN quantity IS NULL OR quantity <= 0 THEN 'invalid quantity'
            END AS reason
        FROM typed
        """
    )
    con.execute(
        """
        CREATE TEMP TABLE incoming_accepted AS
        SELECT attempt_id, ingested_at, landed_at,
            sha256(to_json(struct_pack(
                exchange_name := exchange_name,
                asset_symbol := asset_symbol,
                source_trade_id := source_trade_id,
                revision := revision,
                event_timestamp := event_timestamp,
                price := price,
                quantity := quantity
            ))) AS event_id,
            exchange_name, asset_symbol, source_trade_id, revision, event_timestamp, price, quantity
        FROM validated_attempts WHERE reason IS NULL
        """
    )


def quarantine(con: duckdb.DuckDBPyConnection) -> list[dict]:
    rows = con.execute(
        """
        SELECT attempt_id, fixture, line_number, reason
        FROM validated_attempts WHERE reason IS NOT NULL ORDER BY fixture, line_number
        """
    ).fetchall()
    return [
        dict(attempt_id=attempt, fixture=fixture, line_number=line, reason=reason)
        for attempt, fixture, line, reason in rows
    ]


def stage_current_trades(con: duckdb.DuckDBPyConnection) -> None:
    # Wrong values with indistinguishable revision rank cannot be repaired by using receipt time.
    conflict = con.execute(
        f"""
        SELECT {KEY_COLUMNS}, revision FROM incoming_accepted
        GROUP BY {KEY_COLUMNS}, revision HAVING count(DISTINCT event_id) > 1
        ORDER BY {KEY_COLUMNS}, revision LIMIT 1
        """
    ).fetchone()
    if conflict:
        raise ValueError(f"Conflicting payloads for trade revision {conflict}")

    time_conflict = con.execute(
        f"""
        SELECT {KEY_COLUMNS} FROM incoming_accepted
        GROUP BY {KEY_COLUMNS} HAVING count(DISTINCT event_timestamp) > 1
        ORDER BY {KEY_COLUMNS} LIMIT 1
        """
    ).fetchone()
    if time_conflict:
        raise ValueError(f"Review required: this feed forbids event-time changes for trade {time_conflict}")

    con.execute(
        f"""
        CREATE TEMP TABLE incoming_curated AS
        SELECT * FROM incoming_accepted
        QUALIFY row_number() OVER (
            PARTITION BY {KEY_COLUMNS}
            ORDER BY revision DESC, ingested_at, attempt_id
        ) = 1
        """
    )
