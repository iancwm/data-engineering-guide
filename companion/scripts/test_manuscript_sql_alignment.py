"""Compare the printed transformation SQL with the pinned DuckDB pipeline."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import duckdb

from load_raw import CORRECTIONS_PATH, FIXTURE_PATH
from run_all import DEFAULT_SCOPE, run_pipeline

MANUSCRIPT = Path(__file__).resolve().parents[2] / "manuscript" / "04-transformation-processing.md"


def printed_sql(label: str) -> str:
    manuscript = MANUSCRIPT.read_text(encoding="utf-8")
    match = re.search(
        rf"^::: \{{#{re.escape(label)}\}}\n.*?^```sql\n(?P<sql>.*?)^```",
        manuscript,
        re.MULTILINE | re.DOTALL,
    )
    if match is None:
        raise AssertionError(f"Missing SQL block for {label}")
    return match.group("sql").strip().removesuffix(";")


class ManuscriptSQLTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "output"
        self.database = self.output / "curated.duckdb"

    def test_printed_stage_selects_same_scoped_revisions_as_incremental_model(self) -> None:
        self.assertEqual(run_pipeline(self.output)["disposition"], "published")
        scope = replace(DEFAULT_SCOPE, lookback_minutes=30)
        result = run_pipeline(
            self.output, scope=scope, fixture_paths=(FIXTURE_PATH, CORRECTIONS_PATH), replay=True
        )
        self.assertEqual(result["disposition"], "published", result)
        sql = printed_sql("lst:sec04-deduplicate-trades")
        params = {"scope_start": scope.lower_bound, "scope_end": scope.end}
        with duckdb.connect(str(self.database), read_only=True) as con:
            con.execute("SET TimeZone = 'UTC'")
            # DuckDB 1.1.3's Python timestamp decoding would require pytz.
            # Compare explicit UTC text on both sides without extra dependencies.
            cursor = con.execute(
                f"""
                SELECT * REPLACE (event_timestamp::VARCHAR AS event_timestamp, ingested_at::VARCHAR AS ingested_at)
                FROM ({sql})
                """,
                params,
            )
            columns = [description[0] for description in cursor.description]
            self.assertTrue({"source_trade_id", "revision", "event_id", "price", "quantity"} <= set(columns))
            printed = cursor.fetchall()
            stored = con.execute(
                f"""
                SELECT {", ".join(columns)}
                FROM (SELECT * REPLACE (
                    event_timestamp::VARCHAR AS event_timestamp, ingested_at::VARCHAR AS ingested_at
                ) FROM fct_trades
                WHERE event_timestamp >= $scope_start AND event_timestamp < $scope_end
                )
                """,
                params,
            ).fetchall()
        self.assertCountEqual(printed, stored)
        self.assertEqual(len(printed), 24)
        by_key = {row[columns.index("source_trade_id")]: row for row in printed}
        self.assertEqual(by_key[100047][columns.index("revision")], 2)
        self.assertNotIn(100005, by_key)
        self.assertEqual([row["source_trade_id"] for row in result["deferred_revisions"]], [100005])

    def test_printed_bars_and_publication_agree_at_lateness_boundaries(self) -> None:
        first = self.root / "open.jsonl"
        late = self.root / "late.jsonl"

        def trade(key: int, event: str, receipt: str, price: str) -> dict:
            return {
                "exchange_name": "binance", "asset_symbol": "BTCUSDT",
                "source_trade_id": key, "event_timestamp": event, "received_at": receipt,
                "price": price, "quantity": "1.00",
            }

        first.write_text(
            json.dumps(trade(1, "2026-09-07T10:30:00Z", "2026-09-07T10:30:01Z", "10")) + "\n",
            encoding="utf-8",
        )
        late.write_text(
            "\n".join(
                json.dumps(row)
                for row in (
                    trade(2, "2026-09-07T10:59:59Z", "2026-09-07T11:10:00Z", "11"),
                    trade(3, "2026-09-07T11:00:00Z", "2026-09-07T11:00:02Z", "12"),
                    trade(4, "2026-09-07T10:30:00Z", "2026-09-07T10:30:02Z", "13"),
                )
            )
            + "\n",
            encoding="utf-8",
        )
        sql = printed_sql("lst:sec04-hourly-ohlcv")
        scope = replace(
            DEFAULT_SCOPE,
            start=datetime.fromisoformat("2026-09-07T10:00:00Z"),
            end=datetime.fromisoformat("2026-09-07T12:00:00Z"),
            lookback_minutes=0,
        )
        cases = (
            ("10:30:00", (first,), False, 1),
            ("11:14:59.999999", (first, late), False, 3),
            ("11:15:00", (first, late), True, 3),
            ("11:20:00", (first, late), True, 3),
        )
        for time, inputs, expected_final, expected_count in cases:
            with self.subTest(progress=time):
                current = replace(scope, progress=datetime.fromisoformat(f"2026-09-07T{time}Z"))
                report = run_pipeline(self.output, scope=current, fixture_paths=inputs, replay=True)
                self.assertEqual(report["disposition"], "published", report)
                with duckdb.connect(str(self.database), read_only=True) as con:
                    con.execute("SET TimeZone = 'UTC'")
                    con.execute("CREATE TEMP VIEW stg_trades AS SELECT * FROM fct_trades")
                    printed = con.execute(
                        f"SELECT * REPLACE (hour_start_utc::VARCHAR AS hour_start_utc) FROM ({sql})",
                        current.hourly_parameters(),
                    ).fetchall()
                    modeled = con.execute(
                        "SELECT * REPLACE (hour_start_utc::VARCHAR AS hour_start_utc) FROM fct_hourly_ohlcv"
                    ).fetchall()
                    actual = con.execute(
                        """
                        SELECT open_price, close_price, is_final, trade_count FROM fct_hourly_ohlcv
                        WHERE hour_start_utc = TIMESTAMPTZ '2026-09-07 10:00:00+00'
                        """
                    ).fetchone()
                    self.assertCountEqual(printed, modeled)
                    self.assertEqual(actual, (10, 10 if expected_count == 1 else 11, expected_final, expected_count))
                    boundary_trade = con.execute(
                        """
                        SELECT trade_count FROM fct_hourly_ohlcv
                        WHERE hour_start_utc = TIMESTAMPTZ '2026-09-07 11:00:00+00'
                        """
                    ).fetchone()
                    self.assertEqual(boundary_trade, None if expected_count == 1 else (1,))

    def test_progress_advances_eligibility_of_untouched_bars(self) -> None:
        initial = replace(DEFAULT_SCOPE, progress=datetime.fromisoformat("2026-09-07T02:30:00Z"))
        self.assertEqual(run_pipeline(self.output, scope=initial)["counts"]["eligible_bars"], 0)
        narrow = replace(DEFAULT_SCOPE, lookback_minutes=30)
        advanced = run_pipeline(self.output, scope=narrow, replay=True)
        self.assertEqual(advanced["counts"]["eligible_bars"], 3)
        self.assertEqual(advanced["counts"]["affected_hour_trade_count"], 32)
        with duckdb.connect(str(self.database), read_only=True) as con:
            self.assertEqual(
                con.execute("SELECT trade_count, is_final FROM fct_hourly_ohlcv ORDER BY hour_start_utc").fetchall(),
                [(16, True), (17, True), (15, True)],
            )


if __name__ == "__main__":
    unittest.main()
