"""Apply one bounded refresh and validate the candidate publication in DuckDB."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import duckdb

HOUR = timedelta(hours=1)
TRADE_COLUMNS = """
    exchange_name, asset_symbol, source_trade_id, revision, event_id,
    event_timestamp, price, quantity
"""
FINALIZATION_CONDITION = """
hour_start_utc + INTERVAL '1 hour' + $grace_minutes * INTERVAL '1 minute' <= $progress_utc
""".strip()

# The book's Hourly OHLCV listing reads the model at its logical staging
# grain. The local implementation materializes that grain as fct_trades.
HOURLY_SQL = f"""
WITH candidate_hours AS (
    SELECT *
    FROM fct_trades
    WHERE event_timestamp >= $scope_start AND event_timestamp < $scope_end
), bars AS (
    SELECT
        exchange_name,
        asset_symbol,
        date_trunc('hour', event_timestamp) AS hour_start_utc,
        arg_min(price, (event_timestamp, source_trade_id)) AS open_price,
        max(price) AS high_price,
        min(price) AS low_price,
        arg_max(price, (event_timestamp, source_trade_id)) AS close_price,
        sum(quantity) AS total_quantity,
        count(*) AS trade_count
    FROM candidate_hours
    GROUP BY 1, 2, 3
)
SELECT *, {FINALIZATION_CONDITION} AS is_final
FROM bars
"""


@dataclass(frozen=True)
class RunScope:
    start: datetime
    end: datetime
    lookback_minutes: int
    progress: datetime
    grace_minutes: int

    def __post_init__(self) -> None:
        for timestamp in (self.start, self.end, self.progress):
            if timestamp.utcoffset() != timedelta(0):
                raise ValueError("Run start, end, and progress must be explicit UTC timestamps")
        if self.start >= self.end:
            raise ValueError("Run start must precede run end")
        if min(self.lookback_minutes, self.grace_minutes) < 0:
            raise ValueError("Lookback and grace must be nonnegative")

    @property
    def lower_bound(self) -> datetime:
        return self.start - timedelta(minutes=self.lookback_minutes)

    @property
    def bar_bounds(self) -> tuple[datetime, datetime]:
        first_hour = self.lower_bound.replace(minute=0, second=0, microsecond=0)
        last_hour = self.end.replace(minute=0, second=0, microsecond=0)
        if self.end != last_hour:
            last_hour += HOUR
        return first_hour, last_hour

    def hourly_parameters(self) -> dict:
        first_hour, last_hour = self.bar_bounds
        return {
            "scope_start": first_hour,
            "scope_end": last_hour,
            "grace_minutes": self.grace_minutes,
            "progress_utc": self.progress,
        }


def count(con: duckdb.DuckDBPyConnection, table: str) -> int:
    return con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def scope_trade_diff(con: duckdb.DuckDBPyConnection, left: str, right: str) -> int:
    """Compare logical keys and revision values in both directions, including duplicates."""
    return con.execute(
        f"""
        WITH lhs AS (SELECT {TRADE_COLUMNS} FROM {left}),
             rhs AS (SELECT {TRADE_COLUMNS} FROM {right})
        SELECT count(*) FROM (
            (SELECT * FROM lhs EXCEPT ALL SELECT * FROM rhs)
            UNION ALL
            (SELECT * FROM rhs EXCEPT ALL SELECT * FROM lhs)
        )
        """
    ).fetchone()[0]


def refresh_models(
    con: duckdb.DuckDBPyConnection,
    scope: RunScope,
    counts: dict,
    *,
    has_publication: bool,
    inject_failure: str | None = None,
) -> None:
    """Refresh fact scope and affected bars, keeping prior output outside the run scope."""
    parameters = [scope.lower_bound, scope.end]
    con.execute(
        """
        CREATE TEMP TABLE expected_trades AS
        SELECT * FROM incoming_curated WHERE event_timestamp >= ? AND event_timestamp < ?
        """,
        parameters,
    )
    con.execute("CREATE TEMP TABLE candidate_trades AS SELECT * FROM expected_trades")
    if inject_failure == "empty-candidate":
        con.execute("DELETE FROM candidate_trades")

    counts["scoped_canonical"] = count(con, "expected_trades")
    counts["scoped_facts"] = count(con, "candidate_trades")
    counts["scoped_revision_differences"] = scope_trade_diff(con, "expected_trades", "candidate_trades")
    if counts["scoped_revision_differences"]:
        raise ValueError("Candidate facts do not match the scoped canonical keys and revisions")

    if has_publication:
        con.execute("DELETE FROM fct_trades WHERE event_timestamp >= ? AND event_timestamp < ?", parameters)
        con.execute("INSERT INTO fct_trades SELECT * FROM candidate_trades")
    else:
        con.execute("CREATE OR REPLACE TABLE fct_trades AS SELECT * FROM candidate_trades")

    con.execute(
        """
        CREATE TEMP TABLE published_scope AS
        SELECT * FROM fct_trades WHERE event_timestamp >= ? AND event_timestamp < ?
        """,
        parameters,
    )
    if scope_trade_diff(con, "expected_trades", "published_scope"):
        raise ValueError("Refreshed facts do not match the scoped canonical keys and revisions")

    con.execute("CREATE TEMP TABLE candidate_bars AS " + HOURLY_SQL, scope.hourly_parameters())
    hour_bounds = list(scope.bar_bounds)
    if has_publication:
        con.execute(
            "DELETE FROM fct_hourly_ohlcv WHERE hour_start_utc >= ? AND hour_start_utc < ?",
            hour_bounds,
        )
        con.execute("INSERT INTO fct_hourly_ohlcv SELECT * FROM candidate_bars")
    else:
        con.execute("CREATE OR REPLACE TABLE fct_hourly_ohlcv AS SELECT * FROM candidate_bars")

    # Even a narrow refresh advances the publication's time policy for older
    # bars. Their measures still come from the last committed scoped refresh.
    con.execute(
        f"UPDATE fct_hourly_ohlcv SET is_final = {FINALIZATION_CONDITION}",
        {"progress_utc": scope.progress, "grace_minutes": scope.grace_minutes},
    )

    expected_bar_facts = con.execute(
        """
        SELECT count(*) FROM fct_trades WHERE event_timestamp >= ? AND event_timestamp < ?
        """,
        hour_bounds,
    ).fetchone()[0]
    scoped_bar_trade_count = con.execute(
        "SELECT coalesce(sum(trade_count), 0) FROM candidate_bars"
    ).fetchone()[0]
    counts["affected_hour_facts"] = expected_bar_facts
    counts["affected_hour_trade_count"] = scoped_bar_trade_count
    if expected_bar_facts != scoped_bar_trade_count:
        raise ValueError("Affected hours do not reconcile to their complete fact membership")

    bar_differences = con.execute(
        """
        WITH fact_counts AS (
            SELECT exchange_name, asset_symbol,
                date_trunc('hour', event_timestamp) AS hour_start_utc, count(*) AS trade_count
            FROM fct_trades GROUP BY 1, 2, 3
        ), mismatches AS (
            (SELECT * FROM fact_counts EXCEPT ALL
                SELECT exchange_name, asset_symbol, hour_start_utc, trade_count FROM fct_hourly_ohlcv)
            UNION ALL
            (SELECT exchange_name, asset_symbol, hour_start_utc, trade_count FROM fct_hourly_ohlcv
                EXCEPT ALL SELECT * FROM fact_counts)
        )
        SELECT count(*) FROM mismatches
        """
    ).fetchone()[0]
    if bar_differences:
        raise ValueError("Published bar grain or counts do not reconcile to fact membership")

    counts["facts"] = count(con, "fct_trades")
    counts["bars"] = count(con, "fct_hourly_ohlcv")
    counts["eligible_bars"] = con.execute(
        "SELECT count(*) FROM fct_hourly_ohlcv WHERE is_final"
    ).fetchone()[0]


def deferred_revisions(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Identify canonical revisions outside the committed fact state for explicit repair."""
    rows = con.execute(
        """
        SELECT c.exchange_name, c.asset_symbol, c.source_trade_id,
            c.event_timestamp::VARCHAR, c.attempt_id, c.revision, f.revision
        FROM incoming_curated c
        LEFT JOIN fct_trades f USING (exchange_name, asset_symbol, source_trade_id)
        WHERE c.event_id IS DISTINCT FROM f.event_id
        ORDER BY c.exchange_name, c.asset_symbol, c.source_trade_id
        """
    ).fetchall()
    return [
        {
            "exchange_name": exchange,
            "asset_symbol": asset,
            "source_trade_id": trade,
            "event_timestamp": event_time,
            "attempt_id": attempt,
            "canonical_revision": canonical,
            "published_revision": published,
        }
        for exchange, asset, trade, event_time, attempt, canonical, published in rows
    ]
