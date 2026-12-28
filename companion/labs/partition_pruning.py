"""Compare three equivalent time bounds against a synthetic Hive file layout."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb


EVENT_TIME = """
event_timestamp >= TIMESTAMP '2026-09-07 02:00:00'
AND event_timestamp < TIMESTAMP '2026-09-07 03:00:00'
""".strip()
HIVE_KEYS = "event_date = DATE '2026-09-07' AND event_hour = '02'"
QUERY = """
SELECT source_trade_id, event_timestamp, ingested_at
FROM read_parquet($parquet_glob, hive_partitioning = true)
WHERE {predicate}
ORDER BY source_trade_id
""".strip()
FIXTURE = [
    (201, "2026-09-07 02:14:00", "2026-09-07 03:03:00"),
    (202, "2026-09-07 02:45:00", "2026-09-07 02:45:00"),
    (301, "2026-09-07 03:02:00", "2026-09-07 03:08:00"),
    (401, "2026-09-07 04:01:00", "2026-09-07 04:02:00"),
]


def write_fixture(connection: duckdb.DuckDBPyConnection, root: Path) -> None:
    connection.execute("""
        CREATE TABLE trades (
            source_trade_id BIGINT, event_timestamp TIMESTAMP, ingested_at TIMESTAMP
        )
    """)
    connection.executemany("INSERT INTO trades VALUES (?, ?, ?)", FIXTURE)
    for hour in (2, 3, 4):
        directory = root / "event_date=2026-09-07" / f"event_hour={hour:02}"
        directory.mkdir(parents=True)
        relation = connection.sql(
            "SELECT * FROM trades WHERE date_part('hour', event_timestamp) = ?",
            params=[hour],
        )
        relation.write_parquet(str(directory / "part.parquet"))


def compare_plans(
    connection: duckdb.DuckDBPyConnection, root: Path, *, show_plans: bool
) -> None:
    cases = [
        ("event time only", EVENT_TIME, [201, 202], False),
        ("event time + Hive keys", f"{HIVE_KEYS}\nAND {EVENT_TIME}", [201, 202], True),
        ("receipt time only", EVENT_TIME.replace("event_timestamp", "ingested_at"), [202], False),
    ]
    params = {"parquet_glob": str(root / "**" / "*.parquet")}
    for name, predicate, expected_ids, expect_file_filters in cases:
        sql = QUERY.format(predicate=predicate)
        rows = connection.execute(sql, params).fetchall()
        plan = connection.execute(f"EXPLAIN ANALYZE {sql}", params).fetchone()[1]
        got_ids = [row[0] for row in rows]
        has_file_filters = "File Filters:" in plan
        assert got_ids == expected_ids, (name, got_ids)
        assert has_file_filters == expect_file_filters, (name, plan)
        assert ("Scanning Files: 1/3" in plan) == expect_file_filters, (name, plan)

        print(f"{name}: trade IDs={got_ids}")
        if has_file_filters:
            filters = plan.split("File Filters:", maxsplit=1)[1]
            filters, file_count = filters.split("Scanning Files:", maxsplit=1)
            descriptions = [line.strip("│ ") for line in filters.splitlines()]
            predicate_text = " ".join(part for part in descriptions if part)
            print(f"  File Filters: {predicate_text}")
            print(f"  Scanning Files: {file_count.splitlines()[0].strip('│ ')}")
        else:
            print("  No Hive File Filters in the plan")
        if show_plans:
            print(plan.rstrip())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plans", action="store_true", help="print all EXPLAIN ANALYZE plans")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="guide-hive-pruning-") as directory, duckdb.connect() as connection:
        root = Path(directory)
        write_fixture(connection, root)
        print(f"DuckDB {duckdb.__version__}; {len(list(root.rglob('*.parquet')))} Hive files")
        compare_plans(connection, root, show_plans=args.plans)


if __name__ == "__main__":
    main()
