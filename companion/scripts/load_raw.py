"""Capture an immutable local snapshot of delivery attempts and their payloads."""

from __future__ import annotations

import hashlib
import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

COMPANION_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = COMPANION_ROOT / "fixtures" / "trades_sample.jsonl"
CORRECTIONS_PATH = COMPANION_ROOT / "fixtures" / "trade_corrections.jsonl"
OUTPUT_DIR = COMPANION_ROOT / "output"


def _arrival_time(payload: str, fallback: datetime) -> datetime:
    # The original fixture is in observed order and has no receipt timestamps.
    try:
        received_at = json.loads(payload)["received_at"]
        value = datetime.fromisoformat(received_at)
        if value.utcoffset() == timedelta(0):
            return value
    except (KeyError, TypeError, ValueError):
        pass
    return fallback


def capture_snapshot(output_dir: Path, fixture_paths: tuple[Path, ...]) -> tuple[str, Path]:
    """Keep attempt identities across snapshots by hashing each immutable source file."""
    sources = [(path, path.read_bytes()) for path in fixture_paths]
    digests = [hashlib.sha256(data).hexdigest() for _, data in sources]
    snapshot = hashlib.sha256("".join(digests).encode("ascii")).hexdigest()
    raw_root = output_dir / "raw"
    raw_root.mkdir(exist_ok=True)
    destination = raw_root / snapshot
    parquet = destination / "attempts.parquet"
    if destination.is_dir():
        if not parquet.is_file() or not (destination / "manifest.jsonl").is_file():
            raise ValueError(f"Incomplete raw snapshot {snapshot}")
        return snapshot, parquet

    arrivals = datetime(2026, 9, 7, 5, tzinfo=timezone.utc)
    rows = []
    for (path, data), digest in zip(sources, digests):
        for line_number, payload in enumerate(data.decode("utf-8").splitlines(), start=1):
            if not payload.strip():
                continue
            receipt = _arrival_time(payload, arrivals)
            rows.append(
                (
                    f"{digest}:{line_number}",
                    path.name,
                    line_number,
                    receipt,
                    receipt + timedelta(milliseconds=10),
                    payload,
                )
            )
            arrivals += timedelta(milliseconds=100)

    with tempfile.TemporaryDirectory(dir=raw_root) as staged:
        staged_snapshot = Path(staged) / snapshot
        staged_snapshot.mkdir()
        with duckdb.connect() as con:
            con.execute("SET TimeZone = 'UTC'")
            con.execute(
                """
                CREATE TABLE raw_trades (
                    attempt_id VARCHAR PRIMARY KEY,
                    fixture VARCHAR,
                    line_number INTEGER,
                    ingested_at TIMESTAMPTZ,
                    landed_at TIMESTAMPTZ,
                    payload VARCHAR
                )
                """
            )
            if rows:
                con.executemany("INSERT INTO raw_trades VALUES (?, ?, ?, ?, ?, ?)", rows)
            con.table("raw_trades").write_parquet(str(staged_snapshot / parquet.name))
        with (staged_snapshot / "manifest.jsonl").open("w", encoding="utf-8") as manifest:
            for attempt_id, fixture, line_number, receipt, landed, _ in rows:
                manifest.write(
                    json.dumps(
                        {
                            "attempt_id": attempt_id,
                            "fixture": fixture,
                            "line_number": line_number,
                            "ingested_at": receipt.isoformat(),
                            "landed_at": landed.isoformat(),
                        }
                    )
                    + "\n"
                )
        staged_snapshot.rename(destination)
    return snapshot, parquet
