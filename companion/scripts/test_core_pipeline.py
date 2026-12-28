"""Regression checks for the offline capstone's clean and persistent runs."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import duckdb

from build_models import scope_trade_diff
from load_raw import CORRECTIONS_PATH, FIXTURE_PATH
from run_all import DEFAULT_SCOPE, run_pipeline


def utc(value: str) -> datetime:
    return datetime.fromisoformat(value)


class CorePipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "output"
        self.database = self.output / "curated.duckdb"

    def run_case(self, *, replay: bool = True, **kwargs) -> dict:
        return run_pipeline(self.output, replay=replay, **kwargs)

    def query(self, sql: str) -> list[tuple]:
        with duckdb.connect(str(self.database), read_only=True) as con:
            con.execute("SET TimeZone = 'UTC'")
            return con.execute(sql).fetchall()

    def modeled(self) -> tuple:
        return (
            self.query(
                """
                SELECT exchange_name, asset_symbol, source_trade_id, revision, event_id,
                    event_timestamp::VARCHAR, price, quantity FROM fct_trades ORDER BY 1, 2, 3
                """
            ),
            self.query(
                """
                SELECT exchange_name, asset_symbol, hour_start_utc::VARCHAR, open_price,
                    high_price, low_price, close_price, total_quantity, trade_count, is_final
                FROM fct_hourly_ohlcv ORDER BY 1, 2, 3
                """
            ),
        )

    def fixture(self, name: str, rows: list[dict]) -> Path:
        path = self.root / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return path

    @staticmethod
    def trade(trade_id: int, event_time: str, **kwargs) -> dict:
        return {
            "exchange_name": "binance",
            "asset_symbol": "BTCUSDT",
            "source_trade_id": trade_id,
            "event_timestamp": event_time,
            "price": "10.00",
            "quantity": "1.00",
            **kwargs,
        }

    def test_clean_and_persistent_runs_preserve_baseline_and_grain(self) -> None:
        clean = self.run_case(replay=False)
        self.assertEqual(clean["disposition"], "published", clean)
        for key, expected in {
            "received": 49, "accepted": 49, "quarantined": 0, "identical_redeliveries": 1,
            "superseded_revisions": 0, "canonical": 48, "facts": 48, "bars": 3,
            "affected_hour_trade_count": 48,
        }.items():
            self.assertEqual(clean["counts"][key], expected, key)
        self.assertEqual(
            self.query(
                """
                SELECT count(*), count(DISTINCT attempt_id), count(DISTINCT event_id)
                FROM accepted_trade_attempts WHERE source_trade_id = 100005
                """
            ),
            [(2, 2, 1)],
        )
        self.assertEqual(
            self.query("SELECT count(*) FROM curated_trades WHERE source_trade_id = 100005"), [(1,)]
        )
        first = self.modeled()
        for scope in (DEFAULT_SCOPE, replace(DEFAULT_SCOPE, lookback_minutes=30)):
            rerun = self.run_case(scope=scope)
            self.assertEqual(rerun["disposition"], "published", rerun)
            self.assertEqual(clean["snapshot_id"], rerun["snapshot_id"])
            self.assertEqual(first, self.modeled())
        self.assertEqual(rerun["counts"]["scoped_facts"], 24)
        self.assertEqual(rerun["counts"]["affected_hour_trade_count"], 32)

    def test_correction_is_applied_once_and_older_resend_does_not_win(self) -> None:
        self.assertEqual(self.run_case()["disposition"], "published")
        correction_paths = (FIXTURE_PATH, CORRECTIONS_PATH)
        narrow_scope = replace(DEFAULT_SCOPE, lookback_minutes=30)
        narrow = self.run_case(scope=narrow_scope, fixture_paths=correction_paths)
        self.assertEqual(narrow["disposition"], "published", narrow)
        self.assertEqual(narrow["counts"]["identical_redeliveries"], 2)
        self.assertEqual(narrow["counts"]["superseded_revisions"], 2)
        self.assertEqual([row["source_trade_id"] for row in narrow["deferred_revisions"]], [100005])
        self.assertEqual(
            self.query(
                """
                SELECT source_trade_id, revision, price, quantity FROM fct_trades
                WHERE source_trade_id IN (100005, 100047) ORDER BY 1
                """
            ),
            [(100005, 1, Decimal("62000.90"), Decimal("0.0018")),
             (100047, 2, Decimal("62005.00"), Decimal("0.0129"))],
        )
        self.assertEqual(
            self.query(
                """
                SELECT total_quantity FROM fct_hourly_ohlcv
                WHERE hour_start_utc = TIMESTAMPTZ '2026-09-07 04:00:00+00'
                """
            ),
            [(Decimal("0.0430"),)],
        )

        backfill = replace(
            DEFAULT_SCOPE,
            start=utc("2026-09-07T02:00:00Z"),
            end=utc("2026-09-07T03:00:00Z"),
            lookback_minutes=0,
        )
        result = self.run_case(scope=backfill, fixture_paths=correction_paths)
        self.assertEqual(result["disposition"], "published", result)
        self.assertEqual(result["deferred_revisions"], [])
        self.assertEqual(
            self.query("SELECT revision, price FROM fct_trades WHERE source_trade_id = 100005"),
            [(2, Decimal("62010.25"))],
        )
        self.assertEqual(
            self.query(
                """
                SELECT high_price FROM fct_hourly_ohlcv
                WHERE hour_start_utc = TIMESTAMPTZ '2026-09-07 02:00:00+00'
                """
            ),
            [(Decimal("62010.25"),)],
        )
        published = self.modeled()
        self.assertEqual(self.run_case(fixture_paths=correction_paths)["disposition"], "published")
        self.assertEqual(self.modeled(), published)

        other_dir = self.root / "ordinary"
        self.assertEqual(run_pipeline(other_dir, replay=True)["disposition"], "published")
        broad = run_pipeline(other_dir, replay=True, fixture_paths=correction_paths)
        self.assertEqual(broad["disposition"], "published", broad)
        self.assertEqual(broad["deferred_revisions"], [])
        self.database = other_dir / "curated.duckdb"
        self.assertEqual(self.modeled(), published)

    def test_bootstrap_from_an_explicit_empty_interval_and_from_a_fresh_database(self) -> None:
        empty = replace(
            DEFAULT_SCOPE,
            start=utc("2026-09-07T00:00:00Z"),
            end=utc("2026-09-07T01:00:00Z"),
            lookback_minutes=0,
        )
        self.assertEqual(self.run_case(inject_failure="empty-candidate")["disposition"], "blocked")
        result = self.run_case(scope=empty)
        self.assertEqual(result["disposition"], "published", result)
        self.assertEqual(result["counts"]["received"], 49)
        self.assertEqual(result["counts"]["scoped_canonical"], 0)
        self.assertEqual(result["counts"]["facts"], 0)

        result = self.run_case()
        self.assertEqual(result["disposition"], "published", result)
        self.assertEqual(result["counts"]["facts"], 48)
        published = self.modeled()
        result = self.run_case(scope=empty)
        self.assertEqual(result["disposition"], "published", result)
        self.assertEqual(self.modeled(), published)

    def test_empty_candidate_and_mid_write_failure_keep_previous_publication(self) -> None:
        self.assertEqual(self.run_case()["disposition"], "published")
        tables = self.modeled()
        state = self.query("SELECT snapshot_id FROM publication_state")
        for fault in ("empty-candidate", "before-commit"):
            with self.subTest(fault=fault):
                report = self.run_case(
                    fixture_paths=(FIXTURE_PATH, CORRECTIONS_PATH), inject_failure=fault
                )
                self.assertEqual(report["disposition"], "blocked", report)
                self.assertEqual(self.query("SELECT snapshot_id FROM publication_state"), state)
                self.assertEqual(self.query("SELECT count(*) FROM accepted_trade_attempts"), [(49,)])
                self.assertEqual(self.modeled(), tables)
                if fault == "empty-candidate":
                    self.assertEqual(report["counts"]["scoped_canonical"], 48)
                    self.assertEqual(report["counts"]["scoped_facts"], 0)
                    self.assertEqual(report["counts"]["scoped_revision_differences"], 48)
                else:
                    self.assertEqual(report["error"], "Injected failure before commit")
        log = [json.loads(line) for line in (self.output / "runs.jsonl").read_text().splitlines()]
        self.assertEqual([entry["disposition"] for entry in log], ["published", "blocked", "blocked"])

    def test_invalid_and_unrankable_conflicts_block_publication(self) -> None:
        self.assertEqual(self.run_case()["disposition"], "published")
        published = self.modeled()
        invalid = self.fixture(
            "invalid.jsonl", [self.trade(3, "2026-09-07T03:30:00Z", price="-1")]
        )
        report = self.run_case(fixture_paths=(FIXTURE_PATH, invalid))
        self.assertEqual(report["disposition"], "blocked", report)
        self.assertEqual(report["counts"]["received"], 50)
        self.assertEqual(report["counts"]["accepted"], 49)
        self.assertEqual(report["counts"]["quarantined"], 1)
        self.assertEqual(report["quarantine"][0]["reason"], "invalid price")
        self.assertTrue((self.output / report["raw_landing"]).is_file())
        self.assertEqual(self.modeled(), published)

        conflict = self.fixture(
            "unranked.jsonl", [self.trade(100005, "2026-09-07T02:16:00Z", price="0.50")]
        )
        report = self.run_case(fixture_paths=(FIXTURE_PATH, conflict))
        self.assertEqual(report["disposition"], "blocked", report)
        self.assertIn("Conflicting payloads", report["error"])
        self.assertEqual(self.modeled(), published)

        time_change = self.fixture(
            "clock-change.jsonl", [self.trade(100005, "2026-09-07T03:16:00Z", revision=2)]
        )
        report = self.run_case(fixture_paths=(FIXTURE_PATH, time_change))
        self.assertEqual(report["disposition"], "blocked", report)
        self.assertIn("forbids event-time changes", report["error"])
        self.assertEqual(self.modeled(), published)

    def test_equal_count_stale_revision_fails_scope_comparison(self) -> None:
        self.assertEqual(self.run_case(fixture_paths=(FIXTURE_PATH, CORRECTIONS_PATH))["disposition"], "published")
        with duckdb.connect(str(self.database), read_only=True) as con:
            con.execute("CREATE TEMP TABLE stale AS SELECT * FROM fct_trades")
            con.execute("UPDATE stale SET revision = 1, price = 62000.90 WHERE source_trade_id = 100005")
            self.assertEqual(con.execute("SELECT count(*) FROM stale").fetchone()[0], 48)
            self.assertEqual(scope_trade_diff(con, "curated_trades", "stale"), 2)

    def test_lock_rejects_a_second_writer(self) -> None:
        self.output.mkdir()
        with closing(sqlite3.connect(self.output / ".writer.sqlite3")) as writer:
            writer.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(RuntimeError, "already using"):
                self.run_case()
        self.assertEqual(self.run_case()["disposition"], "published")

    def test_writer_lock_is_released_when_process_exits_before_commit(self) -> None:
        self.output.mkdir()
        script = (
            "import sqlite3, sys\n"
            "writer = sqlite3.connect(sys.argv[1])\n"
            "writer.execute('BEGIN IMMEDIATE')\n"
            "print('locked', flush=True)\n"
            "sys.stdin.read()\n"
        )
        with subprocess.Popen(
            [sys.executable, "-c", script, str(self.output / ".writer.sqlite3")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        ) as child:
            self.assertEqual(child.stdout.readline().strip(), "locked")
            try:
                with self.assertRaisesRegex(RuntimeError, "already using"):
                    self.run_case()
            finally:
                child.kill()
                child.wait(timeout=5)
        self.assertEqual(self.run_case()["disposition"], "published")


if __name__ == "__main__":
    unittest.main()
