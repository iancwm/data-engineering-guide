"""Run the clean or persistent offline trade pipeline against explicit UTC bounds."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from build_curated import quarantine, stage_attempts, stage_current_trades
from build_models import RunScope, count, deferred_revisions, refresh_models
from load_raw import CORRECTIONS_PATH, FIXTURE_PATH, OUTPUT_DIR, capture_snapshot

DEFAULT_SCOPE = RunScope(
    start=datetime(2026, 9, 7, 4, tzinfo=timezone.utc),
    end=datetime(2026, 9, 7, 5, tzinfo=timezone.utc),
    lookback_minutes=3 * 24 * 60,
    progress=datetime(2026, 9, 7, 5, 15, tzinfo=timezone.utc),
    grace_minutes=15,
)


def _has_publication(con: duckdb.DuckDBPyConnection) -> bool:
    return con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'publication_state'"
    ).fetchone()[0] != 0


def _compare_source_snapshot(con: duckdb.DuckDBPyConnection) -> None:
    missing_attempts = con.execute(
        """
        SELECT count(*) FROM accepted_trade_attempts old
        ANTI JOIN incoming_accepted new USING (attempt_id)
        """
    ).fetchone()[0]
    if missing_attempts:
        raise ValueError(
            f"Input snapshot omitted {missing_attempts} previously accepted attempts; "
            "include the earlier source batch"
        )


def _build(
    database: Path,
    parquet: Path,
    scope: RunScope,
    report: dict,
    inject_failure: str | None,
) -> None:
    with duckdb.connect(str(database)) as con:
        con.execute("SET TimeZone = 'UTC'")
        con.execute("BEGIN TRANSACTION")
        try:
            stage_attempts(con, parquet)
            counts = report["counts"]
            counts["received"] = count(con, "raw_snapshot")
            counts["accepted"] = count(con, "incoming_accepted")
            report["quarantine"] = quarantine(con)
            counts["quarantined"] = len(report["quarantine"])
            if counts["received"] != counts["accepted"] + counts["quarantined"]:
                raise ValueError("Received attempts do not reconcile to accepted and quarantined attempts")
            if report["quarantine"]:
                raise ValueError("Invalid attempts quarantined; inspect their payload references and reasons")

            stage_current_trades(con)
            counts["canonical"] = count(con, "incoming_curated")
            unique_envelopes = con.execute("SELECT count(DISTINCT event_id) FROM incoming_accepted").fetchone()[0]
            counts["identical_redeliveries"] = counts["accepted"] - unique_envelopes
            counts["superseded_revisions"] = unique_envelopes - counts["canonical"]

            has_publication = _has_publication(con)
            if has_publication:
                _compare_source_snapshot(con)
            refresh_models(con, scope, counts, has_publication=has_publication, inject_failure=inject_failure)
            report["deferred_revisions"] = deferred_revisions(con)
            con.execute("CREATE OR REPLACE TABLE accepted_trade_attempts AS SELECT * FROM incoming_accepted")
            con.execute("CREATE OR REPLACE TABLE curated_trades AS SELECT * FROM incoming_curated")
            con.execute(
                """
                CREATE OR REPLACE TABLE publication_state AS
                SELECT ?::VARCHAR AS snapshot_id, ?::TIMESTAMPTZ AS scope_start,
                    ?::TIMESTAMPTZ AS scope_end, ?::TIMESTAMPTZ AS progress_utc,
                    ?::INTEGER AS grace_minutes
                """,
                [report["snapshot_id"], scope.lower_bound, scope.end, scope.progress, scope.grace_minutes],
            )
            if inject_failure == "before-commit":
                raise ValueError("Injected failure before commit")
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise


def run_pipeline(
    output_dir: Path,
    *,
    scope: RunScope = DEFAULT_SCOPE,
    fixture_paths: tuple[Path, ...] = (FIXTURE_PATH,),
    replay: bool = False,
    inject_failure: str | None = None,
) -> dict:
    """Capture a snapshot and publish under a single-writer lock, returning a run report."""
    output_dir.mkdir(parents=True, exist_ok=True)
    # An immediate transaction holds the local writer lock without modifying
    # its database. Closing the connection or exiting the process releases it.
    with closing(sqlite3.connect(output_dir / ".writer.sqlite3", timeout=0, isolation_level=None)) as lock:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                raise RuntimeError(f"A companion writer is already using {output_dir}") from exc
            raise

        report = {
            "mode": "persistent" if replay else "clean",
            "run_start": scope.start.isoformat(),
            "run_end": scope.end.isoformat(),
            "scope_start": scope.lower_bound.isoformat(),
            "scope_end": scope.end.isoformat(),
            "lookback_minutes": scope.lookback_minutes,
            "progress_utc": scope.progress.isoformat(),
            "grace_minutes": scope.grace_minutes,
            "snapshot_id": None,
            "counts": {},
        }
        database = output_dir / "curated.duckdb"
        try:
            report["snapshot_id"], parquet = capture_snapshot(output_dir, fixture_paths)
            report["raw_landing"] = str(parquet.relative_to(output_dir))
            if replay:
                _build(database, parquet, scope, report, inject_failure)
            else:
                # Publish a clean rebuild only after it succeeds. The landing
                # snapshots stay available for audit and are never reset.
                with tempfile.TemporaryDirectory(dir=output_dir) as staged:
                    candidate_database = Path(staged) / database.name
                    _build(candidate_database, parquet, scope, report, inject_failure)
                    candidate_database.replace(database)
        except (duckdb.Error, OSError, ValueError) as exc:
            report["disposition"] = "blocked"
            report["error"] = str(exc)
        else:
            report["disposition"] = "published"
        run_json = json.dumps(report, sort_keys=True)
        with (output_dir / "runs.jsonl").open("a", encoding="utf-8") as log:
            log.write(run_json + "\n")
        return report


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="refresh the same database without resetting it")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--corrections", action="store_true", help="append the synthetic revision batch to the input snapshot")
    parser.add_argument("--start", type=datetime.fromisoformat, default=DEFAULT_SCOPE.start)
    parser.add_argument("--end", type=datetime.fromisoformat, default=DEFAULT_SCOPE.end)
    parser.add_argument("--lookback-minutes", type=int, default=DEFAULT_SCOPE.lookback_minutes)
    parser.add_argument("--progress", type=datetime.fromisoformat, default=DEFAULT_SCOPE.progress)
    parser.add_argument("--grace-minutes", type=int, default=DEFAULT_SCOPE.grace_minutes)
    parser.add_argument("--inject-failure", choices=("empty-candidate", "before-commit"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    fixture_paths = (FIXTURE_PATH, CORRECTIONS_PATH) if args.corrections else (FIXTURE_PATH,)
    try:
        scope = RunScope(args.start, args.end, args.lookback_minutes, args.progress, args.grace_minutes)
        report = run_pipeline(
            args.output_dir,
            scope=scope,
            fixture_paths=fixture_paths,
            replay=args.replay,
            inject_failure=args.inject_failure,
        )
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["disposition"] == "blocked":
        print(f"FAILED: {report['error']}", file=sys.stderr)
        return 1
    print("PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
